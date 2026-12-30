"""Verify new JSON recordings using a pinned project and an independent Lean readback."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

from .certificates import invoke, sha
from .industrial import STUDIES
from .pair_cases import PAIRS
from .projects import HERE, TOOLCHAIN, Failure, check_revision, command, equal_json, parse_json, read_lock
from .readback import MODELS
from .readback.proof import check, modules
from .readback.runner import compare_rows, scalar_count


LABELS = tuple(name.removeprefix("lean-") for name in STUDIES)
LIMIT = 4 * 1024 * 1024


def read_trace(path: Path):
    if not path.is_file():
        raise Failure("expected a regular JSON file")
    with path.open("rb") as stream:
        raw = stream.read(LIMIT + 1)
    if len(raw) > LIMIT:
        raise Failure("recording larger than 4 MiB")
    doc = parse_json(raw.decode("utf-8"), "recording")
    if type(doc) is not dict:
        raise Failure("expected a JSON object")
    return raw, doc


def pending_ids(observation, key):
    ids = observation.get(key)
    if type(ids) is not list or any(type(i) is not int or i < 0 for i in ids):
        raise Failure(f"invalid {key} list")
    return ids


def verdict(label, code, observation):
    if (type(code) is not int or code not in (0, 1) or type(observation) is not dict
            or observation.get("verified") is not True or observation.get("accepted") is not (code == 0)):
        raise Failure("missing or inconsistent replay verdict")
    if label == "paid-inference" and code == 0:
        if pending_ids(observation, "pendingIds"):
            return "pending"
    if label == "ai-metering":
        state = observation.get("status")
        if code == 1 and state == "pending" and pending_ids(observation, "pending"):
            return "pending"
        if state != ("closed" if code == 0 else "mismatch"):
            raise Failure("inconsistent provider statement status")
        if code == 0 and pending_ids(observation, "pending"):
            raise Failure("closed statement still lists outstanding attempts")
    return "accepted" if code == 0 else "refuted"


def encode(value):
    return (json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + "\n").encode()


def one(folder: Path, label: str, case: Path, work: Path):
    """Copy once. Never compile a certificate from an input or previously saved directory."""
    raw, doc = read_trace(case)
    source, target = work / "input.json", work / "Replay.lean"
    source.write_bytes(raw)
    cli = [sys.executable, "-S", "scripts/verify.py", str(source)]
    proc = subprocess.run([*cli, "--write", str(target)], cwd=folder, capture_output=True,
                          timeout=300, env=dict(os.environ, PYTHONOPTIMIZE="0"))
    if proc.returncode not in (0, 1):
        raise Failure("no certificate issued\n" + proc.stderr[-800:].decode(errors="replace"))
    result = parse_json(proc.stdout, "issuance")
    state = verdict(label, proc.returncode, result)
    body = target.read_bytes()
    if not body.startswith(f"-- input-sha256 {sha(raw)}\n".encode()):
        raise Failure("certificate names a different input")
    verified = invoke(folder, cli + ["--verify", str(target)], proc.returncode)
    if (source.read_bytes() != raw or target.read_bytes() != body
            or not equal_json(result, parse_json(verified, "replay"))):
        raise Failure("input, proof or observations changed during replay")
    model = MODELS[label]
    view = model.project(doc)
    code = modules(label, PAIRS[label].anchor, [(body, model.reconstruct(view))])
    rows, axioms = check(folder, work, code, 1)
    compare_rows([view], rows)
    artifacts = {"Replay.lean": body, "record.json": encode(rows[0])}
    for name, text in code.items():
        artifacts[name + ".lean"] = text.encode()
    record = dict(inputSHA256=sha(raw), outcome=state, exit=proc.returncode, observation=result,
                  leanchecker=True, equalityAxioms=axioms["aligned1"], scalars=scalar_count(view),
                  files={k: sha(b) for k, b in artifacts.items()})
    return record, artifacts


def compare(expected, supplied):
    """Only compare bytes and relative names. Refuse links and extra entries."""
    def walk(directory):
        if directory.is_symlink() or not directory.is_dir():
            raise Failure("expected a directory without symbolic links")
        return {p.name: p for p in directory.iterdir()}

    left, right = walk(expected), walk(supplied)
    if left.keys() != right.keys():
        raise Failure("missing or extra evidence")
    for name, src in left.items():
        dst = right[name]
        if src.is_dir():
            compare(src, dst)
        elif (dst.is_symlink() or not dst.is_file() or src.stat().st_size != dst.stat().st_size
              or src.read_bytes() != dst.read_bytes()):
            raise Failure(f"different evidence for {src.name}")


def run(root, label, paths, dest):
    project = next((p for p in read_lock() if p.name == PAIRS[label].project), None)
    if project is None:
        raise Failure(f"missing pinned revision for {label}")
    folder = root / project.name
    check_revision(folder, project)
    command(folder, "lake", "build")
    records = []
    for i, path in enumerate(paths, 1):
        with TemporaryDirectory(prefix="lf-intake-") as tmp:
            try:
                record, files = one(folder, label, path, Path(tmp).resolve())
            except (Failure, OSError, ValueError, KeyError, TypeError, AttributeError, IndexError,
                    ArithmeticError, RuntimeError, subprocess.TimeoutExpired) as exc:
                raise Failure(f"record {i} ({path.name}): {exc}") from exc
        output = dest / f"R{i}"
        output.mkdir()
        for name, raw in files.items():
            (output / name).write_bytes(raw)
        records.append(record)
    check_revision(folder, project)
    report = dict(project=project.name, revision=project.revision, toolchain=TOOLCHAIN,
                  label=label, records=records)
    (dest / "report.json").write_bytes(encode(report))
    return report


def status(records):
    states = {row["outcome"] for row in records}
    if not states or not states <= {"accepted", "refuted", "pending"}:
        raise Failure("missing or unknown outcome")
    if "refuted" in states:
        return 1
    return 3 if "pending" in states else 0


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("label", choices=LABELS)
    parser.add_argument("traces", type=Path, nargs="+", help="JSON files, in report order")
    parser.add_argument("--root", type=Path, default=HERE.parent, help="parent of trusted project checkouts")
    dest = parser.add_mutually_exclusive_group(required=True)
    dest.add_argument("--out", type=Path, help="a fresh directory for the report and Lean sources")
    dest.add_argument("--verify", type=Path, help="compare all files of an earlier result as data")
    args = parser.parse_args(argv)
    if args.out and (args.out.exists() or args.out.is_symlink()):
        parser.error("choose a fresh output directory")
    parent = args.out.parent.resolve() if args.out else None
    try:
        with TemporaryDirectory(dir=parent, prefix=".intake-") as tmp:
            generated = Path(tmp)
            report = run(args.root.resolve(), args.label, args.traces, generated)
            code = status(report["records"])
            if args.verify:
                compare(generated, args.verify)
            else:
                # Exclusive creation avoids overwriting a previous result.
                # Publish the report only after all proofs are in place.
                args.out.mkdir(mode=0o700)
                for i in range(1, len(report["records"]) + 1):
                    (generated / f"R{i}").rename(args.out / f"R{i}")
                (generated / "report.json").rename(args.out / "report.json")
        print(json.dumps(report, sort_keys=True, allow_nan=False))
        return code
    except (Failure, OSError, ValueError, KeyError, TypeError, AttributeError, IndexError,
            ArithmeticError, RuntimeError, subprocess.TimeoutExpired) as exc:
        print(f"intake failed: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
