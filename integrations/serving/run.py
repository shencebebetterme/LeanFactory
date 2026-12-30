"""Jointly verify a tensor handoff, a physical KV replay and a vLLM V1 schedule."""
from __future__ import annotations

import argparse
from pathlib import Path
import subprocess
import sys

from factory.acceptance import CODES, PROJECTS
from factory.acceptance.protocol import encoded, require
from factory.acceptance.trees import publication, read_document
from factory.projects import HERE, TOOLCHAIN, Failure, command
from integrations.fleet.check import check
from integrations.fleet.policy import decide as physical_decide, plan as device_plan
from integrations.fleet.run import files
from integrations.vllm.policy import decide as scheduler_decide, plan, run_pool, validate
from .check import compare, prove


def evaluate(root, folder, private, stage):
    items, manifest = files(folder, with_schedule=True)
    owner = device_plan(read_document(folder / "fleet.json", 1 << 20))
    approved = plan(read_document(folder / "vllm.json", 1 << 20))
    details = dict(model=owner["model"], planSHA256=items["fleet.json"]["sha256"],
                   schedulePlanSHA256=items["vllm.json"]["sha256"], scope="vLLM V1 and physical KV replay")
    missing = sorted({"audit.json", "bindings.json", "schedule.json"} - items.keys())
    if missing:
        return dict(status="pending", summary="Missing observations: " + ", ".join(missing),
                    details={**details, "missing": missing}, proofs=[])
    audit = read_document(folder / "audit.json", 4 << 20)
    bindings = read_document(folder / "bindings.json", 4 << 20)
    archive = validate(read_document(folder / "schedule.json", 4 << 20))
    for name in PROJECTS["rollout"]:
        repo = root / name
        require(not repo.is_symlink() and (repo / "lean-toolchain").read_text().strip() == TOOLCHAIN,
                "expected trusted checkouts of the weight and cache projects")
        command(repo, "lake", "build")
    delivery, monitor, modules = check(folder, root, private)
    left = physical_decide(owner, manifest, delivery, audit, bindings, monitor)
    links = []
    stats = run_pool(archive, links=links)
    right = scheduler_decide(approved, archive, manifest, delivery, stats)
    cross = compare(owner, audit, archive, links) if not (left or right) else None
    kernel, proofs = prove(stage / "proofs", root, modules, owner, approved, archive,
                           delivery["manifestSha256"], stats, items, (left, right, cross))
    issue = left or right or cross
    details.update(delivery={k: v for k, v in delivery.items() if k not in ("coverage", "artifacts")},
                   monitor=monitor, scheduler=stats, physicalAccepted=not left, schedulerAccepted=not right,
                   matchedHits=links if not issue else [], first=issue, kernel=kernel)
    require(files(folder, with_schedule=True)[0] == items, "input changed during verification")
    if issue:
        return dict(status="refuted", summary="Combined serving failed the " + issue["kind"] + " check.",
                    details=details, proofs=proofs)
    releases = [dict(model=owner["model"], layer=c["layer"], version=c["version"], weightsSHA256=c["digest"])
                for c in delivery["coverage"]]
    summary = (f'{delivery["comparedWords"]} tensor words across {delivery["world"]} ranks. '
               f'{stats["calls"]} calls, {stats["freshTokens"]} fresh and {stats["reusedTokens"]} reused '
               f'positions. All {len(links)} scheduler hits traced to prior physical writes.')
    return dict(status="accepted", summary=summary, proofs=proofs, releases=releases, details=details)


def main(argv=None):
    cli = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    cli.add_argument("--input", type=Path, required=True)
    cli.add_argument("--root", type=Path, default=HERE.parent)
    cli.add_argument("--out", type=Path, required=True)
    args = cli.parse_args(argv)
    try:
        require(not args.input.is_symlink() and not args.out.resolve().is_relative_to(args.input.resolve()),
                "use disjoint input and output directories without links")
        with publication(args.out, None, marker="result.json") as (private, stage):
            result = evaluate(args.root.resolve(), args.input.resolve(), private, stage)
            body = encoded(dict(schema=1, direction="rollout", **result))
            (stage / "result.json").write_bytes(body)
        sys.stdout.buffer.write(body)
        return CODES[result["status"]]
    except (Failure, OSError, TypeError, ValueError, LookupError, AttributeError, ArithmeticError,
            RuntimeError, subprocess.TimeoutExpired) as exc:
        print(f"invalid deployment: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
