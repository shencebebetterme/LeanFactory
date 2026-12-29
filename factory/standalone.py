"""Replay a freshly issued certificate in its own Lean module."""
from __future__ import annotations

from dataclasses import asdict
import os
from pathlib import Path
import re
from tempfile import TemporaryDirectory

from .anchors import Anchor
from .certificates import audit_source, dependency_check, derivation, invoke, sha
from .projects import Failure, equal_json, parse_json


MODULES = frozenset({"Peer", "Formatted", "Compact", "Reordered", "Refused", "Rejected", "Companion"})


def _probe(module: str, anchor: Anchor, dependency: dict) -> str:
    if any(dependency.get(key) != name for key, name in asdict(anchor).items()):
        raise Failure(f"{module} names disagree with the primary certificate")
    # Keep all checks on the compiled record, witness and result. Only the
    # expected owning module differs from the primary certificate's probe.
    check = dependency_check(anchor)
    owner = "let here := `FactoryReplay"
    if check.count(owner) != 1:
        raise Failure("missing or ambiguous certificate module in the dependency probe")
    return check.replace(owner, f"let here := `{module}")


def _check_dependency(module: str, log: bytes, dependency: dict) -> None:
    owners = re.findall(rb"^LEANFACTORY_DEPENDENCY ([A-Za-z0-9_.]+)$", log, re.M)
    if len(owners) != 1:
        raise Failure(f"{module} missing or ambiguous library dependency")
    library = owners[0].decode().replace(".", "/") + ".lean"
    if "file" in dependency and dependency["file"] != library:
        raise Failure(f"{module} rule comes from a different library module")
    types = re.findall(rb"^LEANFACTORY_TYPES (.+)$", log, re.M)
    expected = [dependency.get(k) for k in ("witnessType", "resultType", "ruleType")]
    if len(types) != 1 or not equal_json(parse_json(types[0], module), expected):
        raise Failure(f"{module} compiled statements disagree with the primary certificate")


def audit_one(folder: Path, work: Path, source: bytes, module: str,
              anchor: Anchor | None = None, dependency: dict | None = None) -> dict:
    """Compile only trusted bytes just emitted and CLI-verified by the pinned project.

    Never pass a submitted certificate or source text from an evidence report.
    Supply both dependency arguments to check the primary certificate's proof link.
    """
    if type(module) is not str or module not in MODULES:
        raise Failure(f"unsupported standalone certificate module {module!r}")
    if not isinstance(source, bytes) or not source:
        raise Failure(f"{module} needs nonempty certificate bytes")
    if (anchor is None) != (dependency is None):
        raise Failure(f"{module} needs both anchor and dependency or neither")
    check = _probe(module, anchor, dependency) if anchor is not None and dependency is not None else ""

    with TemporaryDirectory(dir=work.resolve(), prefix="lf-standalone-") as tmp:
        if os.pathsep in tmp:
            raise Failure("standalone directory contains a Lean search path separator")
        root = Path(tmp)
        proof = root / f"{module}.lean"
        olean = proof.with_suffix(".olean")
        proof.write_bytes(source)
        # Rebuild the import path from the project. A sibling certificate in
        # work or an inherited LEAN_PATH must never satisfy a missing import.
        paths = invoke(folder, ["env", "-u", "LEAN_PATH", "lake", "env", "printenv", "LEAN_PATH"])
        env = ["lake", "env", "env", "LEAN_PATH=" + tmp + os.pathsep + paths.decode().strip()]
        lean = env + ["lean", "--trust=0", "-s64000", "-DwarningAsError=true", f"--root={root}"]
        invoke(folder, lean + ["-o", str(olean), str(proof)])
        if olean.is_symlink() or not olean.is_file():
            raise Failure(f"{module} missing local compiled certificate")
        audit = root / "Inspect.lean"
        audit.write_text(audit_source(module, check), encoding="utf-8")
        log = invoke(folder, lean + [str(audit)])
        counts = re.findall(rb"^LEANFACTORY_AUDIT 1 ([0-9]+)$", log, re.M)
        if len(counts) != 1 or int(counts[0]) == 0:
            raise Failure(f"{module} incomplete standalone theorem audit: {log[-500:]}")
        if dependency is not None:
            _check_dependency(module, log, dependency)
            derivation(log)
        invoke(folder, env + ["leanchecker", module])
        if proof.is_symlink() or not proof.is_file() or proof.read_bytes() != source:
            raise Failure(f"{module} changed during standalone replay")
    return dict(sha256=sha(source), theorems=int(counts[0]), leanchecker=True,
                dependencyChecked=dependency is not None)
