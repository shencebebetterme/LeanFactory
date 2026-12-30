"""Exercise PostgreSQL to RPC to the locked Lean review with wholly local data."""
from __future__ import annotations

import argparse
from contextlib import contextmanager
import json
import os
from pathlib import Path
import re
import select
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

from factory.acceptance.plan import Bundle, Input, intent, snapshot
from factory.acceptance.protocol import encoded, sha
from integrations.rpc.__main__ import prepare
from .check import CREDIT, HUB, clone, mismatches
from .cluster import HERE, isolated, script
from .reconcile import tool_environment
from .records import require


@contextmanager
def local_chains(root, kind, tools):
    """Node only receives the tool paths, never a database or production RPC setting."""
    proc = subprocess.Popen(["node", HERE / "ganache.mjs", root, kind], cwd=HUB, env=tools,
                            stdin=subprocess.PIPE, stdout=subprocess.PIPE)
    try:
        require(select.select([proc.stdout], [], [], 180)[0], "local Ganache setup timed out")
        line = proc.stdout.readline()
        require(line, "local Ganache setup failed, check the pinned contract dependencies")
        urls = json.loads(line)
        require(len(urls) == 2 and all(re.fullmatch(r"http://127\.0\.0\.1:\d+", u) for u in urls),
                "expected two loopback providers")
        yield {"LF_SOURCE_RPC": urls[0], "LF_DESTINATION_RPC": urls[1]}
        proc.communicate(timeout=30)
        require(proc.returncode == 0, "incomplete local RPC exercise")
    finally:
        if proc.poll() is None:
            proc.kill()
            proc.wait()


def invoke(command, env, code):
    result = subprocess.run([sys.executable, "-B", "-m", *command], cwd=HUB, capture_output=True,
                            env=env, stdin=subprocess.DEVNULL, timeout=900)
    require(result.returncode == code, f"expected {code} from {command[0]}, got {result.returncode}")
    return json.loads(result.stdout)


def verify(out, summary, code):
    require(summary["exit"] == code, "process and status disagree")
    if code in (2, 3):
        require(not out.exists(), "incomplete acquisition published a review")
        return
    require(summary == json.loads((out / "postgres.json").read_bytes()), "missing SQL summary")
    for name in ("snapshot", "collection", "plan"):
        require(summary[name + "SHA256"] == sha((out / (name + ".json")).read_bytes()), "digest mismatch")
    manifest = json.loads((out / "snapshot.json").read_bytes())
    for name, digest in manifest["books"].items():
        require(sha((out / "inputs/credit" / name).read_bytes()) == digest, "SQL bytes changed during replay")
    report = json.loads((out / "review/report.json").read_bytes())
    case = json.loads((out / "review/cases/credit/result.json").read_bytes())
    require(report["gate"]["leanchecker"] and report["exit"] == code
            and case["details"]["kernel"]["leanchecker"] and case["status"] == summary["status"]
            and report["intentSHA256"] == summary["intentSHA256"], "missing joint proof")
    require(len(case.get("credits", [])) == (2 if code == 0 else 0), "unexpected credits")
    if code == 1:
        details = case["details"]
        require(all(row["status"] == "accepted" for row in details["local"].values())
                and "invoiceRegistry" in details["failed"]
                and set(details["unmatchedOrders"]) == {4101, 4102}, "wrong beneficiary diagnostic")
    return case


