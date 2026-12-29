"""Reissue the pinned certificates whose compiled results have a registered proof rule."""

from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

from ..anchors import ANCHORS, Anchor
from ..certificates import CASES, issue, sha
from ..paired import bound_file
from ..profiles import PROFILES
from ..projects import HERE, Failure, read_json
from ..readback import MODELS
from ..readback.runner import source_cases
from ..recompute.sources import evidence, records
from ..scorecard import additional, reports, status
from ..variants import GENERATORS, PAIRS
from ..variants.runner import emit


@dataclass(frozen=True)
class Issued:
    key: str
    anchor: Anchor
    source: bytes
    issued: int
    verified: int
    inputs: dict[str, str]


@dataclass(frozen=True)
class Catalog:
    primary: dict
    profiles: dict
    captures: dict
    readback: dict
    variants: dict


def bindings() -> Catalog:
    """Validate the shared reports once, before starting project workers."""
    primary, captures = reports()
    profiles = additional(captures)
    try:
        readback = evidence()
        variants = read_json(HERE / "evidence/variants.json")
        if set(variants) != set(GENERATORS):
            raise Failure("incomplete variant references")
        for label, spec in PAIRS.items():
            anchor = spec.anchor
            extras = list(getattr(MODELS[label], "EXTRAS", ()))
            if not status(readback[label], record=anchor.record, context=extras):
                raise Failure(f"different readback record for {label}")
            if label in variants:
                row = variants[label]
                if not status(row, project=spec.project, revision=primary[spec.project]["revision"],
                              witness=anchor.witness, result=anchor.result):
                    raise Failure(f"different variant binding for {label}")
                for item in row["variants"]:
                    if item["exit"] != 0:
                        continue
                    if not (status(item, witnessHolds=True, resultHolds=True) and
                            status(item["certificate"], dependencyChecked=True, leanchecker=True)):
                        raise Failure(f"unlinked variant for {label}")
    except (KeyError, TypeError, AttributeError, ValueError) as exc:
        raise Failure(f"malformed derivation evidence: {exc}") from exc
    return Catalog(primary, profiles, captures, readback, variants)


def _direct(folder, work, key, case, anchor, report) -> Issued:
    paths = [folder / name for name in case.files]
    files = {name: sha(bound_file(folder, name)) for name in case.files}
    if list(files.items()) != [(row["path"], row["sha256"]) for row in report["inputs"]]:
        raise Failure(f"different input files or order for {key}")
    # issue checks the issuer and verifier separately. A blocked viem run issues
    # with policy exit 1 and verifies the statement about that rejection with 0.
    source = issue(folder, case, paths, work / key).read_bytes()
    if key in CASES:
        matches = status(report["proof"], sha256=sha(source), bytes=len(source))
    else:
        matches = status(report, proofSHA256=sha(source))
    if not matches:
        raise Failure(f"different certificate for {key}")
    for name, path in zip(case.files, paths, strict=True):
        if path.is_symlink() or not path.is_file() or sha(path.read_bytes()) != files[name]:
            raise Failure(f"changed input during verification for {key}/{name}")
    return Issued(key, anchor, source, case.emit_status, case.verify_status, files)


def _paired(folder, work, label, catalog):
    spec = PAIRS[label]
    reference = catalog.readback[label]
    work.mkdir()
    try:
        cases = list(source_cases(folder, label, work, catalog.captures[folder.name]["compared"],
                                  catalog.profiles[label], catalog.variants.get(label)))
        # Include refusals in the alignment so filtering cannot renumber a later success.
        for i, (item, case) in enumerate(zip(reference["inputs"], cases, strict=True), 1):
            tag, _, code, digest, path = case
            if not status(item, tag=tag, exit=code, proofSHA256=digest, path=path, theorem=f"aligned{i}"):
                raise Failure(f"different published case at {label}/R{i}")
        records(label, reference, [row[1] for row in cases])
    except (KeyError, TypeError, AttributeError, ValueError) as exc:
        raise Failure(f"invalid input binding for {label}: {exc}") from exc

    for i, (tag, raw, code, digest, path) in enumerate(cases, 1):
        if code != 0:
            continue
        key = f"{label}/R{i}"
        _, case, source = emit(folder, work, spec, raw, f"issue{i}", code)
        if sha(source) != digest:
            raise Failure(f"different certificate for {key}")
        yield Issued(key, spec.anchor, source, case.emit_status, case.verify_status, {path or tag: sha(raw)})


def issue_all(folder: Path, work: Path, catalog: Catalog) -> Iterator[Issued]:
    """Use only commands from the code registry and only bytes from a fresh CLI verification."""
    folder, work = folder.resolve(), work.resolve() / "issuance"
    work.mkdir()
    name = folder.name
    yield _direct(folder, work, name, CASES[name], ANCHORS[name], catalog.primary[name])
    for label, profile in PROFILES.items():
        if profile.project != name:
            continue
        if label in PAIRS:
            yield from _paired(folder, work / label, label, catalog)
        else:
            yield _direct(folder, work, label, profile.case, profile.anchor, catalog.profiles[label])
