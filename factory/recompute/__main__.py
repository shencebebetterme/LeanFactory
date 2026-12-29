"""Recompute selected facts from pinned recordings or a matching Lean readback directory."""

import argparse
import json
from pathlib import Path
import re
import sys

from ..projects import Failure, HERE
from ..readback import MODELS
from .differences import comparison
from .replay import run
from .sources import archived_records, checkout_records, evidence


def main(argv=None):
    parser = argparse.ArgumentParser(prog="python3 -m factory.recompute", description=__doc__, allow_abbrev=False)
    source = parser.add_mutually_exclusive_group()
    source.add_argument("--root", type=Path, default=HERE.parent, help="parent of clean pinned projects")
    source.add_argument("--readback", type=Path, help="check an existing readback directory as data only")
    parser.add_argument("--check", action="store_true", help="also compare with evidence/recompute.json")
    parser.add_argument("--out", type=Path, help="new JSON file, default stdout")
    parser.add_argument("--diff", nargs=2, metavar=("LEFT", "RIGHT"), help="show projected differences, e.g. R1 R3")
    parser.add_argument("--limit", type=int, help="maximum changes to print with --diff (default 8)")
    parser.add_argument("labels", nargs="*", help="default all of " + ", ".join(MODELS))
    args = parser.parse_args(argv)
    labels = args.labels or list(MODELS)
    if len(set(labels)) != len(labels) or not set(labels) <= MODELS.keys():
        parser.error("select distinct known labels")
    if args.limit is not None and (args.limit < 1 or not args.diff):
        parser.error("use a positive --limit with --diff")
    if args.diff and (len(labels) != 1 or len(set(args.diff)) != 2 or
                      not all(re.fullmatch("R[1-9][0-9]{0,3}", x) for x in args.diff)):
        parser.error("select one label and two different record names such as R1 R3")
    try:
        reference = evidence()
        if args.diff:
            left, right = [int(x[1:]) for x in args.diff]
            if max(left, right) > len(reference[labels[0]]["inputs"]):
                parser.error("record number outside the selected series")
        if args.out:
            if args.out.exists() or args.out.is_symlink():
                parser.error("choose a new output file")
            if args.readback and args.out.resolve().is_relative_to(args.readback.resolve()):
                parser.error("keep output outside the input directory")
        if args.readback:
            if args.readback.is_symlink() or not args.readback.is_dir():
                parser.error("expected an ordinary readback directory")
            rows = archived_records(args.readback, labels, reference)
        else:
            rows = checkout_records(args.root.resolve(), labels, reference)
        report = run(rows, reference, args.check)
        if args.diff:
            group = rows[labels[0]]
            report = {labels[0]: comparison(group[left - 1], group[right - 1], args.limit or 8)}
        payload = json.dumps(report, sort_keys=True, indent=2) + "\n"
        if args.out:
            with args.out.open("xb") as stream:
                stream.write(payload.encode())
        else:
            sys.stdout.write(payload)
        return 0
    except (Failure, ValueError, OSError, TypeError, KeyError, IndexError, RuntimeError) as exc:
        print(f"recompute failed: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
