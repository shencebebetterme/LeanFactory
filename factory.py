#!/usr/bin/env python3
"""List, clone and check Lean Portfolio projects."""
import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
import json
from pathlib import Path
import sys

from factory.projects import HERE, TOOLCHAIN, Failure, audit, checkout, read_lock


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=HERE.parent, help="parent of the checkouts")
    parser.add_argument("--jobs", type=int, default=2, help="parallel checkouts (default 2)")
    subs = parser.add_subparsers(dest="cmd", required=True)
    for cmd in ["list", "clone", "check"]:
        sub = subs.add_parser(cmd)
        sub.add_argument("projects", nargs="*", help="names or groups: new, extended, existing (default all)")
        if cmd == "clone":
            sub.add_argument("--https", action="store_true", help="use HTTPS instead of SSH")
        if cmd == "check":
            sub.add_argument("--working-tree", action="store_true", help="allow dirty or unpinned trees")
            sub.add_argument("--report", type=Path, help="save a new JSON report, including any failures")
    opts = parser.parse_args()
    if opts.jobs < 1:
        parser.error("use --jobs N with N >= 1")
    projects = read_lock()
    names = set(opts.projects)
    bad = names - {p.name for p in projects} - {p.group for p in projects}
    if bad:
        parser.error("unknown selection: " + ", ".join(sorted(bad)))
    selected = [p for p in projects if not names or {p.group, p.name} & names]
    if opts.cmd == "list":
        for p in selected:
            print(f"{p.group:9} {p.name:34} {p.revision}")
        return 0
    if opts.cmd == "check" and opts.report and opts.report.exists():
        parser.error("report already exists, choose a fresh file")
    root = opts.root.resolve()
    passed, failed = {}, {}
    with ThreadPoolExecutor(max_workers=opts.jobs) as pool:
        tasks = {
            (pool.submit(checkout, root, p, opts.https) if opts.cmd == "clone"
             else pool.submit(audit, root / p.name, p, opts.working_tree)): p.name
            for p in selected
        }
        for task in as_completed(tasks):
            name = tasks[task]
            try:
                result = task.result()
            except (Failure, OSError, ValueError, KeyError) as e:
                failed[name] = str(e)
                print(f"FAIL  {name}  {e}", file=sys.stderr, flush=True)
                continue
            passed[name] = result
            detail = result
            if opts.cmd == "check":
                detail = (f"{result['modules']:3} modules  {result['theorems']:5} theorem declarations"
                          f"  @ {result['revision'][:9]}" + (" dirty" if result["dirty"] else ""))
            print(f"OK    {name:34} {detail}", flush=True)
    print(f"{len(passed)}/{len(selected)} passed")
    if opts.cmd == "check" and opts.report:
        report = dict(toolchain=TOOLCHAIN, working_tree=opts.working_tree,
                      projects=[passed[p.name] for p in selected if p.name in passed],
                      errors=failed)
        with opts.report.open("x") as f:
            json.dump(report, f, indent=2, sort_keys=True)
            f.write("\n")
    return int(bool(failed))


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (Failure, OSError, ValueError, KeyError) as exc:
        sys.exit(f"error: {exc}")
