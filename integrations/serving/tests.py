"""Check the offline cases, joins and optional native V1 recorder against the approved prompts."""
from __future__ import annotations

import argparse
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

from factory.acceptance.protocol import encoded, require, sha
from factory.acceptance.trees import compare, read_document
from factory.projects import Failure, HERE
from .demo import CASES, stage

FIRST = {"stale": "staleHit", "disagree": "call", "handoff": "handoff", "drift": "forward"}


def run(name, root, out, *args, code=0):
    proc = subprocess.run([sys.executable, "-EBS", "-m", "integrations.serving." + name, "--root", root,
                           "--out", out, *args], cwd=HERE, capture_output=True, timeout=1800)
    require(proc.returncode == code, f"{out.name} exit {proc.returncode}, expected {code}: {proc.stderr[-800:]!r}")
    require(out.exists() == (code != 2), "wrong publication state")
    if code != 2 and name == "run":
        result = read_document(out / "result.json")
        require(encoded(result) == proc.stdout, "inconsistent output record")
        return result


def check(root, work, case):
    dest = work / case
    dest.mkdir()
    stage(root, case, dest)
    out = work / ("report-" + case)
    code = 3 if case == "pending" else int(case in FIRST)
    result = run("run", root, out, "--input", dest, code=code)
    info = result["details"]
    require(result["status"] == {0: "accepted", 1: "refuted", 3: "pending"}[code], "unexpected decision")
    if code == 3:
        require(not result["proofs"] and info["missing"] == ["schedule.json"], "issued an incomplete proof")
        return
    proof = (out / "proofs/Joint.lean").read_text()
    require(len(result["proofs"]) == 8 and info["kernel"]["leanchecker"], "incomplete joint replay")
    if code == 1:
        issue = info["first"]
        require(issue["kind"] == FIRST[case] and "theorem refuted" in proof and not info["matchedHits"]
                and "releases" not in result, "unexpected rejection or leakage")
        if case == "disagree":
            require(info["physicalAccepted"] and info["schedulerAccepted"] and "theorem both" in proof
                    and "theorem location" in proof and issue["index"] == 3 and issue["field"] == "tokens"
                    and issue["scheduler"][-1] == 9 and issue["device"][-1] == 6, "lost the split decision")
        if case == "stale":
            require(info["physicalAccepted"] and not info["schedulerAccepted"]
                    and (issue["writer"], issue["request"], issue["writerVersion"], issue["version"])
                    == (100, 102, 7, 8), "wrong producer")
        return
    stats = info["scheduler"]
    require([c["version"] for c in result["releases"]] == [7, 8] and "theorem everyHit" in proof
            and (stats["freshTokens"], stats["reusedTokens"], stats["resets"]) == (12, 8, int(case == "reset")),
            "wrong release schedule")
    require([(c["writer"], c["request"], c["schedulerBlock"], c["deviceBlock"], c["generation"])
             for c in info["matchedHits"]] == [(100, 101, 1, 7, 1), (102, 103, 4, 7, 7)], "wrong physical writer")


def combine(root, work, live):
    device, scheduler = work / "device", work / "scheduler"
    # Reproduce the small documented input with the actual physical-only CLI.
    proc = subprocess.run([sys.executable, "-EBS", "-m", "integrations.fleet.demo", "--root", root,
                           "--case", "good", "--out", device], cwd=HERE, capture_output=True, timeout=120)
    require(proc.returncode == 0, f"cannot stage fleet input: {proc.stderr[-500:]!r}")
    run("pack", root, work / "already-joined", "--device", work / "reset", "--capture", "reset",
        "--blocks", "6", "--block-size", "4", code=2)
    shutil.copytree(work / "reset", scheduler, ignore=shutil.ignore_patterns("audit.json", "bindings.json", "fleet.json"))
    device_pin, scheduler_pin = sha((device / "fleet.json").read_bytes()), sha((scheduler / "vllm.json").read_bytes())
    args = ["--device", device, "--expect-fleet", device_pin, "--expect-order", scheduler_pin]
    pair = [*args, "--scheduler", scheduler]
    run("pack", root, work / "joined", *pair)
    compare(work / "reset", work / "joined")
    if live:
        for case in ("reset", "salt", "stale"):
            dest = work / ("live-" + case)
            run("pack", root, dest, *args, "--capture", case, "--blocks", "6", "--block-size", "4")
            compare(work / case, dest)
            print("recaptured", case, "OK", flush=True)
    run("pack", root, work / "bad-order", "--device", device, "--scheduler", scheduler,
        "--expect-order", "0" * 64, code=2)
    f = next((scheduler / "weights").glob("*.safetensors"))
    f.write_bytes(f.read_bytes() + b"x")
    run("pack", root, work / "bad-file", *pair, code=2)
    run("pack", root, work / "bad-fleet", "--device", device, "--scheduler", scheduler,
        "--expect-fleet", "f" * 64, code=2)
    print("join, owner digests and mismatched files OK", flush=True)


def main():
    p = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    p.add_argument("--root", type=Path, default=HERE.parent)
    p.add_argument("--live", action="store_true", help="recapture all native V1 cache strategies")
    args = p.parse_args()
    root = args.root.resolve()
    with TemporaryDirectory() as tmp:
        work = Path(tmp).resolve()
        for case in CASES:
            check(root, work, case)
            print(case, "OK", flush=True)
        combine(root, work, args.live)


if __name__ == "__main__":
    try:
        main()
    except (Failure, OSError, subprocess.SubprocessError) as exc:
        sys.exit(str(exc))
