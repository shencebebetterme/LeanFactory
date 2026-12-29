"""Shared local CLI for controlled inputs and independent Lean readback."""

import argparse
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

from .projects import HERE, Failure, read_json
from .variants.runner import compare


def experiment_cli(name, description, available, run, summarize):
    parser = argparse.ArgumentParser(prog=f"python3 -m factory.{name}", description=description)
    parser.add_argument("--root", type=Path, default=HERE.parent, help="parent of clean pinned checkouts")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--out", type=Path, help="new directory for records and proof sources")
    mode.add_argument("--verify", type=Path, help="rebuild and compare the contents of an existing run")
    parser.add_argument("--jobs", type=int, default=2)
    parser.add_argument("--check", action="store_true", help=f"require agreement with evidence/{name}.json")
    parser.add_argument("labels", nargs="*", help="default all of " + ", ".join(available))
    args = parser.parse_args()
    if (args.jobs < 1 or (args.out and (args.out.exists() or args.out.is_symlink())) or
            len(set(args.labels)) != len(args.labels) or not set(args.labels).issubset(available)):
        parser.error("use positive --jobs, a fresh output directory and distinct known labels")
    if args.verify and (args.verify.is_symlink() or not args.verify.is_dir()):
        parser.error("use an existing ordinary directory for --verify")
    try:
        expected = None
        if args.check or args.verify:
            expected = read_json(HERE / f"evidence/{name}.json")
            if type(expected) is not dict or set(expected) != set(available):
                raise Failure(f"incomplete published {name} report")
        with TemporaryDirectory(prefix="lf-verification-") as tmp:
            dest = args.out.absolute() if args.out else Path(tmp) / "verified"
            data = run(args.root.resolve(), dest, args.labels or available, args.jobs, expected)
            if args.verify:
                compare(dest, args.verify)
        for label, item in data.items():
            print(f"{label}: {summarize(item)}")
        return 0
    except (AssertionError, Failure, OSError, ValueError, KeyError, TypeError, IndexError,
            subprocess.SubprocessError) as exc:
        print(f"{name} failed: {exc}", file=sys.stderr)
        return 1
