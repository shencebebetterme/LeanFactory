"""Stage offline two-backend accept, conflict and coverage controls."""
import argparse
from pathlib import Path
import sys

from factory.acceptance.protocol import encoded
from factory.projects import Failure
from .pack import pack

BASE = Path(__file__).resolve().parent
CASES = ("matched", "collision", "gap")


def stage(case, out, native=None, captures=None):
    native = native or BASE.parent / "engine/sample"
    sources = captures or BASE / "recordings"
    selected = "collision" if case == "collision" else "matched"
    return pack(out, native, [("tp2", sources / selected)], "local/llama-64-bf16", [41, 42],
                3 if case == "gap" else 2)


def main():
    cli = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    cli.add_argument("--case", choices=CASES, default="matched")
    cli.add_argument("--out", type=Path, required=True)
    args = cli.parse_args()
    try:
        sys.stdout.buffer.write(encoded(stage(args.case, args.out)))
    except (Failure, OSError, ValueError) as exc:
        cli.error(str(exc))


if __name__ == "__main__":
    main()
