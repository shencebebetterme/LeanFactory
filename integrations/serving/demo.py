"""Prepare an offline case from real HF projection and vLLM V1 scheduler recordings."""
from __future__ import annotations

import argparse
from pathlib import Path
import shutil

from factory.acceptance.protocol import encoded
from factory.acceptance.trees import publication, read_document
from factory.projects import HERE, Failure
from integrations.fleet.demo import stage as physical
from .pack import order

CASES = ("reset", "salt", "stale", "disagree", "handoff", "drift", "pending")
BASE = Path(__file__).resolve().parent


def stage(root, case, output):
    physical(root, case if case in ("handoff", "drift") else "good", output)
    approved = order(read_document(output / "fleet.json"), 6, 4)
    if case == "disagree":
        approved["requests"][-1]["tokens"][-1] = 9
    (output / "vllm.json").write_bytes(encoded(approved))
    if case != "pending":
        saved = case if case in ("reset", "salt", "stale", "disagree") else "reset"
        shutil.copyfile(BASE / f"recordings/{saved}.json", output / "schedule.json")


def main():
    cli = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    cli.add_argument("--root", type=Path, default=HERE.parent)
    cli.add_argument("--case", choices=CASES, default="reset")
    cli.add_argument("--out", type=Path, required=True)
    args = cli.parse_args()
    try:
        with publication(args.out, None, marker="fleet.json") as (_, folder):
            stage(args.root.resolve(), args.case, folder)
    except (Failure, OSError, ValueError) as exc:
        cli.error(str(exc))


if __name__ == "__main__":
    main()
