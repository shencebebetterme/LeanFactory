#!/usr/bin/env python3
"""List, clone and check LeanFactory projects."""
import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
import json
from pathlib import Path
import sys
from subprocess import TimeoutExpired

from factory.certify import Selection, select_profile
from factory.crosscheck import Crosscheck
from factory.profiles import PROFILES
from factory.guide import ROUTES, TOPICS, select
from factory.tour import demo, format_demo, suite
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
        ("certify", "reissue and challenge the selected input-bound certificates"),
        ("crosscheck", "try all input and certificate pairings for each comparison command"),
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
        if cmd == "certify":
            sub.add_argument("--profile", choices=["all", "primary", *PROFILES], default="all",
                             help="primary only, one named replay, or all paths of the selected projects")
            sub.add_argument("--artifacts", type=Path, help="new directory for checked Lean sources")
        if cmd in ("check", "demo", "certify", "crosscheck"):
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
    if output_file and (output_file.exists() or output_file.is_symlink()):
        parser.error("report already exists, choose a fresh file")
    root = opts.root.resolve()
    if opts.cmd == "certify":
        selected = select_profile(selected, opts.profile)
        if opts.artifacts is not None and output_file is not None and opts.artifacts.resolve() == output_file.resolve():
            parser.error("use different report and artifact paths")
        selection = Selection(root, opts.profile, opts.artifacts)
    if opts.cmd == "crosscheck":
        selection = Crosscheck(root)
    if opts.cmd == "suite":
        opts.logs.mkdir()

    def run(p):
        if opts.cmd == "clone":
            return checkout(root, p, opts.https)
        if opts.cmd in ("certify", "crosscheck"):
            return selection.run(p)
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
            except (Failure, OSError, ValueError, KeyError, TimeoutExpired) as e:
                failed[name] = str(e)
                print(f"FAIL  {name}  {e}", file=sys.stderr, flush=True)
                continue
            detail = result
            if opts.cmd == "check":
                detail = (f"{result['modules']:3} modules  {result['theorems']:5} theorem declarations"
                          f"  @ {result['revision'][:9]}" + (" dirty" if result["dirty"] else ""))
            elif opts.cmd == "demo":
                result, outputs = result
                detail = format_demo(result, outputs, show_output=not output_file)
            elif opts.cmd == "certify":
                detail = ", ".join(f"{r['label']} (issue {r['issued']}, verify {r['verified']})"
                                   for r in result["paths"])
            elif opts.cmd == "crosscheck":
                size = len(result["order"])
                detail = (f"{result['label']} {size}x{size} pairs, {size * (size - 1)} mismatches rejected, "
                          f"{len(result['fresh'])} extra kernel replays")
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
    except (Failure, OSError, ValueError, KeyError, TimeoutExpired) as exc:
        sys.exit(f"error: {exc}")
