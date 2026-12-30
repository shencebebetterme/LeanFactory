"""Compare two PyIceberg readers on 20 queries and prove limits of page checks."""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
import csv
import io
import json
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory

from .certificates import invoke, sha
from .intake import compare, encode
from .joins import prove
from .projects import HERE, TOOLCHAIN, Failure, check_revision, command, equal_json, parse_json, read_lock

ARCHIVE = HERE / "examples/iceberg"
# Minimum amount, first file, page length.
QUERIES = ((0, 1, 1), (0, 1, 2), (7, 1, 0), (7, 1, 1), (7, 1, 2),
           (7, 1, 3), (7, 1, 4), (8, 1, 2), (9, 1, 2), (7, 0, 2))
SNAPSHOTS = (202, 303)
VERSIONS = {"post": "0.10.0", "old": "0.10.0", "new": "0.12.0"}
KEYS = [(snapshot, i, mode) for snapshot in SNAPSHOTS for i in range(1, len(QUERIES) + 1)
        for mode in VERSIONS]
PAIRS = [k for k in KEYS if k[2] != "post"]


def location(key):
    snapshot, i, mode = key
    return f"S{snapshot}/Q{i:02d}/{mode}"


def line(trace):
    return json.dumps(trace, separators=(",", ":"), allow_nan=False) + "\n"


def data(trace):
    # Restore exactly the serialization emitted by the capture program.
    return (json.dumps(trace, indent=2, allow_nan=False) + "\n").encode()


