"""Recompute selected observations on the inputs used in the proof audit."""

import argparse
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

from ..certificates import invoke, sha
from ..json_forms import compact
from ..projects import HERE, Failure, check_revision, command, equal_json, parse_json, read_json, read_lock
from ..scorecard import reports
from . import GENERATORS, PAIRS, generate
from .proof import outcome
from .runner import emit


def worker_args(label, folder, venvs):
    if label in {"custody", "receipt-window"}:
        script = Path(__file__).parent / "live" / (label.replace("-", "_") + ".mjs")
        return ["node", str(script), str(folder)]
    python = venvs / folder.name / ".venv/bin/python"
    return [str(python), "-m", "factory.variants.live", label, str(folder)]


def accepts(label, observation):
    """Evaluate only the comparisons made by this particular local experiment."""
    if label in {"continuation", "workers"}:
        return observation["errors"] == {}
    if label == "kv-decode":
        return all(observation[key] == 0 for key in
                   ("bad_gathers", "cache_changes", "support_changes", "context_changes", "logit_changes"))
    if label == "receipt-window":
        return observation["valid"]
    if label == "window":
        return observation["differentOrigins"] == 0
    if label == "groups":
        return observation["manualIds"] == observation["fullIds"] and "witness" not in observation
    if label == "custody":
        return observation["firstExcess"] is None
    if label == "overlap":
        return observation["accepted"]
    raise Failure(f"unknown experiment {label}")


def bind(label, spec, changes, certificate, issued, observed):
    if type(observed) is not dict or set(issued) != set(observed) or set(observed) != {c.tag for c in changes}:
        raise Failure(f"missing or unexpected measurements for {label}")
    linked = {}
    for change, row in zip(changes, certificate["variants"], strict=True):
        tag = change.tag
        witness, result, _ = outcome(label, spec, change)
        if (tag != row["tag"] or sha(change.raw) != row["inputSHA256"] or
                issued[tag] != row["certificate"]["sha256"] or
                not equal_json(change.status, row["exit"]) or change.reason != row["reason"] or
                witness is not row["witnessHolds"] or result is not row["resultHolds"]):
            raise Failure(f"unbound measurement for {label}/{tag}")
        item = observed[tag]
        if accepts(label, item) is not (change.status == 0):
            raise Failure(f"comparison disagrees with the expected decision for {label}/{tag}")
        if label == "kv-decode" and item["same_events"] is not result:
            raise Failure(f"unexpected event-stream equality for {tag}")
        linked[tag] = dict(inputSHA256=sha(change.raw), proofSHA256=issued[tag], measured=item)
    return linked


def measure(root, venvs, labels, jobs):
    _, live = reports()
    projects = {p.name: p for p in read_lock()}
    offline = read_json(HERE / "evidence/variants.json")

    def replay(label):
        spec = PAIRS[label]
        project = projects[spec.project]
        folder = root / spec.project
        check_revision(folder, project)
        command(folder, "lake", "build")
        with TemporaryDirectory(prefix="lf-measure-") as tmp:
            work = Path(tmp).resolve()
            sources, changes = generate(folder, label, live[spec.project]["compared"], work / "captures")
            issued = {x.tag: sha(emit(folder, work, spec, x.raw, x.tag, x.status)[2]) for x in changes}
        proof = offline[label]
        if (proof["project"] != project.name or proof["revision"] != project.revision or
                proof["sources"] != {name: sha(raw) for name, raw in sources.items()}):
            raise Failure(f"wrong proof sources for {label}")
        records = {x.tag: parse_json(x.raw, x.tag) for x in changes}
        if any(compact(records[x.tag]) + b"\n" != x.raw for x in changes):
            raise Failure("the measurement payload does not reproduce the signed records")
        output = invoke(HERE, worker_args(label, folder, venvs), stdin=compact(records), timeout=300)
        linked = bind(label, spec, changes, proof, issued, parse_json(output, label))
        check_revision(folder, project)
        return linked

    with ThreadPoolExecutor(max_workers=jobs) as pool:
        return dict(zip(labels, pool.map(replay, labels), strict=True))


def main():
    parser = argparse.ArgumentParser(prog="python3 -m factory.variants.measure", description=__doc__)
    parser.add_argument("--root", type=Path, default=HERE.parent)
    parser.add_argument("--venvs", type=Path, help="separate parent for project/.venv/bin/python")
    parser.add_argument("--jobs", type=int, default=2)
    parser.add_argument("--out", type=Path, required=True, help="fresh JSON file")
    parser.add_argument("--check", action="store_true", help="compare to evidence/measurements.json")
    parser.add_argument("labels", nargs="*", help="default all of " + ", ".join(GENERATORS))
    args = parser.parse_args()
    labels = args.labels or list(GENERATORS)
    if (args.jobs < 1 or args.out.exists() or args.out.is_symlink() or
            len(set(labels)) != len(labels) or not set(labels).issubset(GENERATORS)):
        parser.error("use positive --jobs, a fresh output file and distinct known labels")
    try:
        data = measure(args.root.resolve(), (args.venvs or args.root).resolve(), labels, args.jobs)
        if args.check:
            saved = read_json(HERE / "evidence/measurements.json")
            if set(saved) != set(GENERATORS) or not equal_json(data, {k: saved[k] for k in labels}):
                raise Failure("fresh comparisons do not match the published measurements")
        with args.out.open("x", encoding="utf-8") as out:
            json.dump(data, out, indent=2, sort_keys=True)
            out.write("\n")
        print(f"Matched {sum(map(len, data.values()))} variants across {len(labels)} commands.")
        return 0
    except (AssertionError, Failure, KeyError, OSError, ValueError, subprocess.SubprocessError) as exc:
        print(f"measurement failed: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
