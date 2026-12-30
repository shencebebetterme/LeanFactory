"""Check a portable Iceberg upgrade batch with Lean, without loading any reader."""

import argparse
from collections import Counter, defaultdict
from dataclasses import dataclass
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

from factory.acceptance.trees import inventory
from factory.projects import Failure

from . import approval
from .formats import (MAX_BATCH_BYTES, canonical, check_batch, check_result,
                      check_snapshot, decode, digest, identical, label, new_directory, read, require,
                      rows_digest, write)

EXIT = {"accepted": 0, "refuted": 1, "pending": 3}


@dataclass(frozen=True)
class Check:
    name: str
    base: Path
    snapshot: dict
    baseline: dict
    candidate: dict | None
    expected: dict
    missing: str | None


def freeze(source, work):
    """Copy through the hub's no-follow file descriptors before interpreting any data."""
    tree = inventory(source, work)
    require(sum(x.get("bytes", 0) for x in tree.values()) <= MAX_BATCH_BYTES, "batch too large")
    entries = {p.name for p in work.iterdir()}
    require("batch.json" in entries, "missing batch.json")
    cases = check_batch(decode(read(work / "batch.json")))
    require(entries == {"batch.json", *(c["id"] for c in cases)}, "unexpected or missing batch entries")
    items = []
    for item in cases:
        try:
            items.append(load_case(item, work))
        except (OSError, ValueError, KeyError, TypeError) as exc:
            raise ValueError(f"check {item['id']} failed validation. {exc}") from exc
    return items, tree


def load_case(item, work):
    name = item["id"]
    folder = work / name
    files = {p.name for p in folder.iterdir()}
    allowed = {"baseline.json", "snapshot.json"}
    require(files in (allowed, allowed | {"candidate.json"}, allowed | {"pending.json"}),
            f"{name} requires snapshot and baseline, with at most one candidate or pending notice")
    frozen = check_snapshot(decode(read(folder / "snapshot.json")))
    require(identical(item["binding"], frozen["binding"]), f"{name} snapshot differs from manifest")
    baseline = check_result(decode(read(folder / "baseline.json")), frozen)
    require(label(baseline) == item["baseline"], f"{name} baseline reader mismatch")
    candidate, reason = None, "not-exported"
    if "candidate.json" in files:
        candidate = check_result(decode(read(folder / "candidate.json")), frozen)
        require(label(candidate) == item["candidate"], f"{name} candidate reader mismatch")
        reason = None
    if "pending.json" in files:
        notice = check_result(decode(read(folder / "pending.json")), frozen, pending=True)
        require(label(notice) == item["candidate"], f"{name} waiting on a different reader")
        reason = notice["reason"]
    return Check(name, folder, frozen, baseline, candidate, item["candidate"], reason)


def command(repository, argv, allowed=(0,)):
    env = {key: val for key, val in os.environ.items() if key not in {"PYTHONPATH", "LEAN_PATH", "LEAN_SRC_PATH"}}
    env.update(LEAN_NUM_THREADS="4", OMP_NUM_THREADS="1")
    run = subprocess.run(argv, cwd=repository, capture_output=True, env=env, timeout=930)
    if run.returncode not in allowed:
        error = (run.stdout + run.stderr).decode("utf-8", "replace")[-1500:].strip()
        raise ValueError(f"verification failed ({run.returncode}) {error}")
    return run


def verified(check, repository, proof):
    observations = [check.baseline]
    files = ["snapshot.json", "baseline.json"]
    if check.candidate is not None:
        observations.append(check.candidate)
        files.append("candidate.json")
    proc = command(repository, [sys.executable, "-EBS", "scripts/accept.py",
                               *(str(check.base / f) for f in files), "--write", str(proof)], (0, 1))
    verdict = decode(proc.stdout)
    require(verdict.get("verified") is True and verdict.get("accepted") is (proc.returncode == 0),
            "verifier did not confirm its verdict")
    require(identical(verdict["binding"], check.snapshot["binding"]), "wrong proof binding")
    require(proof.is_file() and not proof.is_symlink() and proof.stat().st_size > 0, "proof missing")
    header = proof.read_bytes().splitlines()[:1 + len(files)]
    for i, name in enumerate(files):
        bound = digest(read(check.base / name))
        require(f"-- input-{i}-sha256 {bound}".encode("ascii") in header, "proof binds a different input")
    expected = verdict["expectedRows"]
    reports = verdict["engines"]
    require(type(expected) is int and expected >= 0 and type(reports) is list
            and len(reports) == len(observations), "incomplete reader verification")
    readers = []
    for data, report in zip(observations, reports, strict=True):
        rows = data["rows"]
        require(label(report) == label(data) and identical(report["observedRows"], len(rows))
                and type(report["accepted"]) is bool, "unexpected reader or count")
        witness = report["witness"]
        if report["accepted"]:
            require(witness is None and expected == len(rows), "inconsistent acceptance")
        else:
            require(type(witness) is dict and type(witness.get("row")) is list, "missing discrepancy")
            count = sum(identical(witness["row"], row) for row in rows)
            require(identical(count, witness["observed"]) and type(witness["expected"]) is int
                    and 0 <= witness["expected"] <= expected and count != witness["expected"],
                    "inconsistent counterexample")
            files_by_index = check.snapshot["inventory"]["files"]
            for key, target in (("suppressedPositions", "maskedLocations"),
                                ("survivingPositions", "survivingLocations")):
                if key not in witness:
                    continue
                locations = []
                for i, pos in witness[key]:
                    require(type(i) is int and 0 <= i < len(files_by_index) and type(pos) is int
                            and 0 <= pos < len(files_by_index[i]["rows"]), "invalid proof position")
                    locations.append(dict(path=files_by_index[i]["path"], position=pos))
                witness[target] = locations
        readers.append(dict(**label(data), accepted=report["accepted"], witness=witness,
                            observedRows=len(rows), rowsSHA256=rows_digest(rows)))
    require(verdict["accepted"] is all(reader["accepted"] for reader in readers), "inconsistent proof result")
    return expected, readers


