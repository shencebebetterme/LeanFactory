"""Rebuild and verify controlled changes from pinned, recaptured sources."""

from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from ..certificates import issue, kernel_audit, sha
from ..crosscheck import check_distinct_bodies
from ..paired import replay_grid
from ..projects import Failure, check_revision, command, equal_json, read_lock
from ..scorecard import additional, reports
from ..standalone import audit_one
from . import GENERATORS, PAIRS, generate
from .proof import outcome, prove


def emit(folder, scratch, spec, raw, name, status):
    file = scratch / "record.json"
    file.write_bytes(raw)
    case = replace(spec.case, emit_status=status, verify_status=status)
    path = issue(folder, case, [file], scratch / name)
    source = path.read_bytes()
    if file.is_symlink() or file.read_bytes() != raw or source.count(sha(raw).encode()) != 1:
        raise Failure(f"{name} does not identify its own input")
    return raw, case, source


def one(label, root, out, project, compared, profile):
    spec = PAIRS[label]
    folder = root / project.name
    check_revision(folder, project)
    command(folder, "lake", "build")
    with TemporaryDirectory(prefix="lf-variants-") as tmp:
        work = Path(tmp).resolve()
        sources, changes = generate(folder, label, compared, work / "inputs")
        first = emit(folder, work, spec, sources[spec.first], "baseline", 0)
        if sha(first[2]) != profile["proofSHA256"]:
            raise Failure(f"{label} baseline differs from the signed recording")
        _, dependency = kernel_audit(folder, work, first[2], spec.anchor)
        if not equal_json(dependency, profile["dependency"]):
            raise Failure(f"{label} baseline has changed the statements")
        records, details = {"baseline": first}, []
        for row in changes:
            raw, case, proof = emit(folder, work, spec, row.raw, row.tag, row.status)
            records[row.tag] = raw, case, proof
            args = (spec.anchor, dependency) if row.status == 0 else ()
            audit = audit_one(folder, work, proof, "Companion", *args)
            witness, result, _ = outcome(label, spec, row)
            details.append(dict(tag=row.tag, reason=row.reason, exit=row.status,
                                inputSHA256=sha(raw), certificate=audit,
                                witnessHolds=witness, resultHolds=result))
        proofs = tuple(data[2] for data in records.values())
        joint = prove(folder, work, label, spec, changes, proofs[1:])
        entries = [(name, raw, case, {}) for name, (raw, case, _) in records.items()]
        pairs = replay_grid(folder, work / "pairs", entries, proofs)
        # Replacing only the digest in a different proof must still fail.
        # These substitutions go to the CLI only, never to Lean.
        swaps = check_distinct_bodies(folder, work, records)
        check_revision(folder, project)
        dest = out / label
        dest.mkdir()
        for name, (raw, _, proof) in records.items():
            stem = "FactoryReplay" if name == "baseline" else name
            (dest / (stem + ".json")).write_bytes(raw)
            (dest / (stem + ".lean")).write_bytes(proof)
        for name in ("Audit", "FactoryChanges", "Inspect"):
            file = name + ".lean"
            (dest / file).write_bytes((work / file).read_bytes())
    return dict(project=project.name, revision=project.revision, sources={k: sha(v) for k, v in sources.items()},
                baselineSHA256=sha(first[2]), witness=spec.anchor.witness, result=spec.anchor.result,
                variants=details, joint=joint, pairings=len(pairs), wrongProofs=sum(c["exit"] == 2 for c in pairs),
                wrongBodies=len(swaps))


def run(root: Path, out: Path, labels, jobs: int, expected=None):
    labels = tuple(labels)
    if not labels or len(set(labels)) != len(labels) or not set(labels).issubset(GENERATORS) or jobs < 1:
        raise Failure("select distinct available comparisons and at least one worker")
    pins = {p.name: p for p in read_lock()}
    _, live = reports()
    profiles = additional(live)
    out.mkdir()

    def verify(label):
        name = PAIRS[label].project
        record = one(label, root, out, pins[name], live[name]["compared"], profiles[label])
        if expected is not None and not equal_json(record, expected.get(label)):
            raise Failure(f"fresh evidence differs for {label}")
        return record

    with ThreadPoolExecutor(max_workers=jobs) as pool:
        data = dict(zip(labels, pool.map(verify, labels), strict=True))
    with (out / "report.json").open("x", encoding="utf-8") as file:
        json.dump(data, file, indent=2, sort_keys=True)
        file.write("\n")
    return data

def compare(fresh: Path, candidate: Path):
    """Compare data only. Never import, parse or compile files from the supplied tree."""
    if candidate.is_symlink() or not candidate.is_dir():
        raise Failure(f"expected an ordinary directory at {candidate}")
    expected = {p.name: p for p in fresh.iterdir()}
    for path in candidate.iterdir():
        good = expected.pop(path.name, None)
        if good is None or path.is_symlink():
            raise Failure(f"unexpected entry at {path}")
        if good.is_dir():
            compare(good, path)
        else:
            if not path.is_file() or path.stat().st_size != good.stat().st_size:
                raise Failure(f"different file type or size at {path}")
            data = good.read_bytes()
            with path.open("rb") as stream:
                if stream.read(len(data) + 1) != data:
                    raise Failure(f"different file contents at {path}")
    if expected:
        raise Failure(f"missing entry at {candidate / min(expected)}")
