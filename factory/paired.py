"""Audit a good capture, a different good capture and an actual failure together."""
from __future__ import annotations

from dataclasses import dataclass, replace
from pathlib import Path
import os
import re
import shlex

from .anchors import Anchor
from .certificates import Case, audit_source, clean_terms, file_checks, invoke, issue, kernel_audit, sha
from .controls import Control
from .projects import HERE, Failure, command, equal_json, parse_json


@dataclass(frozen=True)
class Pair:
    """All executable strings live in version control. Run directories only supply data."""
    project: str
    program: str
    first: str
    second: str
    bad: str
    diagnostic: str
    anchor: Anchor
    expect: dict
    other: dict
    failure: dict
    capture: str
    en: str
    zh: str
    edit: Control
    refute: str
    distinct: str = "decide +kernel"
    captures: tuple[str, ...] = ()
    refusal: str = "decide +kernel"
    create_directory: bool = False
    reason: str = "certificate mismatch"
    relative: tuple[str, ...] = ()
    deny: str = "decide +kernel"

    @property
    def files(self):
        return self.first, self.second, self.bad, *self.captures

    @property
    def case(self):
        run = self.program + " {0}"
        return Case((self.first,), run + " --write {proof}", run + " --verify {proof}",
                    run, self.diagnostic, reason=self.reason)

    @property
    def second_case(self):
        return replace(self.case, files=(self.second,))

    @property
    def negative(self):
        return replace(self.case, files=(self.bad,), emit_status=1, verify_status=1)

    @property
    def fault_command(self):
        return shlex.join(self.case.argv(self.case.reject, [Path(self.bad)], Path("unused")))


def bound_file(folder: Path, path: str) -> bytes:
    file = folder / path
    if (file.is_symlink() or not file.is_file() or file.resolve() != folder.resolve() / path
            or Path(path).is_absolute() or ".." in Path(path).parts):
        raise Failure(f"expected a local tracked file at {path}")
    raw = file.read_bytes()
    if invoke(folder, ["git", "show", "HEAD:" + path]) != raw:
        raise Failure(f"{folder.name}/{path} differs from its locked blob")
    return raw


def expect_values(actual, expected):
    if not isinstance(actual, dict) or any(k not in actual or not equal_json(actual[k], v) for k, v in expected.items()):
        raise Failure(f"expected exact fields {expected!r}")


def fault_run(folder, spec, path):
    case = spec.case
    result = invoke(folder, case.argv(case.reject, [path], Path("unused")), 1, spec.diagnostic)
    if spec.failure:
        expect_values(parse_json(result, spec.bad), spec.failure)
    return dict(path=spec.bad, sha256=sha(path.read_bytes()), diagnostic=spec.diagnostic,
                command=spec.fault_command, commands=spec.negative.commands(), observation=spec.failure, exit=1)


def capture_pair(folder, venvs, work, name, spec, match):
    """Reissue from the files produced by a live run, including its second success."""
    out = work / name
    fresh = out / "fresh"
    out.mkdir()
    if spec.create_directory:
        fresh.mkdir()
    paths = [fresh / rel for rel in spec.relative] if spec.relative else [fresh / Path(p).name for p in spec.files]
    if len(set(paths)) != len(spec.files):
        raise Failure(f"ambiguous recapture layout for {name}")
    env = venvs / spec.project / ".venv/bin"
    fields = dict(out=fresh, python=env / "python", bin=env, envs=venvs, work=out)
    for line in spec.capture.splitlines():
        # Only code-owned argv, with optional stdout redirection into the fresh capture directory.
        words = [s.format(**fields) for s in shlex.split(line)]
        if not words:
            continue
        target = None
        if len(words) >= 3 and words[-2] == ">":
            target = Path(words[-1])
            if target not in paths:
                raise Failure(f"unexpected redirection in {name}")
            words = words[:-2]
        result = invoke(folder, words, timeout=900)
        if target:
            target.parent.mkdir(parents=True, exist_ok=True)
            with target.open("xb") as f:
                f.write(result)
    for path, rel in zip(paths, spec.files, strict=True):
        if path.is_symlink() or not path.is_file() or path.resolve() != path:
            raise Failure(f"missing fresh file {rel}")
        match(rel, path.read_bytes())
    proves = []
    for i, (case, expected) in enumerate(((spec.case, spec.expect), (spec.second_case, spec.other))):
        proof = issue(folder, case, [paths[i]], out / f"issued{i}")
        # Check the freshly generated proof on the tracked copy too.
        reply = invoke(folder, case.argv(case.verify, [folder / case.files[0]], proof))
        expect_values(parse_json(reply, case.files[0]), expected)
        proves.append(sha(proof.read_bytes()))
    if proves[0] == proves[1]:
        raise Failure(f"identical sources for distinct recordings of {name}")
    fault = fault_run(folder, spec, paths[2])
    if spec.refusal:
        refused = issue(folder, spec.negative, [paths[2]], out / "refusal")
        fault["proofSHA256"] = sha(refused.read_bytes())
    return dict(first=proves[0], second=proves[1], fault=fault)


