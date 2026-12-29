#!/usr/bin/env python3
"""List, clone and check Lean Portfolio projects."""
import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
import json
from pathlib import Path
import sys

from factory.guide import ROUTES, TOPICS, select
from factory.tour import demo, suite
from factory.projects import HERE, TOOLCHAIN, Failure, audit, checkout, read_lock


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=HERE.parent, help="parent of the checkouts")
    parser.add_argument("--jobs", type=int, default=2, help="parallel checkouts (default 2)")
    subs = parser.add_subparsers(dest="cmd", required=True)
    for cmd, description in [
        ("list", "print the selected pins"),
        ("clone", "clone missing checkouts without overwriting any existing ones"),
        ("check", "build and audit every tracked library module"),
        ("demo", "locate representative proofs and run the directory examples"),
        ("suite", "run the selected projects' local test suites"),
    ]:
        sub = subs.add_parser(cmd, help=description)
        sub.add_argument("projects", nargs="*", help="repository names, new, extended, existing, topics (" +
                         ", ".join(TOPICS) + ") or routes (" + ", ".join(ROUTES) + "), default all")
        if cmd == "clone":
            sub.add_argument("--https", action="store_true", help="use HTTPS instead of SSH")
        if cmd == "check":
            sub.add_argument("--working-tree", action="store_true", help="allow dirty or unpinned trees")
        if cmd == "suite":
            sub.add_argument("--logs", type=Path, required=True, help="fresh directory for test logs")
        if cmd in ("check", "demo"):
            sub.add_argument("--report", type=Path, help="save a new JSON report, including any failures")
    opts = parser.parse_args()
    if opts.jobs < 1:
        parser.error("use --jobs N with N >= 1")
    selected = select(read_lock(), opts.projects)
    if opts.cmd == "list":
        for p in selected:
            print(f"{p.group:9} {p.name:34} {p.revision}")
        return 0
    output_file = getattr(opts, "report", None)
    if output_file and output_file.exists():
        parser.error("report already exists, choose a fresh file")
    root = opts.root.resolve()
    if opts.cmd == "suite":
        opts.logs.mkdir()

    def run(p):
        if opts.cmd == "clone":
            return checkout(root, p, opts.https)
        if opts.cmd == "demo":
            return demo(root / p.name, p)
        if opts.cmd == "suite":
            return suite(root / p.name, p, opts.logs)
        return audit(root / p.name, p, opts.working_tree)

    passed, failed = {}, {}
    with ThreadPoolExecutor(max_workers=opts.jobs) as pool:
        tasks = {pool.submit(run, p): p.name for p in selected}
        for task in as_completed(tasks):
            name = tasks[task]
            try:
                result = task.result()
            except (Failure, OSError, ValueError, KeyError) as e:
                failed[name] = str(e)
                print(f"FAIL  {name}  {e}", file=sys.stderr, flush=True)
                continue
            detail = result
            if opts.cmd == "check":
                detail = (f"{result['modules']:3} modules  {result['theorems']:5} theorem declarations"
                          f"  @ {result['revision'][:9]}" + (" dirty" if result["dirty"] else ""))
            elif opts.cmd == "demo":
                result, output = result
                detail = (f"{result['proof']}:{result['line']}  {result['theorem']}\n"
                          f"  $ {result['command']}  (exit {result['exit']})")
                if output and not output_file:
                    detail += "\n  " + output[:800] + ("…" if len(output) > 800 else "")
                if counter := result.get("counterexample"):
                    detail += (f"\n  $ {counter['command']}  (expected exit {counter['exit']}, "
                               f"{counter['signal']})")
            passed[name] = result
            print(f"OK    {name:34} {detail}", flush=True)
    print(f"{len(passed)}/{len(selected)} passed")
    if output_file:
        report = dict(toolchain=TOOLCHAIN, working_tree=getattr(opts, "working_tree", False),
                      projects=[passed[p.name] for p in selected if p.name in passed],
                      errors=failed)
        with output_file.open("x") as f:
            json.dump(report, f, indent=2, sort_keys=True)
            f.write("\n")
    return int(bool(failed))


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (Failure, OSError, ValueError, KeyError) as exc:
        sys.exit(f"error: {exc}")
