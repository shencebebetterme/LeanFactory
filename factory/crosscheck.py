"""Pair every reissued certificate with every input to the same recorded command."""
from dataclasses import replace
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from .certificates import invoke, issue, sha
from .json_forms import compact, encodings
from .pair_cases import PAIRS
from .paired import bound_file, reject_malformed, replay_grid
from .projects import Failure, Project, check_revision, command, equal_json, parse_json
from .related import signed_cases
from .scorecard import additional, reports
from .standalone import audit_one


def escape_key(raw: bytes) -> tuple[bytes, bytes]:
    """An equivalent record and a repeated key with the same well-typed value."""
    obj = parse_json(raw, "recording")
    if not isinstance(obj, dict) or not obj:
        raise Failure("expected a recorded JSON object")
    name = next(iter(obj))
    if not name or not name[0].isascii():
        raise Failure("expected a recording with an ASCII initial")
    key = json.dumps(name)
    changed = '"\\u%04x' % ord(name[0]) + json.dumps(name[1:])[1:]
    text = json.dumps(obj, indent="\t", allow_nan=False).replace(key, changed, 1)
    variant = ((text + "\n").replace("\n", "\r\n")).encode("ascii")
    duplicate = b"{" + changed.encode("ascii") + b":" + compact(obj[name]) + b"," + raw.lstrip()[1:]
    if (raw == variant or not equal_json(parse_json(variant, "escaped"), obj)
            or not equal_json(json.loads(duplicate), obj)):
        raise Failure("invalid escaped key control")
    return variant, duplicate


def check_body(original: bytes, raw: bytes, source: bytes, variant: bytes) -> None:
    """Only the digest of the captured bytes may change in the entire Lean source."""
    old, new = sha(raw).encode(), sha(variant).encode()
    if (old == new or original.count(old) != 1 or source.count(new) != 1
            or original.replace(old, new) != source):
        raise Failure("expected the same proof with only the input digest changed")


def check_distinct_bodies(folder: Path, scratch: Path, originals: dict) -> list[dict]:
    """Check whether a verifier detects a different proof body even with the right digest."""
    sample = scratch / "record.json"
    proof = scratch / "Probe.lean"
    checks = []
    for name, (raw, case, expected) in originals.items():
        for other, (peer, _, body) in originals.items():
            if other == name:
                continue
            probe = body.replace(sha(peer).encode(), sha(raw).encode())
            check_body(body, peer, probe, raw)
            if probe == expected:
                raise Failure(f"{name} and {other} have the same proof body")
            sample.write_bytes(raw)
            proof.write_bytes(probe)
            try:
                invoke(folder, case.argv(case.verify, [sample], proof), case.mismatch, case.reason)
            except Failure as exc:
                raise Failure(f"{name} with body for {other}: {exc}") from exc
            if (sample.is_symlink() or proof.is_symlink() or sample.read_bytes() != raw
                    or proof.read_bytes() != probe):
                raise Failure(f"verifier changed the input or body for {name} and {other}")
            checks.append(dict(input=name, bodyFor=other, probeSHA256=sha(probe), exit=case.mismatch))
    return checks


def recordings(label, spec):
    yield "FactoryReplay", spec.first, spec.case, spec.expect
    yield "Peer", spec.second, spec.second_case, spec.other
    yield "Refused", spec.bad, spec.negative, spec.failure
    for name, path, item, _ in signed_cases(label, spec):
        case = replace(spec.case, files=(path,), emit_status=item.status, verify_status=item.status)
        yield name, path, case, item.fields


def matrix(folder, scratch, label, spec, profile, compared):
    rows, sources, inputs = [], [], []
    duplicate, audits, originals = {}, {}, {}
    pinned = {Path(k).stem: v["sha256"] for k, v in profile["standalone"].items()}
    pinned["FactoryReplay"] = profile["proofSHA256"]

    def emit(name, data, case, fields, derived=False):
        source = scratch / "record.json"
        source.write_bytes(data)
        code = issue(folder, case, [source], scratch / name).read_bytes()
        if source.is_symlink() or source.read_bytes() != data:
            raise Failure(f"input changed while reissuing {name}")
        if not derived and sha(code) != pinned.pop(name):
            raise Failure(f"fresh {name} certificate differs from the recorded proof")
        rows.append((name, data, case, fields))
        sources.append(code)
        inputs.append(dict(name=name, path=case.files[0], inputSHA256=sha(data), proofSHA256=sha(code)))
        return code

    for name, path, case, fields in recordings(label, spec):
        raw = bound_file(folder, path)
        if sha(raw) != compared[path]:
            raise Failure(f"{path} disagrees with the capture manifest")
        original = emit(name, raw, case, fields)
        originals[name] = raw, case, original
        variant, malformed = escape_key(raw)
        tag = name + "Escaped"
        fresh = emit(tag, variant, case, fields, derived=True)
        check_body(original, raw, fresh, variant)
        args = (spec.anchor, profile["dependency"]) if case.verify_status == 0 else ()
        audits[tag] = audit_one(folder, scratch, fresh, "Companion", *args)
        # Some verifiers reject stale digests before parsing. This probe has
        # the right digest and would pass a decoder that silently merged the
        # two identical values. Never compile it as a certificate.
        probe = original.replace(sha(raw).encode(), sha(malformed).encode())
        check_body(original, raw, probe, malformed)
        invalid = reject_malformed(folder, scratch, case, probe, {name: malformed}, signal="duplicate")
        duplicate[name] = dict(invalid[name], probeSHA256=sha(probe), diagnostic="duplicate")

    first = rows[0][1]
    for kind, data in {"Formatted": first + b"\n", **encodings(first)}.items():
        code = emit(kind, data, spec.case, spec.expect)
        check_body(sources[0], first, code, data)
    if pinned:
        raise Failure(f"missing recordings for {sorted(pinned)}")
    # Use the same temporary filenames at every position. The checker must use
    # the contents, including for two different refusals of the same command.
    cells = replay_grid(folder, scratch / "grid", rows, tuple(sources))
    width = len(rows)
    exits = [r["exit"] for r in cells]
    bodies = check_distinct_bodies(folder, scratch, originals)
    return dict(label=label, order=inputs, fresh=audits, duplicateKeys=duplicate, bodyChecks=bodies,
                exitsByInputAndProof=[exits[i:i + width] for i in range(0, len(exits), width)])


class Crosscheck:
    def __init__(self, root: Path):
        self.root = root
        _, self.captures = reports()
        self.profiles = additional(self.captures)

    def run(self, project: Project):
        name = project.name
        folder = self.root / name
        check_revision(folder, project)
        candidates = [(k, p) for k, p in PAIRS.items() if p.project == name]
        if len(candidates) != 1:
            raise Failure(f"expected one comparison command for {name}")
        label, spec = candidates[0]
        command(folder, "lake", "build")
        with TemporaryDirectory(prefix="lf-crosscheck-") as tmp:
            result = matrix(folder, Path(tmp), label, spec, self.profiles[label], self.captures[name]["compared"])
        check_revision(folder, project)
        return dict(name=name, revision=project.revision, **result)
