"""Recheck one deployment or a planned batch using pinned LeanFactory projects."""
from __future__ import annotations

import argparse
from dataclasses import replace
from pathlib import Path
import subprocess
import sys

from ..projects import HERE, Failure
from . import PROJECTS
from .plan import Bundle, Input, freeze_intent, parse, sample, seal
from .protocol import encoded, require
from .runner import execute, prepare, projects


def parser():
    cli = argparse.ArgumentParser(prog="python3 -BS -m factory.acceptance", description=__doc__, allow_abbrev=False)
    actions = cli.add_subparsers(dest="action", required=True)
    about = {
        "setup": "clone and build the selected pinned checkouts over HTTPS",
        "init": "create an editable local plan and case inputs",
        "intent": "fingerprint owner files before collecting measurements",
        "seal": "freeze a review plan against an input directory",
        "demo": "verify the three shipped offline examples",
        "rollout": "check model publication and physical cache reuse",
        "iceberg": "check an engine upgrade on frozen snapshots",
        "credit": "reconcile CCTP messages with confirmed ERC-20 credits",
        "batch": "run every case in a review plan",
    }
    for name, desc in about.items():
        p = actions.add_parser(name, help=desc, description=desc, allow_abbrev=False)
        if name == "init":
            p.add_argument("--out", type=Path, required=True, help="new workspace")
            p.add_argument("--only", choices=PROJECTS, nargs="+", help="limit to selected directions")
            p.add_argument("--root", type=Path, default=HERE.parent, help="parent of the project checkouts")
            p.add_argument("--scenario", choices=("sample", "physical", "runtime", "divergence", "cutover", "mismatch",
                                                   "reject", "waiting", "alternate", "overlap"),
                           default="sample")
            continue
        if name not in ("seal", "intent"):
            p.add_argument("--root", type=Path, default=HERE.parent, help="parent of the project checkouts")
            p.add_argument("--jobs", type=int, default=3, help="parallel builds and independent checks")
        if name == "setup":
            p.add_argument("directions", nargs="*", help="rollout, iceberg, credit (default all)")
            continue
        p.add_argument("--max-input-gib", type=int, default=1, help="per-case staging budget in GiB (1 to 1024)")
        if name in ("seal", "batch", "intent"):
            p.add_argument("plan", type=Path)
            p.add_argument("--inputs", type=Path, help="input tree (default inputs/ beside plan)")
        if name in ("seal", "intent"):
            p.add_argument("--out", type=Path, required=True, help="new plan file")
            continue
        if name in PROJECTS:
            p.add_argument("directory", type=Path, help="exported case directory")
        p.add_argument("--expect-plan", help="require this canonical sealed plan SHA-256")
        p.add_argument("--expect-intent", help="require the independently saved owner-file SHA-256")
        dest = p.add_mutually_exclusive_group(required=True)
        dest.add_argument("--out", type=Path, help="publish new evidence in a fresh directory")
        dest.add_argument("--verify", type=Path, help="rebuild and byte-compare a previous report as data")
    return cli


def run(args):
    action = args.action
    if action == "init":
        from .examples import scaffold
        return scaffold(args.out, args.only, args.scenario, args.root.resolve()), 0
    if action != "setup":
        require(1 <= args.max_input_gib <= 1024, "expected --max-input-gib between 1 and 1024")
        budget = args.max_input_gib << 30
    if action in ("seal", "intent"):
        save = seal if action == "seal" else freeze_intent
        return save(replace(parse(args.plan, args.inputs), budget=budget), args.out), 0
    require(1 <= args.jobs <= 16, "expected --jobs between 1 and 16")
    root = args.root.resolve()
    if action == "setup":
        require(set(args.directions) <= PROJECTS.keys(), "unknown direction")
        selected = projects(args.directions or PROJECTS)
        return {"ready": prepare(root, selected, args.jobs, clone=True)}, 0
    if action == "demo":
        bundle = sample()
    elif action == "batch":
        bundle = parse(args.plan, args.inputs)
    else:
        bundle = Bundle([Input(action, action, args.directory)])
    report = execute(root, replace(bundle, budget=budget), args.out, args.verify, args.jobs,
                     args.expect_plan, args.expect_intent)
    summary = {k: report[k] for k in ("status", "exit", "planSHA256", "intentSHA256")}
    summary.update(results={c["id"]: c["status"] for c in report["cases"]},
                   conflicts=len(report["conflicts"]), replayed=args.verify is not None)
    return summary, report["exit"]


def main(argv=None):
    args = parser().parse_args(argv)
    try:
        summary, code = run(args)
    except (Failure, OSError, ValueError, KeyError, IndexError, TypeError, ArithmeticError,
            RuntimeError, subprocess.TimeoutExpired) as exc:
        sys.stderr.buffer.write(encoded({"status": "invalid", "exit": 2, "error": ascii(str(exc))[1:-1]}))
        return 2
    sys.stdout.buffer.write(encoded(summary))
    return code


if __name__ == "__main__":
    sys.exit(main())
