"""Verify publication, scheduling and complete CPU generation against independent cold runs."""
from __future__ import annotations

import argparse
from pathlib import Path
import subprocess
import sys

from factory.acceptance import CODES
from factory.acceptance.protocol import digest, encoded, require
from factory.acceptance.trees import inventory, publication, read_document
from factory.projects import HERE, Failure
from integrations.vllm.check import delivery
from integrations.vllm.policy import decide, run_pool, validate
from integrations.vllm.run import inputs
from .check import MODULES, prove
from .policy import decode, deltas, diagnose


def workload(rows):
    phases = [r[key] for r in rows for key in ("prefill", "decode")]
    return dict(completed=sum(r["finished"] and r["capped"] and r["reason"] == "length" for r in rows),
                invocations=len(phases), processedTokens=sum(len(x["ids"]) for x in phases),
                logitWords=sum(len(x["bf16le"]) // 4 for x in phases),
                projectionPairs=sum(len(x["shards"]) for x in phases))


def explanation(issue):
    if issue["kind"] == "staleHit":
        return (f'Request {issue["request"]} on version {issue["version"]} reused block {issue["block"]} '
                f'from request {issue["writer"]} on version {issue["writerVersion"]}.')
    if issue["kind"] == "generation":
        return (f'The release and schedule passed. Request {issue["request"]} on version {issue["version"]} '
                f'disagreed at {issue["field"]}.')
    return f'Generation rejected by the {issue["kind"]} check.'


def evaluate(source, root, private, stage, order_pin, cold_pin):
    folder = private / "snapshot"
    files = inventory(source, folder, limit=1 << 30)
    require(all(name.startswith("scheduler/") or name in ("live.json", "cold.json") for name in files),
            "unexpected entry outside the scheduler tree")
    schedule = folder / "scheduler"
    items, order, manifest = inputs(schedule)
    pin = items["vllm.json"]["sha256"]
    require(order_pin is None or digest(order_pin) == pin, "owner order digest mismatch")
    details = dict(model=order["model"], planSHA256=pin, scope="serial vLLM V1 CPU greedy generation")
    if cold_pin is not None:
        digest(cold_pin)
        require("cold.json" not in files or files["cold.json"]["sha256"] == cold_pin, "reference digest mismatch")
    expected = {"live.json", "cold.json", "scheduler/schedule.json"}
    if "scheduler/schedule.json" in files:
        audit = validate(read_document(schedule / "schedule.json", 4 << 20))
    rows = {}
    for name in ("live.json", "cold.json"):
        if name in files:
            doc = read_document(folder / name, 4 << 20)
            rows[name] = decode(doc, order, pin, name == "live.json")
            require(details.setdefault("vocabulary", doc["vocabulary"]) == doc["vocabulary"],
                    "vocabulary changed across engines")
    if absent := sorted(expected - files.keys()):
        details["missing"] = absent
        return dict(status="pending", summary="Generation evidence is incomplete.", details=details, proofs=[])
    pairs = list(zip(rows["live.json"], rows["cold.json"], strict=True))
    delivery_report, body = delivery(root, schedule, private)
    links = []
    stats = run_pool(audit, links=links)
    conflict = decide(order, audit, manifest, delivery_report, stats)
    fault = None if conflict else diagnose(audit, pairs, links)
    scheduler = order, audit, delivery_report["manifestSha256"], stats, conflict, items
    kernel = prove(stage / "proofs", root, body, scheduler, files, pairs, conflict, fault)
    require(inventory(source, limit=1 << 30) == files, "input changed during review")
    details.update(first=conflict or fault, monitor=stats, links=links, comparisons=deltas(pairs),
                   coldSHA256=files["cold.json"]["sha256"], liveSHA256=files["live.json"]["sha256"],
                   scheduleSHA256=items["schedule.json"]["sha256"], kernel=kernel,
                   live=workload(rows["live.json"]), cold=workload(rows["cold.json"]),
                   delivery={k: v for k, v in delivery_report.items() if k not in ("coverage", "artifacts")})
    proofs = ["proofs/" + name + ".lean" for name in MODULES]
    if conflict or fault:
        return dict(status="refuted", summary=explanation(details["first"]), proofs=proofs, details=details)
    releases = [dict(model=order["model"], version=r["version"], layer=r["layer"], weightsSHA256=r["digest"])
                for r in delivery_report["coverage"]]
    summary = (f'{delivery_report["comparedWords"]} BF16 words checked. Four completed requests reused '
               f'{stats["reusedTokens"]} tokens. All eight logit vectors and prefix KV snapshots matched cold runs.')
    return dict(status="accepted", summary=summary, proofs=proofs, details=details, releases=releases)


def main():
    cli = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    cli.add_argument("--input", type=Path, required=True)
    cli.add_argument("--root", type=Path, default=HERE.parent)
    cli.add_argument("--out", type=Path, required=True)
    cli.add_argument("--expect-order", help="independently stored SHA-256 of scheduler/vllm.json")
    cli.add_argument("--expect-cold", help="independently stored SHA-256 of cold.json")
    args = cli.parse_args()
    try:
        require(not args.out.resolve().is_relative_to(args.input.resolve()), "use disjoint input and output")
        with publication(args.out, None, marker="result.json") as (private, stage):
            report = evaluate(args.input, args.root.resolve(), private, stage, args.expect_order, args.expect_cold)
            body = encoded(dict(schema=1, direction="rollout", **report))
            (stage / "result.json").write_bytes(body)
        sys.stdout.buffer.write(body)
        return CODES[report["status"]]
    except (Failure, OSError, TypeError, ValueError, LookupError, AttributeError, ArithmeticError,
            RuntimeError, subprocess.TimeoutExpired) as exc:
        print(f"invalid generation evidence: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