def wrap_certificate(namespace: str, raw: bytes) -> tuple[list[str], str]:
    """Only use freshly regenerated and verified Lean sources. Preserve module imports."""
    imports, lines = [], []
    for line in raw.decode().splitlines():
        if line.startswith("import "):
            imports.append(line)
        else:
            lines.append(line)
    return imports, "\n".join([f"namespace {namespace}", *lines, f"end {namespace}"])


def contrast_source(spec: Pair, second: bytes, formatted: bytes, fault: bytes | None = None) -> str:
    imports = ["import Lean", "import FactoryReplay"]
    scopes = []
    participants = [("FactorySecond", second), ("FactoryFormat", formatted)]
    refusal = ""
    if bool(spec.refusal) != bool(fault):
        raise Failure("refusal proof disagrees with registry")
    if fault:
        participants.append(("FactoryFault", fault))
        refusal = (HERE / "factory/refusal.lean.in").read_text().replace(
            "WITNESS_NAME", spec.anchor.witness).replace(
            "RESULT_NAME", spec.anchor.result).replace(
            "REFUSAL_TACTIC", spec.refusal).replace("DENY_TACTIC", spec.deny)
    for ns, content in participants:
        modules, block = wrap_certificate(ns, content)
        imports.extend(modules)
        scopes.append(block)
    names = "\n".join(dict.fromkeys(imports))
    record = spec.anchor.record
    declarations = "\n\n".join(scopes)
    return f"""{names}

{declarations}

namespace FactoryContrast
set_option maxRecDepth 64000
set_option maxHeartbeats 16000000

theorem distinct : {record} ≠ FactorySecond.{record} := by
  {spec.distinct}

theorem sameValue : {record} = FactoryFormat.{record} := by
  rfl

{refusal}end FactoryContrast
"""


def contrast_audit(spec: Pair) -> str:
    anchor = spec.anchor
    refusal = (HERE / "factory/refusal_check.lean.in").read_text() if spec.refusal else ""
    checks = (HERE / "factory/contrast.lean.in").read_text().replace("  -- CHECK_REFUSAL", refusal)
    for field in ("record", "witness", "result", "rule"):
        checks = checks.replace(field.upper() + "_NAME", getattr(anchor, field))
    return audit_source("FactoryContrast", clean_terms() + checks)


def verify_contrast(folder, scratch, spec, other: bytes, formatted: bytes, fault: bytes | None):
    source = contrast_source(spec, other, formatted, fault)
    probe = scratch / "FactoryContrast.lean"
    probe.write_text(source)
    paths = command(folder, "lake", "env", "printenv", "LEAN_PATH").strip()
    env = ["lake", "env", "env", "LEAN_PATH=" + str(scratch) + os.pathsep + paths]
    invoke(folder, env + ["lean", "--trust=0", "-s64000", "-DwarningAsError=true", f"--root={scratch}",
                          "-o", str(probe.with_suffix(".olean")), str(probe)])
    audit = scratch / "ContrastAudit.lean"
    audit.write_text(contrast_audit(spec))
    log = invoke(folder, env + ["lean", "-DwarningAsError=true", str(audit)])
    matches = re.findall(rb"^LEANFACTORY_AUDIT 1 ([0-9]+)$", log, re.M)
    if (len(matches) != 1 or int(matches[0]) < 6 or log.splitlines().count(b"LEANFACTORY_CONTRAST 2") != 1 or
            log.splitlines().count(b"LEANFACTORY_REFUSAL 2") != int(bool(spec.refusal))):
        raise Failure(f"{folder.name} incomplete contrast: {log[-500:]}")
    invoke(folder, env + ["leanchecker", "FactoryContrast"])
    return dict(sha256=sha(source.encode()), theorems=int(matches[0]), leanchecker=True,
                record=spec.anchor.record, distinct=True, sameValue=True, rejection=bool(spec.refusal),
                resultRefuted=bool(spec.refusal))


