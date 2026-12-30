"""Black-box checks for the dynamic release gate and optional live CPU handoff."""
from __future__ import annotations

import argparse
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

from .capture import demo_plan
from .demo import RECORDED, control, materialize
from .policy import decode, digest, encode
from .run import HERE, HUB, LIMIT, PROOF, command, snapshot


def check(ok, message):
    if not ok:
        raise AssertionError(message)


def invoke(folder, out, root, expected):
    args = [sys.executable, "-BS", "-m", "integrations.rollout.run", "--root", root,
            "--input", folder, "--out", out]
    proc = subprocess.run(args, cwd=HUB, capture_output=True, timeout=600)
    if proc.returncode != expected:
        raise AssertionError((folder.name, expected, proc.returncode, proc.stdout[-800:], proc.stderr[-1700:]))
    if expected == 2:
        check(proc.stderr and not out.exists(), "invalid input published a result")
        return None
    check(proc.stdout == (out / "result.json").read_bytes(), "console and result diverged")
    result = decode(proc.stdout)
    check(result["schema"] == 1 and result["direction"] == "rollout", "unexpected schema")
    check(result["status"] == {0: "accepted", 1: "refuted", 3: "pending"}[expected], result)
    check(bool(result.get("releases")) == (expected == 0), "unexpected release authorization")
    check({p.name for p in out.iterdir()} == {"result.json", *result["proofs"]}, "non-portable outputs")
    if result["proofs"]:
        check(result["proofs"] == [PROOF + ".lean"], "unknown proof layout")
        raw = (out / result["proofs"][0]).read_bytes()
        audit = result["details"]["kernel"]
        check(audit["leanchecker"] and audit["proofSHA256"] == digest(raw), "proof binding")
        check(all(value.encode() in raw for value in result["details"]["inputs"].values()), "input binding")
        check(str(folder).encode() not in raw and str(folder).encode() not in proc.stdout, "leaked local path")
        return result, raw
    check(expected == 3, "missing proof")
    return result, b""


def renamed():
    """Synthetic, nonconsecutive version IDs and new request IDs across all views."""
    docs = {k: decode(b) for k, b in control("good").items()}
    version = {7: 107, 8: 211}

    def update(obj):
        for key in ("version", "label", "ack", "initial"):
            if key in obj:
                obj[key] = version[obj[key]]
        for key in ("request", "source", "target"):
            if key in obj:
                obj[key] += 30

    plan = docs["release.json"]
    plan["model"] = "external/test-series"
    for x in plan["approved"] + plan["requests"]:
        update(x)
    for f in docs["weights.json"]["frames"]:
        update(f)
        for worker in f["workers"]:
            update(worker)
    cache = docs["cache.json"]
    for x in cache["releases"] + cache["events"]:
        update(x)
    audit = docs["audit.json"]
    update(audit)
    for step in audit["steps"]:
        update(step["event"])
        for member in step["snapshot"]["live"]:
            member[0] += 30
    return {k: encode(v) for k, v in docs.items()}


def old_rank():
    data = control("good")
    weights = decode(data["weights.json"])
    previous, current = [f["workers"][1] for f in weights["frames"]]
    current["fused"][4][1] = current["holdout"][4] = previous["fused"][4][1]
    data["weights.json"] = encode(weights)
    return data


def invalids(root, tmp):
    good = control("good")
    for k, bad in enumerate((control("invalid"), {**good, "Injected.lean": b"#eval 1"},
                             {**good, "cache.json": b'{"schema":1,"schema":2}'},
                             {**good, "audit.json": b"x" * (LIMIT + 1)},
                             {**good, "weights.json": b'{"format":"unknown"}'})):
        folder = tmp / f"invalid{k}"
        materialize(bad, folder)
        invoke(folder, tmp / "absent", root, 2)
    link = tmp / "symlink"
    materialize(control("missing"), link)
    (link / "audit.json").symlink_to(HERE / "sample/audit.json")
    invoke(link, tmp / "absent", root, 2)
    empty = tmp / "empty"
    empty.mkdir()
    invoke(empty, tmp / "absent", root, 2)
    nested = tmp / "nest"
    materialize(good, nested)
    invoke(nested, nested / "child", root, 2)


