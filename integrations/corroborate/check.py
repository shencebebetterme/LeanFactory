"""Exercise two-provider corroboration, replay and optional independent Ganache observations."""
from __future__ import annotations

import argparse
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

from factory.acceptance.protocol import encoded, require, sha
from factory.acceptance.trees import compare, inventory, read_document
from factory.projects import HERE, Failure, parse_json
from integrations.postgres.loopback import local_chains
from .demo import BASE, CASES, stage

EXIT = {"agree": 0, "iris": 0, "fork": 1, "bad-credit": 1, "missing": 3,
        "pending": 3, "mismatched-books": 2}


def checked(args, expected=0, env=None):
    p = subprocess.run([sys.executable, "-EBS", "-m", *args], cwd=HERE, capture_output=True,
                       timeout=1800, env=env, stdin=subprocess.DEVNULL)
    require(p.returncode == expected, f"unexpected return {p.returncode}: {(p.stderr or p.stdout)[-900:]!r}")
    if expected != 2:
        return parse_json(p.stdout, "review")


def review(root, src, out, case):
    expected = EXIT.get(case, 0)
    args = ["factory.acceptance", "credit", src, "--root", root]
    status = checked([*args, "--out", out], expected)
    if expected == 2:
        require(not out.exists(), "published mismatched books")
        return
    report = read_document(out / "report.json")
    folder = out / "cases/credit"
    result = read_document(folder / "result.json")
    require(status["status"] == report["status"] == result["status"] and status["exit"] == expected,
            "disposition changed between outputs")
    require(report["cases"][0]["facts"] == len(result.get("credits", [])) == (2 if expected == 0 else 0),
            "credits were omitted or doubled")
    info = result["details"]
    if case == "missing":
        require(not result["proofs"] and info["missing"] == ["peer/"], "missing peer released credits")
    elif case == "pending":
        require(info["checks"]["peer"]["status"] == "pending" and info["checks"]["primary"]["status"] == "accepted",
                "missing receipt disposition changed")
    elif case == "bad-credit":
        require(set(info["failedObservers"]) == {"primary", "peer"}, "failed to detect a bad merchant posting")
    else:
        source = (folder / "CreditRelease.lean").read_text()
        require(info["claimListsEqual"] and info["kernel"]["leanchecker"] and
                all(row["status"] == "accepted" for row in info["checks"].values()) and
                "theorem sameClaims" in source, "local views or claims failed")
        if expected == 0:
            require(info["first"] is None and "theorem accepted : Approved" in source and
                    "accepted.witness" in source, "missing joint proof")
        else:
            location = info["first"]
            item = location["header"]
            require(location["kind"] == "bridge.source" and item["index"] == 4 and
                    item["primary"]["height"] == item["peer"]["height"] == 15 and
                    item["primary"]["parent"] == item["peer"]["parent"] and
                    item["primary"]["hash"] != item["peer"]["hash"] and
                    all("theorem " + name in source for name in ("primaryBlock", "peerBlock", "location", "refuted")),
                    "unresolved branch divergence")
    if case in ("agree", "fork", "extra-confirmation"):
        repeat = checked([*args, "--verify", out, "--expect-intent", status["intentSHA256"],
                          "--expect-plan", status["planSHA256"]], expected)
        require(repeat["replayed"] is True, "evidence did not replay")
    return status


def extra_confirmation(root, work, pack, env):
    # The last burn is at 12. With one successor required a naive peer would stop
    # at 13, despite block 14 being available and covered by the first observation.
    primary = work / "extended-window"
    inventory(BASE.parent / "credit/sample", primary)
    order = primary / "bridge/deployment.json"
    order.write_bytes(encoded(dict(read_document(order), sourceDepth=1)))
    pin = sha(encoded(inventory(primary)))
    pair = work / "extra-confirmation"
    checked([*pack, "--primary", primary, "--live", "--out", pair, "--expect-primary", pin], env=env)
    for role in ("primary", "peer"):
        source = read_document(pair / role / "bridge/source.json")
        require([int(b["number"], 16) for b in source["blocks"]] == [11, 12, 13, 14],
                "lost a source confirmation beyond the minimum depth")
    review(root, pair, work / "new-extra-confirmation", "extra-confirmation")
    print("independent Ganache replay kept the extra source confirmation OK", flush=True)


def run(root, work, live):
    fixed = {}
    for name in CASES:
        folder = work / name
        folder.mkdir()
        stage(folder, name)
        fixed[name] = review(root, folder, work / ("report-" + name), name)
        print(name, "OK", flush=True)
    require(fixed["agree"]["intentSHA256"] == fixed["fork"]["intentSHA256"] and
            fixed["agree"]["planSHA256"] != fixed["fork"]["planSHA256"], "approval or capture mismatch")
    nodes = BASE / "nodes.json"
    pack = ["integrations.corroborate.pack", "--nodes", nodes, "--expect-nodes", sha(nodes.read_bytes())]
    source = work / "fork"
    primary = source / "primary"
    pin = sha(encoded(inventory(primary)))
    checked([*pack, "--primary", primary, "--peer", source / "peer", "--out", work / "assembled",
             "--expect-primary", pin])
    compare(work / "assembled", source)
    for key, peer, token in (("badpin", source / "peer", "0" * 64), ("same", primary, pin)):
        checked([*pack, "--primary", primary, "--peer", peer, "--out", work / key, "--expect-primary", token], 2)
        require(not (work / key).exists(), "pack accepted a wrong order or an aliased input")
    if live:
        tools = {k: v for k, v in os.environ.items() if k in ("PATH", "HOME", "LD_LIBRARY_PATH", "LANG")}
        fork = work / "observed.json"
        subprocess.run(["node", BASE / "fork.mjs", "--root", root, "--out", fork], env=tools,
                       cwd=HERE, check=True, timeout=300)
        require(fork.read_bytes() == (BASE / "fork.json").read_bytes(), "live fork differs")
        for kind, folder in (("hook", "sample"), ("plain", "sample-iris")):
            sample = BASE.parent / "credit" / folder
            target = work / kind
            pin = sha(encoded(inventory(sample)))
            with local_chains(root, kind, tools) as endpoints:
                checked([*pack, "--primary", sample, "--live", "--out", target, "--expect-primary", pin],
                        env={**tools, **endpoints})
                if kind == "hook":
                    extra_confirmation(root, work, pack, {**tools, **endpoints})
            review(root, target, work / ("new-" + kind), kind)
            print("independent Ganache replay", kind, "OK", flush=True)


def main():
    p = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    p.add_argument("--root", type=Path, default=HERE.parent)
    p.add_argument("--live", action="store_true")
    p.add_argument("--out", type=Path)
    args = p.parse_args()
    if args.out:
        args.out.mkdir(mode=0o700)
        run(args.root.resolve(), args.out.resolve(), args.live)
    else:
        with TemporaryDirectory() as tmp:
            run(args.root.resolve(), Path(tmp), args.live)


if __name__ == "__main__":
    try:
        main()
    except (Failure, OSError, ValueError, subprocess.SubprocessError) as exc:
        sys.exit(str(exc))
