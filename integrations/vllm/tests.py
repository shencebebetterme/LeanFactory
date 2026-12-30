"""Recheck the serial vLLM prefix schedules, their release stamps and short negative controls."""
from __future__ import annotations

import argparse
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

from factory.acceptance.protocol import encoded, require, sha
from factory.acceptance.trees import compare, read_document
from factory.projects import Failure, HERE
from .demo import BASE, CASES, NATIVE, demo

ORDER = "72922412534130fbc9c2195821abf13389fe591e1fcee39c4a467135cd3fc811"
ISSUES = {"stale": "staleHit", "handoff": "handoff", "receipt": "receipt", "refcount": "pool", "request": "request"}


def check(root, case, work, capture):
    dest = work / case
    dest.mkdir()
    demo(root, dest, case if case in CASES else "reset")
    if capture and case in NATIVE:
        compare(dest, capture / case)
    if case in ("refcount", "request", "invalid"):
        path = dest / "schedule.json"
        sched = read_document(path)
        last = sched["windows"][1]["calls"][1]
        if case == "refcount":
            last["releasedRefs"][0] = 1
        elif case == "request":
            last["request"] = 555
        else:
            last["tokens"][0] = 0
        path.write_bytes(encoded(sched))
    out = work / (case + "-review")
    wanted = {"pending": 3, "invalid": 2, "order": 2}.get(case, int(case in ISSUES))
    pin = "0"*64 if case == "order" else ORDER
    proc = subprocess.run([sys.executable, "-EBS", "-m", "integrations.vllm.run", "--input", dest,
                           "--expect-order", pin, "--root", root, "--out", out], cwd=HERE,
                          capture_output=True, timeout=600)
    require(proc.returncode == wanted, f"{case}: exit {proc.returncode}, expected {wanted} {proc.stderr[-800:]!r}")
    if wanted == 2:
        require(not out.exists(), "published invalid evidence")
        return
    report = read_document(out / "result.json")
    require(encoded(report) == proc.stdout and report["status"] == {0: "accepted", 1: "refuted", 3: "pending"}[wanted],
            "result did not match exit")
    if wanted == 3:
        require(not report["proofs"] and not report.get("releases"), "a missing capture produced a proof")
        return
    details = report["details"]
    stats = details["monitor"]
    proof = (out / "proofs/Joint.lean").read_text()
    require(details["kernel"]["leanchecker"] and stats["calls"] == 4, "incomplete proof")
    if wanted == 1:
        issue = details["first"]
        require(issue["kind"] == ISSUES[case] and "theorem refuted" in proof and "releases" not in report,
                f"wrong negative result for {case}")
        if case == "stale":
            require([issue[k] for k in ("writer", "writerVersion", "request", "version", "block")] == [100, 7, 102, 8, 1]
                    and "theorem earlierOwner" in proof and stats["freshTokens"] == 12
                    and stats["reusedTokens"] == 24 and stats["firstPool"] is None, "wrong stale prefix")
        return
    require([row["version"] for row in report["releases"]] == [7, 8] and details["first"] is None,
            "missing accepted version")
    require((stats["freshTokens"], stats["reusedTokens"], stats["hits"], stats["resets"]) ==
            (20, 16, 4, int(case == "reset")), "wrong cache accounting")
    require(all("theorem " + n in proof for n in
                ("everyHit", "invalidated", "allDeliveries", "eachWindow", "requested")), "missing guarantee")


def main():
    p = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    p.add_argument("--root", type=Path, default=HERE.parent)
    p.add_argument("--live", action="store_true", help="re-record the Gloo handoff and all scheduler strategies")
    args = p.parse_args()
    require(sha((BASE / "recordings/order.json").read_bytes()) == ORDER, "unapproved schedule")
    root = args.root.resolve()
    with TemporaryDirectory() as tmp:
        work = Path(tmp).resolve()
        captured = None
        if args.live:
            captured = work / "actual"
            subprocess.run([sys.executable, "-EBS", "-m", "integrations.vllm.capture", "--root", root,
                            "--expect-order", ORDER, "--out", captured], cwd=HERE, check=True, timeout=1800)
        for case in (*CASES, "refcount", "request", "order", "invalid"):
            check(root, case, work, captured)
            print(case, "OK", flush=True)


if __name__ == "__main__":
    try:
        main()
    except (Failure, OSError, subprocess.SubprocessError) as exc:
        sys.exit(str(exc))
