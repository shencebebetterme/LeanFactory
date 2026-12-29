"""Reissue certificates and trace each result to the checked witness and the library rule."""

from argparse import ArgumentParser
import json
from pathlib import Path
import sys

from ..projects import HERE, Failure, read_lock
from .runner import run


def main(argv=None):
    parser = ArgumentParser(description=__doc__, prog="python3 -m factory.derivations", allow_abbrev=False)
    parser.add_argument("--root", type=Path, default=HERE.parent, help="parent of the pinned project checkouts")
    parser.add_argument("--jobs", type=int, default=2, help="projects to build in parallel")
    parser.add_argument("--check", action="store_true", help="compare all selected results to the published report")
    parser.add_argument("--out", type=Path, help="write a fresh file, default stdout")
    parser.add_argument("projects", nargs="*", help="one or more project names, default all")
    args = parser.parse_args(argv)
    if args.jobs < 1 or not __debug__:
        parser.error("use positive --jobs and enable Python assertions")
    try:
        projects = {p.name: p for p in read_lock()}
        selected = args.projects or list(projects)
        if len(selected) != len(set(selected)) or not set(selected) <= projects.keys():
            parser.error("select distinct projects from the lock file")
        if args.out and (args.out.exists() or args.out.is_symlink()):
            parser.error("choose a fresh output path")
        report = run(args.root.resolve(), [projects[key] for key in selected], args.jobs, args.check)
        data = json.dumps(report, sort_keys=True, indent=2, allow_nan=False) + "\n"
        if args.out:
            with args.out.open("xb") as out:
                out.write(data.encode())
        else:
            sys.stdout.write(data)
        print(f"Checked {len(report)} derivations in {len(selected)} projects.", file=sys.stderr)
        return 0
    except (Failure, OSError, ValueError, AttributeError, KeyError, TypeError, RuntimeError, IndexError) as exc:
        print(f"derivations failed: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