def exercise(base, root, pg_bin, live):
    tools = tool_environment()
    tools.setdefault("ELAN_HOME", str(Path.home() / ".elan"))
    # The database process has a private HOME. Keep that isolation in the test clients.
    tools.pop("HOME", None)
    tools["TMPDIR"] = str(base)
    with isolated(pg_bin) as (writer, _, version):
        mismatches(writer)
        clone(writer, "other-head")
        writer.execute("UPDATE lf_credit.cuts SET head_hash = '0x' || repeat('ff',32) WHERE batch_id = 'other-head'")
        clients = {**os.environ, **tools}
        print(f"PostgreSQL {version} on a private Unix socket", flush=True)
        for kind in ("hook", "plain"):
            case = base / kind
            case.mkdir()
            sample = CREDIT / ("sample" if kind == "hook" else "sample-iris")
            # The archive supplies only observations. No SQL journal or invoice is copied.
            recording = case / "recording"
            (recording / "bridge").mkdir(parents=True)
            for name in ("source.json", "destination.json"):
                shutil.copyfile(sample / "bridge" / name, recording / "bridge" / name)
            selection = case / "transactions.json"
            selection.write_bytes(prepare(sample)["transactions.json"])
            inputs = Bundle([Input("credit", "credit", sample)])
            owner = sha(intent(snapshot(inputs, None)))
            preview = invoke(["integrations.postgres", "--batch", kind, "--out", case / "books"], clients, 0)
            route = ["--iris", sample / "iris"] if kind == "plain" else ["--deployment", sample / "bridge/deployment.json"]
            pins = ["--expect-snapshot", preview["snapshotSHA256"], "--expect-intent", owner]

            def run(label, batch, expected, *approval, archive=recording, endpoints=None):
                out = case / label
                transport = ["--live"] if endpoints else ["--recorded", archive, "--canonical", "--bulk"]
                command = ["integrations.postgres.reconcile", "--batch", batch, "--root", root, "--out", out,
                           "--transactions", selection, "--expect-selection", sha(selection.read_bytes()),
                           *route, *transport, *approval]
                summary = invoke(command, {**clients, **(endpoints or {})}, expected)
                report = verify(out, summary, expected)
                if expected == 0:
                    require(summary["snapshotSHA256"] == preview["snapshotSHA256"], "wrong SQL cut")
                    if kind == "plain":
                        require(report["details"]["local"]["iris"]["status"] == "accepted", "missing Iris replay")
                print(kind, label, summary["status"], flush=True)
                return summary

            good = run("recorded", kind, 0, *pins)
            if live:
                with local_chains(root, kind, tools) as pair:
                    fresh = run("ganache", kind, 0, *pins, endpoints=pair)
                for key in ("planSHA256", "intentSHA256", "reportSHA256", "snapshotSHA256"):
                    require(good[key] == fresh[key], "fresh chain and recorded reviews differ")
            if kind == "hook":
                run("reassigned", "reassigned", 1)
                run("old-approval", "reassigned", 2, "--expect-intent", owner)
                run("changed-book", "wrong", 2, *pins)
                run("wrong-head", "other-head", 2)
                missing = shutil.copytree(recording, case / "missing")
                path = missing / "bridge/destination.json"
                branch = json.loads(path.read_bytes())
                branch["receipts"].pop()
                path.write_bytes(encoded(branch))
                run("absent-receipt", kind, 3, *pins, archive=missing)
                with writer.transaction():
                    writer.execute(script("rollback.sql"))
                run("history", kind, 2)
                first = case / "recorded"
                command = [sys.executable, "-EBS", "-m", "factory.acceptance", "batch", first / "plan.json",
                           "--root", root, "--expect-plan", good["planSHA256"], "--expect-intent", owner,
                           "--verify", first / "review"]
                replay = subprocess.run(command, cwd=HUB, env=tools, capture_output=True, timeout=900)
                require(replay.returncode == 0, "offline re-verification failed after the SQL rollback")
                print("verified the sealed first cut after the second commit", flush=True)


def main():
    cli = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    cli.add_argument("--pg-bin", type=Path, required=True, help="trusted PostgreSQL server bin directory")
    cli.add_argument("--root", type=Path, default=HUB.parent, help="workspace with both locked Lean projects")
    cli.add_argument("--out", type=Path, help="retain demo results in a fresh directory")
    cli.add_argument("--live", action="store_true", help="also run fresh loopback Ganache fixtures")
    args = cli.parse_args()
    root = args.root.resolve(strict=True)
    if args.out:
        args.out.mkdir(mode=0o700)
        exercise(args.out.resolve(), root, args.pg_bin, args.live)
    else:
        with TemporaryDirectory(prefix="lf-pg-") as tmp:
            exercise(Path(tmp), root, args.pg_bin, args.live)


if __name__ == "__main__":
    main()
