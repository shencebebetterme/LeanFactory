"""Bind full safetensors deliveries to mounted and live HF projection observations."""
from __future__ import annotations

import argparse
from pathlib import Path
import subprocess
import sys

from factory.acceptance import CODES, PROJECTS
from factory.acceptance.protocol import encoded, require
from factory.acceptance.trees import inventory, publication, read_document
from factory.projects import HERE, TOOLCHAIN, Failure, command
from .check import check, prove
from .policy import decide, plan


def files(folder, *, with_schedule=False):
    items = inventory(folder, limit=1 << 40)
    allowed = {"audit.json", "bindings.json", "fleet.json", "weights/", "weights/release.json"}
    if with_schedule:
        allowed.update({"schedule.json", "vllm.json"})
    require(all(name in allowed or name.startswith("weights/") and name.endswith(("/", ".safetensors"))
                for name in items), "unexpected file in fleet input")
    require({"fleet.json", "weights/release.json"} <= items.keys(), "missing fleet order or manifest")
    manifest = read_document(folder / "weights/release.json", 4 << 20)
    require(manifest["probes"] is None, "probes must be null in the physical profile")
    ids = [row["id"] for row in manifest["layers"]]
    require(ids == sorted(set(ids)), "the physical recorder requires strictly ascending layer IDs")
    expected = set()
    for update in manifest["releases"]:
        for container in [update["trainer"], *(worker["weights"] for worker in update["workers"])]:
            for entry in container["files"]:
                expected.add("weights/" + entry["path"])
    require(expected == {n for n in items if n.endswith(".safetensors")},
            "unexpected, missing or non-local safetensors files")
    return items, manifest


def evaluate(root, folder, private, stage):
    items, manifest = files(folder)
    approved = plan(read_document(folder / "fleet.json", 1 << 20))
    details = {"model": approved["model"], "planSHA256": items["fleet.json"]["sha256"]}
    missing = sorted({"audit.json", "bindings.json"} - items.keys())
    if missing:
        return {"status": "pending", "summary": "Missing physical observations: " + ", ".join(missing),
                "details": {**details, "missing": missing}, "proofs": []}
    audit = read_document(folder / "audit.json", 4 << 20)
    bindings = read_document(folder / "bindings.json", 4 << 20)
    for name in PROJECTS["rollout"]:
        repo = root / name
        require(not repo.is_symlink() and (repo / "lean-toolchain").read_text().strip() == TOOLCHAIN,
                "expected trusted checkouts of the weight and cache projects")
        command(repo, "lake", "build")
    delivery, monitor, modules = check(folder, root, private)
    issue = decide(approved, manifest, delivery, audit, bindings, monitor)
    kernel = prove(stage / "proofs", approved, delivery["manifestSha256"], issue, modules, root)
    details.update(delivery={k: v for k, v in delivery.items() if k not in ("coverage", "artifacts")},
                   monitor=monitor, first=issue, kernel=kernel)
    proofs = ["proofs/" + name + ".lean" for name in [*modules, "Joint"]]
    require(files(folder)[0] == items, "input changed during verification")
    if issue:
        return {"status": "refuted", "summary": "Deployment failed the " + issue["kind"] + " check.",
                "details": details, "proofs": proofs}
    releases = [dict(model=approved["model"], layer=c["layer"], version=c["version"], weightsSHA256=c["digest"])
                for c in delivery["coverage"]]
    summary = (f'{delivery["comparedWords"]} tensor words checked across {delivery["world"]} ranks. '
               f'{len(approved["requests"])} calls and {manifest["numTokens"]} fresh tokens aligned.')
    return {"status": "accepted", "summary": summary, "proofs": proofs, "releases": releases, "details": details}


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
