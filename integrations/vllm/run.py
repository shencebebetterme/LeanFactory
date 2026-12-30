"""Check one serial vLLM V1 prefix schedule against a pinned, measured weight handoff."""
from __future__ import annotations

import argparse
from pathlib import Path
import subprocess
import sys

from factory.acceptance import CODES
from factory.acceptance.protocol import digest, encoded, require
from factory.acceptance.trees import inventory, publication, read_document
from factory.projects import HERE, Failure
from .check import delivery, prove
from .policy import decide, plan, run_pool, validate


def inputs(folder):
    items = inventory(folder, limit=1 << 40)
    allowed = {"vllm.json", "schedule.json", "weights/", "weights/release.json"}
    require(all(name in allowed or name.startswith("weights/") and name.endswith(("/", ".safetensors"))
                for name in items), "unexpected file in vLLM input")
    require({"vllm.json", "weights/release.json"} <= items.keys(), "missing order or release manifest")
    manifest = read_document(folder / "weights/release.json", 4 << 20)
    require(manifest["probes"] is None, "the scheduler profile uses probes=null")
    expected = {"weights/" + f["path"] for u in manifest["releases"]
                for side in [u["trainer"], *(w["weights"] for w in u["workers"])] for f in side["files"]}
    require(expected == {name for name in items if name.endswith(".safetensors")},
            "missing or unreferenced weight files")
    return items, plan(read_document(folder / "vllm.json", 1 << 20)), manifest


def evaluate(folder, root, private, stage, pin):
    items, order, manifest = inputs(folder)
    plan_hash = items["vllm.json"]["sha256"]
    require(pin is None or digest(pin) == plan_hash, "independent order digest mismatch")
    details = {"model": order["model"], "planSHA256": plan_hash, "scope": "vLLM V1 scheduling only"}
    if "schedule.json" not in items:
        return dict(status="pending", summary="Missing vLLM scheduling observations.", details=details, proofs=[])
    audit = validate(read_document(folder / "schedule.json", 4 << 20))
    report, source = delivery(root, folder, private)
    stats = run_pool(audit)
    issue = decide(order, audit, manifest, report, stats)
    kernel = prove(stage / "proofs", root, source, order, audit, report["manifestSha256"], stats, issue, items)
    require(inputs(folder)[0] == items, "inputs changed during review")
    details.update(kernel=kernel, monitor=stats, first=issue, scheduleSHA256=items["schedule.json"]["sha256"],
                   delivery={k: v for k, v in report.items() if k not in ("coverage", "artifacts")})
    proofs = ["proofs/" + name + ".lean" for name in ("Delivered", "Prefix", "Joint")]
    if issue:
        return dict(status="refuted", summary="vLLM scheduling failed the " + issue["kind"] + " check.",
                    details=details, proofs=proofs)
    releases = [dict(model=order["model"], layer=c["layer"], version=c["version"], weightsSHA256=c["digest"])
                for c in report["coverage"]]
    summary = (f'{report["comparedWords"]} words checked. vLLM V1 scheduled {stats["freshTokens"]} fresh '
               f'positions and reused {stats["reusedTokens"]} positions across {stats["calls"]} calls.')
    return dict(status="accepted", summary=summary, details=details, proofs=proofs, releases=releases)


def main():
    cli = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    cli.add_argument("--input", type=Path, required=True)
    cli.add_argument("--root", type=Path, default=HERE.parent)
    cli.add_argument("--out", type=Path, required=True)
    cli.add_argument("--expect-order", help="independently retained SHA-256 of the vllm.json bytes")
    args = cli.parse_args()
    try:
        folder = args.input.resolve()
        require(not args.input.is_symlink() and not args.out.resolve().is_relative_to(folder),
                "use disjoint input and output directories without links")
        with publication(args.out, None, marker="result.json") as (private, stage):
            result = evaluate(folder, args.root.resolve(), private, stage, args.expect_order)
            body = encoded(dict(schema=1, direction="rollout", **result))
            (stage / "result.json").write_bytes(body)
        sys.stdout.buffer.write(body)
        return CODES[result["status"]]
    except (Failure, OSError, TypeError, ValueError, LookupError, AttributeError, ArithmeticError,
            RuntimeError, subprocess.TimeoutExpired) as exc:
        print(f"invalid vLLM evidence: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