def validate(key, trace):
    snapshot, i, mode = key
    minimum, first, limit = QUERIES[i - 1]
    query = dict(minimum=minimum, fromFile=first, limit=limit, pushdown=mode != "post")
    if (not equal_json(trace["query"], query) or trace["source"]["pyiceberg"] != VERSIONS[mode]
            or not equal_json(trace["snapshot"], dict(id=snapshot, sequence=snapshot // 101))):
        raise Failure(f"wrong query, version or snapshot at {location(key)}")


def capture(folder, base, key, tables):
    snapshot, i, mode = key
    m, first, limit = QUERIES[i - 1]
    target = base / location(key)
    args = [".venv/bin/python", "scripts/capture.py", str(target), "--metadata", tables[snapshot],
            "--minimum", str(m), "--from-file", str(first), "--limit", str(limit)]
    if mode != "new":
        args += ["--reader", ".venv/legacy/bin/python"]
    if mode == "post":
        args.append("--post-filter")
    invoke(folder, args)


def load(folder, work, pool, live):
    lines = (ARCHIVE / "records.jsonl").read_text().splitlines(keepends=True)
    if len(lines) != len(KEYS):
        raise Failure("incomplete Iceberg recording grid")
    if live:
        with TemporaryDirectory(prefix="lf-table-") as tmp:
            tables = {}
            for sid in SNAPSHOTS:
                defer = ["--defer"] if sid == 303 else []
                tables[sid] = command(folder, ".venv/bin/python", "scripts/fixture.py", str(Path(tmp) / str(sid)),
                                      *defer).strip()
            list(pool.map(lambda key: capture(folder, work, key, tables), KEYS))
    traces = {}
    for key, raw in zip(KEYS, lines, strict=True):
        name = location(key)
        trace = parse_json(raw, name)
        validate(key, trace)
        if raw != line(trace):
            raise Failure(f"unexpected archive encoding at {name}")
        path = work / name / "scan.json"
        if not live:
            path.parent.mkdir(parents=True)
            path.write_bytes(data(trace))
        if path.read_bytes() != data(trace):
            raise Failure(f"different capture at {name}")
        traces[key] = trace
    return traces


def rows(trace):
    # For a downstream file predicate, the instrumented scan still contains
    # earlier files. Compare the logical multiset, retaining duplicate rows.
    return sorted(r for r in trace["scan"] if r[0] >= trace["query"]["fromFile"])


def check_pair(ref, test, result):
    expected, actual = rows(ref), rows(test)
    a, b = ref["page"], test["page"]
    same = expected == actual
    page = a == b
    amounts = [r[2] for r in a] == [r[2] for r in b]
    if not (expected == ref["duck"] == test["duck"] and a == ref["duckPage"] == test["duckPage"]
            and a == expected[:ref["query"]["limit"]] and b == actual[:test["query"]["limit"]]):
        raise Failure("independent ordered scan or DuckDB comparison differs")
    fields = dict(verified=True, accepted=same and page, sameRows=same, samePage=page, sameAmounts=amounts,
                  referencePage=a, candidatePage=b)
    if any(not equal_json(result[k], v) for k, v in fields.items()):
        raise Failure("inconsistent Iceberg verdict")
    return same, page, amounts


def check_one(folder, work, traces, key):
    snapshot, i, mode = key
    reference = (snapshot, i, "post")
    a, b = traces[reference], traces[key]
    before, after = (work / location(k) / "scan.json" for k in (reference, key))
    proof = after.parent / "Compare.lean"
    command_line = [sys.executable, "-EBS", "scripts/compare.py", str(before), str(after), "--write", str(proof)]
    failed = snapshot == 202 and mode == "old" and i <= 8
    raw = invoke(folder, command_line, int(failed))
    decision = parse_json(raw, location(key))
    same, page, amounts = check_pair(a, b, decision)
    source = proof.read_text()
    if (before.read_bytes() != data(a) or after.read_bytes() != data(b)
            or re.findall(r"^-- input-sha256 (\w+)$", source, re.M) != [sha(data(a)), sha(data(b))]
            or re.findall(r"^import .+$", source, re.M) != ["import Iceberg"]):
        raise Failure(f"unbound comparison at {location(key)}")
    (after.parent / "decision.json").write_bytes(raw)
    label = f"S{snapshot}Q{i:02d}{mode}"
    name = {"S202Q01old": "First", "S202Q05old": "Ties"}.get(label, label)
    body = source.removeprefix("import Iceberg\n")
    block = f"namespace {name}\n{body}\nend {name}\n"
    minimum, first, limit = QUERIES[i - 1]
    entry = dict(snapshot=snapshot, query=f"Q{i:02d}", minimum=minimum, fromFile=first, limit=limit,
                 version=VERSIONS[mode], loadedPositions=len(b["loaded"]), accepted=decision["accepted"],
                 sameRows=same, samePage=page, sameAmounts=amounts,
                 referencePage=line(a["page"]).strip(), candidatePage=line(b["page"]).strip(),
                 proof=location(key) + "/Compare.lean", sha256=sha(source.encode()))
    return entry, block


def build(root, work, jobs, live):
    project = next(p for p in read_lock() if p.name == "lean-iceberg")
    folder = root / project.name
    check_revision(folder, project)
    command(folder, "lake", "build")
    with ThreadPoolExecutor(max_workers=jobs) as pool:
        traces = load(folder, work, pool, live)
        checked = list(pool.map(lambda k: check_one(folder, work, traces, k), PAIRS))
    entries = [e for e, _ in checked]
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=list(entries[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(entries)
    matrix = buf.getvalue().encode()
    (work / "matrix.csv").write_bytes(matrix)
    records = "import Iceberg\n" + "".join(block for _, block in checked)
    with TemporaryDirectory(prefix="lf-visibility-") as tmp:
        target = Path(tmp).resolve()
        audit = prove("Visibility", target, [folder], records)
        for name in ("VisibilityRecords.lean", "Visibility.lean", "Audit.lean"):
            (work / name).write_bytes((target / name).read_bytes())
    check_revision(folder, project)
    bad = [e for e in entries if not e["accepted"]]
    report = dict(toolchain=TOOLCHAIN, revision=project.revision, audit=audit,
                  archiveSHA256=sha((ARCHIVE / "records.jsonl").read_bytes()), matrixSHA256=sha(matrix),
                  scans=len(traces), comparisons=len(entries), refuted=len(bad),
                  identicalPage=sum(e["samePage"] for e in bad),
                  identicalAmounts=sum(e["sameAmounts"] for e in bad))
    (work / "report.json").write_bytes(encode(report))
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--root", type=Path, default=HERE.parent)
    parser.add_argument("--jobs", type=int, default=2)
    parser.add_argument("--live", action="store_true", help="use both PyIceberg environments in the child")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--out", type=Path, help="new directory for scans, proofs and audit")
    mode.add_argument("--verify", type=Path, help="compare a full earlier run as data")
    args = parser.parse_args(argv)
    if args.jobs < 1:
        parser.error("use a positive job count")
    if args.out and (args.out.exists() or args.out.is_symlink()):
        parser.error("choose a fresh output directory")
    try:
        with TemporaryDirectory(prefix="lf-iceberg-", dir=args.out.parent if args.out else None) as tmp:
            work = Path(tmp).resolve()
            summary = build(args.root.resolve(), work, args.jobs, args.live)
            for name in ("matrix.csv", "report.json"):
                if (work / name).read_bytes() != (ARCHIVE / name).read_bytes():
                    raise Failure(f"unexpected results in {name}")
            if args.verify:
                compare(work, args.verify)
            else:
                args.out.mkdir(mode=0o700)
                for path in list(work.iterdir()):
                    path.rename(args.out / path.name)
        print(f"Verified {summary['scans']} scans and {summary['comparisons']} comparisons. "
              f"{summary['refuted']} rejections, {summary['identicalPage']} with identical pages.")
        return 0
    except (Failure, OSError, ValueError, KeyError, TypeError, IndexError, subprocess.TimeoutExpired) as exc:
        print(f"Iceberg grid failed: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
