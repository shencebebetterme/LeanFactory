"""Join a physical deployment and a vLLM V1 capture, or capture using the approved requests."""
from __future__ import annotations

import argparse
from pathlib import Path
import shutil
import subprocess
import sys

from factory.acceptance.protocol import digest, encoded, require, sha
from factory.acceptance.trees import inventory, publication, read_document
from factory.projects import HERE, Failure
from integrations.fleet.policy import plan as device_plan
from integrations.fleet.run import files
from integrations.vllm.capture import capture
from integrations.vllm.policy import plan, validate
from integrations.vllm.run import inputs


def order(owner, blocks, size):
    require(all(r["adapter"] == 0 for r in owner["requests"]), "only the base adapter is scheduled")
    return plan(dict(schema="vllm-prefix-order-v1", model=owner["model"],
                     manifestSHA256=owner["manifestSHA256"], blockSize=size, numBlocks=blocks,
                     requests=[{k: r[k] for k in ("request", "version", "tokens", "past")}
                               for r in owner["requests"]]))


def join(args):
    for src in (args.device, args.scheduler):
        if src:
            require(not src.is_symlink() and not args.out.resolve().is_relative_to(src.resolve()),
                    "keep outputs outside both input trees")
    with publication(args.out, None, marker="schedule.json") as (work, stage):
        saved = work / "device"
        device = inventory(args.device, saved, 1 << 40)
        files(saved)
        owner = device_plan(read_document(saved / "fleet.json", 1 << 20))
        require({"bindings.json", "audit.json"} <= device.keys(), "incomplete physical capture")
        require(args.expect_fleet is None or digest(args.expect_fleet) == device["fleet.json"]["sha256"],
                "physical order pin mismatch")
        if args.scheduler:
            require(args.blocks is None and args.block_size is None, "geometry comes from the recorded scheduler")
            scheduler = work / "schedule"
            inventory(args.scheduler, scheduler, 1 << 40)
        else:
            require(args.blocks is not None and args.block_size is not None, "specify --blocks and --block-size")
            approved = work / "approved"
            approved.mkdir()
            raw = encoded(order(owner, args.blocks, args.block_size))
            (approved / "vllm.json").write_bytes(raw)
            shutil.copytree(saved / "weights", approved / "weights")
            scheduler = work / "captured"
            capture(argparse.Namespace(root=args.root, input=approved, out=scheduler,
                                       expect_order=args.expect_order or sha(raw), case=args.capture))
        recorded, _, _ = inputs(scheduler)
        require(args.expect_order is None or digest(args.expect_order) == recorded["vllm.json"]["sha256"],
                "scheduler order pin mismatch")
        require("schedule.json" in recorded, "missing scheduled calls")
        validate(read_document(scheduler / "schedule.json", 4 << 20))

        def weights(entries):
            return {k: v for k, v in entries.items() if k.startswith("weights/")}

        require(weights(device) == weights(recorded), "scheduler and device must use identical release files")
        for child in saved.iterdir():
            child.rename(stage / child.name)
        for name in ("vllm.json", "schedule.json"):
            (scheduler / name).rename(stage / name)
        joined, _ = files(stage, with_schedule=True)
        require(joined == {**device, **recorded}, "joined evidence changed")
    return dict(fleetSHA256=device["fleet.json"]["sha256"], orderSHA256=recorded["vllm.json"]["sha256"],
                manifestSHA256=device["weights/release.json"]["sha256"], scheduleSHA256=recorded["schedule.json"]["sha256"])


def main():
    cli = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    cli.add_argument("--device", type=Path, required=True, help="a complete physical fleet input")
    mode = cli.add_mutually_exclusive_group(required=True)
    mode.add_argument("--scheduler", type=Path, help="a complete, separately recorded scheduler input")
    mode.add_argument("--capture", choices=("reset", "salt", "stale"), help="schedule the approved fleet requests")
    cli.add_argument("--blocks", type=int, help="vLLM pool size, including the null block")
    cli.add_argument("--block-size", type=int, help="tokens per scheduler block")
    cli.add_argument("--expect-fleet", help="independent SHA-256 of fleet.json")
    cli.add_argument("--expect-order", help="independent SHA-256 of vllm.json")
    cli.add_argument("--root", type=Path, default=HERE.parent)
    cli.add_argument("--out", type=Path, required=True)
    args = cli.parse_args()
    try:
        sys.stdout.buffer.write(encoded(join(args)))
    except (Failure, OSError, ValueError, TypeError, LookupError, ArithmeticError, RuntimeError,
            subprocess.TimeoutExpired) as exc:
        cli.error(str(exc))


if __name__ == "__main__":
    main()