def replay_grid(folder: Path, spec: Pair, work: Path, proofs: tuple[bytes, bytes, bytes]) -> list[dict]:
    """All nine combinations use identical paths, including the three valid pairings."""
    work.mkdir()
    sample, certificate = work / "record.json", work / "Proof.lean"
    cases = (spec.case, spec.second_case, spec.negative)
    entries = []
    for i, (case, expected) in enumerate(zip(cases, (spec.expect, spec.other, spec.failure), strict=True)):
        src = case.files[0]
        raw = bound_file(folder, src)
        for j, code in enumerate(proofs):
            sample.write_bytes(raw)
            certificate.write_bytes(code)
            status = case.verify_status if i == j else case.mismatch
            signal = "" if i == j else case.reason
            output = invoke(folder, case.argv(case.verify, [sample], certificate), status, signal)
            if (sample.is_symlink() or certificate.is_symlink() or
                    sample.read_bytes() != raw or certificate.read_bytes() != code):
                raise Failure(f"{folder.name} verification changed its inputs")
            if i == j:
                expect_values(parse_json(output, src), expected)
            entries.append(dict(input=src, proofFor=cases[j].files[0], exit=status,
                                inputSHA256=sha(raw), proofSHA256=sha(code)))
    return entries


def check_pair(folder: Path, spec: Pair, scratch: Path, original: Path, primary: list[dict]):
    """Challenge a proof with another success, retaining both corresponding typed values."""
    case = spec.second_case
    path = folder / spec.second
    other = bound_file(folder, spec.second)
    if sha(other) == primary[0]["sha256"]:
        raise Failure(f"duplicate traces for {folder.name}")
    area = scratch / "peer"
    area.mkdir()
    proof = issue(folder, case, [path], area / "issued")
    pairs, checked = file_checks(folder, case, [path], [other], area, proof)
    expect_values(parse_json(checked, spec.second), spec.other)
    second = proof.read_bytes()
    count, dep = kernel_audit(folder, area, second, spec.anchor)
    fault_bytes = bound_file(folder, spec.bad)
    fault = fault_run(folder, spec, folder / spec.bad)
    if fault["sha256"] != sha(fault_bytes):
        raise Failure(f"changed negative recording {spec.bad}")
    formatted = spec.case.proof_path(scratch / "alternate0").read_bytes()
    if sha(formatted) != primary[0]["alternateProofSHA256"]:
        raise Failure("alternate proof changed")
    if not spec.refusal or not spec.deny:
        raise Failure(f"missing refusal proofs for {spec.project}")
    failed = [folder / spec.bad]
    root = scratch / "negative"
    root.mkdir()
    refused = issue(folder, spec.negative, failed, root / "issued")
    mutations, note = file_checks(folder, spec.negative, failed, [fault_bytes], root, refused)
    expect_values(parse_json(note, spec.bad), spec.failure)
    failure_source = refused.read_bytes()
    (scratch / "Refused.lean").write_bytes(failure_source)
    grid = replay_grid(folder, spec, scratch / "grid", (original.read_bytes(), second, failure_source))
    fault.update(proofSHA256=sha(failure_source), inputs=mutations, verified=1, issued=1,
                 wrongOnGood=case.mismatch, goodOnFault=case.mismatch, appendedSource=case.mismatch,
                 truncated=case.mismatch)
    audit = verify_contrast(folder, scratch, spec, second, formatted, failure_source)
    (scratch / "Peer.lean").write_bytes(second)
    (scratch / "Formatted.lean").write_bytes(formatted)
    return dict(inputs=pairs, proofSHA256=sha(second), verified=0, issued=0, observation=spec.other,
                commands=case.commands(), theorems=count, dependency=dep, leanchecker=True,
                originalOnPeer=case.mismatch, peerOnOriginal=case.mismatch, truncated=case.mismatch,
                appendedSource=case.mismatch, fault=fault, contrast=audit, replays=grid)
