"""Reissue certificates and check a relation between two independent recordings."""
from __future__ import annotations

import argparse
from dataclasses import replace
import json
import os
from pathlib import Path
import re
import sys
from tempfile import TemporaryDirectory

from .certificates import issue, sha
from .industrial import STUDIES
from .pair_cases import PAIRS
from .paired import bound_file, wrap_certificate
from .projects import AUDIT, HERE, TOOLCHAIN, Failure, check_revision, command, read_lock

JOINS = {
    "Rollout": {"Weights": "weight-sync", "Pages": "kv-cache"},
    "Credit": {"Bridge": "cctp", "Merchant": "stablecoin-ledger"},
}


FORWARD = HERE / "examples/forwarding"
PAYMENTS = {"Forward": "good.json", "Reassigned": "bad.json"}
ARCHIVE = (*PAYMENTS.values(), "forward.json", "comparison.json")


def cases(label):
    spec = PAIRS[label]
    yield "Good", spec.case
    yield "Fault", spec.negative
    if label == "kv-cache":
        yield "Stale", replace(spec.negative, files=("examples/stale.json",))
    if label == "stablecoin-ledger":
        # Both local records are valid. The second fails only at the join.
        for suffix, file in PAYMENTS.items():
            yield suffix, replace(spec.case, files=(f"examples/forwarding/records/{file}",))


def assemble(name: str, bodies: dict[str, bytes]) -> str:
    expected = {domain + suffix for domain, label in JOINS[name].items() for suffix, _ in cases(label)}
    if bodies.keys() != expected:
        raise Failure(f"missing or extra inputs to {name}")
    imports, blocks = [], []
    for domain, label in JOINS[name].items():
        header = "import " + STUDIES[PAIRS[label].project].library
        for suffix, _ in cases(label):
            prefix = domain + suffix
            headers, body = wrap_certificate(prefix, bodies[prefix])
            if headers != [header]:
                raise Failure(f"unexpected import in {prefix}")
            blocks.append(body)
        imports.append(header)
    return "\n".join([*imports, *blocks, ""])


def prove(name, work, paths, source):
    """Compile both modules under a private root, audit axioms, replay each olean."""
    records = name + "Records"
    (work / f"{records}.lean").write_text(source)
    main = (HERE / f"examples/{name}.lean").read_bytes()
    (work / f"{name}.lean").write_bytes(main)
    lib_paths = [str(p / ".lake/build/lib/lean") for p in paths]
    if any(os.pathsep in p for p in [str(work), *lib_paths]):
        raise Failure("path contains a Lean search path separator")
    env = ["env", "LEAN_PATH=" + os.pathsep.join([str(work), *lib_paths])]
    lean = env + ["lean", "--trust=0", "-s64000", "-DwarningAsError=true", f"--root={work}"]
    for module in (records, name):
        command(HERE, *lean, "-o", str(work / (module + ".olean")), str(work / (module + ".lean")))
    audit = AUDIT.replace("-- IMPORTS", f"import {name}").replace("-- MODULES", f"`{records}, `{name}")
    (work / "Audit.lean").write_text(audit)
    log = command(HERE, *lean, str(work / "Audit.lean"))
    matches = re.findall(r"^LEANFACTORY_AUDIT 2 (\d+)$", log, re.M)
    if len(matches) != 1 or int(matches[0]) < 8:
        raise Failure("incomplete audit of joint experiment")
    command(HERE, *env, "leanchecker", records, name)
    return dict(proofSHA256=sha(main), recordsSHA256=sha(source.encode()), theorems=int(matches[0]),
                modules=2, leanchecker=True)


def issue_record(folder, case, work, alias):
    relative, = case.files
    raw = bound_file(folder, relative)
    body = issue(folder, case, [folder / relative], work / alias).read_bytes()
    if bound_file(folder, relative) != raw or not body.startswith(f"-- input-sha256 {sha(raw)}\n".encode()):
        raise Failure(f"mismatched input in {alias}")
    return body, dict(project=folder.name, path=relative, inputSHA256=sha(raw),
                      proofSHA256=sha(body), exit=case.emit_status)