def difference(before, after):
    """Diff bags of projected rows. Keep the original multiplicities on both sides."""
    left = Counter(map(canonical, before))
    right = Counter(map(canonical, after))
    return [dict(row=json.loads(row), baseline=left[row], candidate=right[row])
            for row in sorted(left.keys() | right.keys()) if left[row] != right[row]]


def evaluate(check, repository, stage):
    relative = f"proofs/{check.name}.lean"
    proof = stage / relative
    expected_rows, readers = verified(check, repository, proof)
    baseline = readers[0]
    columns = check.snapshot["query"]["columns"]
    changes = None
    if check.candidate is None:
        candidate = dict(**check.expected, accepted=None, reason=check.missing)
        status, decision = ("pending", "await-candidate") if baseline["accepted"] else ("refuted", "baseline-failed")
    else:
        candidate = readers[1]
        delta = difference(check.baseline["rows"], check.candidate["rows"])
        detail = f"diffs/{check.name}.json"
        write(stage / detail, dict(columns=columns, changes=delta))
        changes = dict(file=detail, distinctRows=len(delta), first=delta[0] if delta else None,
                       removed=sum(max(0, d["baseline"] - d["candidate"]) for d in delta),
                       added=sum(max(0, d["candidate"] - d["baseline"]) for d in delta))
        before, after = baseline["accepted"], candidate["accepted"]
        require(delta or before == after, "identical row bags have conflicting verdicts")
        if before and after:
            require(not delta, "two accepted readers disagree on a frozen query")
            status, decision = "accepted", "ready"
        elif before:
            status, decision = "refuted", "regression"
        elif after:
            status, decision = "refuted", "baseline-failed"
        else:
            status, decision = "refuted", "both-failed" if delta else "shared-failure"

    return dict(id=check.name, binding=check.snapshot["binding"], status=status, decision=decision,
                columns=columns, expectedRows=expected_rows, baseline=baseline, candidate=candidate,
                changes=changes, proof=relative, proofSHA256=digest(proof.read_bytes()))


def rollup(checks):
    observed = {case["status"] for case in checks}
    return next(s for s in ("refuted", "pending", "accepted") if s in observed)


def result(checks, input_hash):
    grouped = defaultdict(list)
    snapshots = {}
    for item in checks:
        binding = item["binding"]
        table = binding["tableUuid"]
        grouped[table].append(item)
        key = table, binding["snapshotId"], binding["querySha256"]
        for role in ("baseline", "candidate"):
            if item[role]["accepted"]:
                value = item[role]["rowsSHA256"]
                require(snapshots.setdefault(key, value) == value,
                        "contradictory verified references for one table, snapshot and query")
    status = rollup(checks)
    totals = Counter(item["status"] for item in checks)
    n = len(grouped)
    summary = (f"Across {n} table{'s' if n != 1 else ''}, {totals['accepted']} accepted, "
               f"{totals['refuted']} refuted, {totals['pending']} pending.")
    tables = [dict(table=key, status=rollup(cases), checks=[case["id"] for case in cases])
              for key, cases in sorted(grouped.items())]
    report = dict(schema=1, direction="iceberg", status=status, summary=summary,
                  proofs=[case["proof"] for case in checks],
                  details=dict(manifestSHA256=input_hash, tables=tables, checks=checks))
    if status == "accepted":
        report["snapshots"] = [dict(table=table, snapshot=sid, querySHA256=query, rowsSHA256=value)
                               for (table, sid, query), value in sorted(snapshots.items())]
    return report


def process(source, out, root):
    repository = root.resolve(strict=True) / "lean-iceberg"
    require((repository / "scripts/accept.py").is_file(), "supply a workspace with the lean-iceberg upgrade verifier")
    with new_directory(out, source) as stage, TemporaryDirectory() as tmp:
        work = Path(tmp).resolve() / "inputs"
        checks, tree = freeze(source, work)
        command(repository, ["lake", "--wfail", "build"])
        (stage / "proofs").mkdir()
        (stage / "diffs").mkdir()
        findings = [evaluate(check, repository, stage) for check in checks]
        manifest = read(work / "batch.json")
        report = result(findings, digest(manifest))
        audit = approval.verify(repository, stage, manifest, checks, report)
        combined = "proofs/batch/Decision.lean"
        report["proofs"].append(combined)
        report["details"].update(batchProof=combined, batchAudit=audit, readerStatus=report["status"])
        require(inventory(source) == tree, "input tree changed during verification")
        write(stage / "result.json", report, limit=16 << 20)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    for key in ("input", "out", "root"):
        parser.add_argument("--" + key, required=True, type=Path)
    args = parser.parse_args()
    try:
        report = process(args.input, args.out, args.root)
    except (Failure, OSError, ValueError, TypeError, KeyError, IndexError, RecursionError,
            subprocess.SubprocessError) as exc:
        parser.error(str(exc))
    print(report["summary"])
    return EXIT[report["status"]]


if __name__ == "__main__":
    raise SystemExit(main())