def offline(root, tmp):
    def trial(name, data, expected):
        folder = tmp / name
        materialize(data, folder)
        return invoke(folder, tmp / (name + "-out"), root, expected)

    check(encode(demo_plan()) == (HERE / "sample/release.json").read_bytes(), "independent ramp plan")
    invalids(root, tmp)
    missing, _ = trial("missing", control("missing"), 3)
    check(missing["details"]["finding"]["files"] == ["audit.json"], "missing audit release")
    good, proof = invoke(HERE / "sample", tmp / "accepted", root, 0)
    check(good["details"]["canary"] ==
          dict(writer=12, reader=13, version=8, adapter=0, block=7, born=8, tokens=4), "wrong canary")
    check(b"theorem everyDispatch" in proof and b"theorem sharedLease" in proof, "missing cross-domain proof")
    moved, again = trial("moved packet", control("good"), 0)
    check(good == moved and proof == again, "path-dependent proof")
    alt, other = trial("external", renamed(), 0)
    check(alt["details"]["consumed"] == [107, 211] and alt["details"]["canary"]["reader"] == 43,
          "fixed sample masquerading as a dynamic result")
    check(b"external/test-series" not in other, "user-supplied model text entered Lean")
    check([r["weightsSHA256"] for r in good["releases"]] == [r["weightsSHA256"] for r in alt["releases"]],
          "model name or version polluted the content fingerprint")
    check(good["releases"][0]["weightsSHA256"] != good["releases"][1]["weightsSHA256"], "constant ID")
    for case in ("misroute", "request"):
        rejected, raw = trial(case, control(case), 1)
        check(all(rejected["details"]["local"].values()) and b"theorem bothLocal" in raw and
              b"theorem refuted" in raw, "not a cross-project rejection")
        if case == "misroute":
            check(rejected["details"]["finding"] == dict(kind="installation", index=1, version=8,
                  projection="up", row=4, col=1, rank=1, fusedRow=4, expected=15944, observed=16072),
                  "wrong handoff witness")
            check(b"theorem divergentWord" in raw and b"theorem coordinate" in raw, "missing coordinate proof")
        else:
            check(b"theorem divergentRequest" in raw, "missing request witness")
    reissue, _ = trial("reissue", control("reissue"), 0)
    left, right = good["releases"], reissue["releases"]
    check(left[0] == right[0] and left[1]["weightsSHA256"] != right[1]["weightsSHA256"] and
          all(left[1][k] == right[1][k] for k in ("model", "layer", "version")),
          "inconsistent reissue did not produce a changed v8 identity")
    for field, value, cause in (("world", 4, "profile"), ("word", 16072, "trainer")):
        data = control("good")
        order = decode(data["release.json"])
        if field == "word":
            order["approved"][1]["up"][17] = value
        else:
            order[field] = value
        data["release.json"] = encode(order)
        result, _ = trial("plan-" + field, data, 1)
        check(result["details"]["finding"]["kind"] == cause, "independent plan bypass")
    prefix, raw = trial("prefix", control("pending"), 3)
    check(prefix["details"]["finding"]["remainingCalls"] == 1 and b"theorem prefixAligned" in raw,
          "incomplete calls mislabeled")
    for case in ("stale", "alias", "aba"):
        result, _ = trial(case, control(case), 1)
        check(result["details"]["local"] == {"weights": True, "cache": False}, case)
    local, _ = trial("rank", old_rank(), 1)
    check(local["details"]["local"] == {"weights": False, "cache": True}, "stale worker")
    print("Offline release, plan, locator, prefix, relocation and malformed input checks passed.", flush=True)


def live(root, tmp):
    out = tmp / "live"
    command(HUB, [sys.executable, "-BS", "-m", "integrations.rollout.capture",
                  "--root", root, "--case", "all", "--out", out], timeout=1200)
    for case in RECORDED:
        check(snapshot(out / case) == control(case), f"capture changed for {case}")
    # Follow the documented user path with a separately supplied producer trace.
    producer = tmp / "alternate-producer"
    materialize(control("reissue"), producer)
    received = tmp / "consumer"
    command(HUB, [sys.executable, "-BS", "-m", "integrations.rollout.capture",
                  "--root", root, "--weights", producer / "weights.json",
                  "--plan", producer / "release.json", "--out", received], timeout=600)
    check(snapshot(received) == control("reissue"), "external weight handoff changed")
    for case, status in (("evict", 0), ("bad", 1)):
        invoke(out / case, tmp / ("live-" + case), root, status)
    print("Live CPU handoff reproduced six windows, the external TP replay, eviction and stale-page controls.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--live", action="store_true")
    args = parser.parse_args()
    root = args.root.resolve(strict=True)
    with TemporaryDirectory(prefix="lf-test-") as work:
        offline(root, Path(work))
        if args.live:
            live(root, Path(work))


if __name__ == "__main__":
    main()