def payments(root: Path, work: Path):
    """Derive both SQLite ledgers from the same recorded transfers."""
    fresh = work / "forward"
    command(HERE, sys.executable, "-E", "-B", "-S", str(FORWARD / "forward.py"),
            str(root / "lean-cctp"), str(root / "lean-stablecoin-ledger"), str(fresh),
            "--recorded", str(FORWARD / "records"))
    result = {}
    for name in ARCHIVE:
        path = FORWARD / "records" / name
        data = (fresh / name).read_bytes()
        if path.is_symlink() or path.read_bytes() != data:
            raise Failure(f"merchant replay differs at {name}")
        result[name] = sha(data)
    return dict(files=result, proofs={})


def issue_payment(folder, case, work, alias, file, extra):
    path = work / "forward" / file
    digest = extra["files"][file]
    body = issue(folder, case, [path], work / alias).read_bytes()
    if sha(path.read_bytes()) != digest or not body.startswith(f"-- input-sha256 {digest}\n".encode()):
        raise Failure(f"mismatched merchant input in {alias}")
    extra["proofs"][alias] = body.decode("utf-8")
    return body, dict(project=folder.name, source="LeanFactory", path=case.files[0],
                      inputSHA256=digest, proofSHA256=sha(body), exit=case.emit_status)


def generate(root: Path, name: str, artifacts: Path | None = None):
    projects = {p.name: p for p in read_lock()}
    inputs, bodies, revisions, folders = {}, {}, {}, []
    extra = {}
    with TemporaryDirectory(prefix="lf-join-") as tmp:
        work = Path(tmp).resolve()
        for domain, label in JOINS[name].items():
            spec = PAIRS[label]
            project = projects[spec.project]
            folder = root / project.name
            check_revision(folder, project)
            command(folder, "lake", "build")
            revisions[project.name] = project.revision
            folders.append(folder)
            for suffix, case in cases(label):
                alias = domain + suffix
                if suffix in PAYMENTS:
                    if "forwarding" not in extra:
                        extra["forwarding"] = payments(root, work)
                    pair = issue_payment(folder, case, work, alias, PAYMENTS[suffix], extra["forwarding"])
                else:
                    pair = issue_record(folder, case, work, alias)
                bodies[alias], inputs[alias] = pair
        audit = prove(name, work, folders, assemble(name, bodies))
        for folder in folders:
            check_revision(folder, projects[folder.name])
        if artifacts:
            artifacts.mkdir()
            for filename in (name + "Records.lean", name + ".lean", "Audit.lean"):
                (artifacts / filename).write_bytes((work / filename).read_bytes())
    return dict(toolchain=TOOLCHAIN, revisions=revisions, inputs=inputs, audit=audit, **extra)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("experiment", choices=list(JOINS))
    cli.add_argument("--root", type=Path, default=HERE.parent)
    cli.add_argument("--out", type=Path)
    cli.add_argument("--artifacts", type=Path, help="new directory for both Lean modules and the audit")
    args = cli.parse_args()
    if any(p and (p.exists() or p.is_symlink()) for p in (args.out, args.artifacts)):
        cli.error("select fresh output paths")
    if args.out and args.artifacts and args.out.resolve() == args.artifacts.resolve():
        cli.error("use distinct report and artifact paths")
    try:
        record = generate(args.root.resolve(), args.experiment, args.artifacts)
        data = json.dumps(record, sort_keys=True, indent=2)
        if args.out:
            with args.out.open("x") as out:
                print(data, file=out)
        else:
            print(data)
    except (Failure, OSError, ValueError, KeyError) as exc:
        sys.exit(f"joint proof failed: {exc}")
