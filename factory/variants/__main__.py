"""Check controlled changes to eight pinned commands. Use a fresh output directory."""

import argparse
from pathlib import Path
from tempfile import TemporaryDirectory
import subprocess
import sys

from ..projects import HERE, Failure, read_json
from . import GENERATORS
from .runner import compare, run


def main():
    parser = argparse.ArgumentParser(prog="python3 -m factory.variants", description=__doc__)
    parser.add_argument("--root", type=Path, default=HERE.parent, help="parent of clean pinned checkouts")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--out", type=Path, help="new directory for records and proof sources")
    mode.add_argument("--verify", type=Path, help="rebuild and compare the contents of an existing run")
    parser.add_argument("--jobs", type=int, default=2)
    parser.add_argument("--check", action="store_true", help="require agreement with evidence/variants.json")
    parser.add_argument("labels", nargs="*", help="default all of " + ", ".join(GENERATORS))
    args = parser.parse_args()
    if (args.jobs < 1 or (args.out and (args.out.exists() or args.out.is_symlink())) or
            len(set(args.labels)) != len(args.labels) or not set(args.labels).issubset(GENERATORS)):
        parser.error("use positive --jobs, a fresh output directory and distinct known labels")
    if args.verify and (args.verify.is_symlink() or not args.verify.is_dir()):
        parser.error("use an existing ordinary directory for --verify")
    try:
        expected = None
        if args.check or args.verify:
            expected = read_json(HERE / "evidence/variants.json")
            if type(expected) is not dict or set(expected) != set(GENERATORS):
                raise Failure("incomplete published variant report")
        with TemporaryDirectory(prefix="lf-verification-") as tmp:
            dest = args.out.absolute() if args.out else Path(tmp) / "verified"
            data = run(args.root.resolve(), dest, args.labels or GENERATORS, args.jobs, expected)
            if args.verify:
                compare(dest, args.verify)
        for label, item in data.items():
            cases = item["variants"]
            remains = sum(v["exit"] == 1 and v["resultHolds"] for v in cases)
            print(f"{label}: {len(cases)} variants, {item['wrongBodies']} mismatched bodies rejected, "
                  f"original result holds for {remains} of the four refusals")
        return 0
    except (AssertionError, Failure, OSError, ValueError, KeyError, subprocess.SubprocessError) as exc:
        print(f"variants failed: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
