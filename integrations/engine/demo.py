"""Stage one recorded CPU case without vLLM, PyTorch or network access."""
from __future__ import annotations

import argparse
from pathlib import Path
import sys

from factory.acceptance.protocol import encoded, require
from factory.acceptance.trees import inventory, publication, read_bytes
from factory.projects import Failure
from .capture import BASE, CASES


def stage(mode, out):
    require(mode in CASES, "unknown recorded case")
    with publication(out, None, marker="live.json") as (private, folder):
        src = BASE / "sample"
        inventory(src / "scheduler", folder / "scheduler")
        if mode == "stale":
            (folder / "scheduler/schedule.json").write_bytes(read_bytes(BASE / "recordings/stale-schedule.json", 1 << 20))
        (folder / "cold.json").write_bytes(read_bytes(src / "cold.json", 1 << 20))
        live = src / "live.json" if mode == "reset" else BASE / "recordings" / (mode + ".json")
        (folder / "live.json").write_bytes(read_bytes(live, 1 << 20))


def main():
    cli = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    cli.add_argument("--case", choices=CASES, default="reset")
    cli.add_argument("--out", type=Path, required=True)
    args = cli.parse_args()
    try:
        stage(args.case, args.out)
        sys.stdout.buffer.write(encoded(dict(staged=args.case)))
        return 0
    except (Failure, OSError, ValueError) as exc:
        print(f"could not stage example: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
