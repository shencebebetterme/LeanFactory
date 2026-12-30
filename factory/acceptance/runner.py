"""Coordinate fresh child checkers and bind the observed results into a joint Lean proof."""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
import os
from pathlib import Path
import signal
import subprocess
import sys
import tempfile

from ..projects import HERE, TOOLCHAIN, Failure, check_revision, checkout, command, read_lock
from . import BASE, CODES, FIELDS, INTEGRATIONS, PROJECTS
from .plan import Bundle, canonical, intent, snapshot
from .proof import prove, source
from .protocol import digest, encoded, evaluate, observe, require, sha
from .report import issue_counts, render
from .trees import inventory, publication, read_document


def projects(families):
    names = {name for kind in families for name in PROJECTS[kind]}
    selected = [p for p in read_lock() if p.name in names]
    require(selected and {p.name for p in selected} == names, "incomplete project lock")
    return selected


def prepare(root, selected, jobs, *, clone=False):
    def build(p):
        if clone:
            checkout(root, p, https=True)
        folder = root / p.name
        require(not folder.is_symlink(), f"expected a real checkout of {p.name}")
        check_revision(folder, p)
        command(folder, "lake", "build")
        check_revision(folder, p)
        return p.name, p.revision

    with ThreadPoolExecutor(max_workers=jobs) as workers:
        return dict(workers.map(build, selected))


def module_for(req, folder):
    if req.family == "iceberg" and (folder / "evolution.json").is_file():
        return "integrations.iceberg.columns"
    if req.family == "credit" and (folder / "nodes.json").is_file():
        return "integrations.corroborate.run"
    if req.family == "rollout":
        if (folder / "replicas.json").is_file():
            return "integrations.replicas.run"
        if (folder / "scheduler/vllm.json").is_file():
            return "integrations.engine.run"
        if (folder / "fleet.json").is_file():
            if (folder / "vllm.json").is_file():
                return "integrations.serving.run"
            return "integrations.fleet.run"
        if (folder / "vllm.json").is_file():
            return "integrations.vllm.run"
    return f"integrations.{req.family}.run"


# Optional live collectors and demo builders are outside the offline decision.
OFFLINE = {
    "rollout": ("policy.py", "Handoff.lean"),
    "fleet": ("check.py", "policy.py", "Fleet.lean"),
    "vllm": ("check.py", "policy.py", "Prefix.lean"),
    "serving": ("check.py", "Serving.lean"),
    "engine": ("check.py", "policy.py", "Engine.lean"),
    "replicas": ("policy.py", "proof.py", "Replicas.lean"),
    "corroborate": ("proof.py", "Agreement.lean"),
    "iceberg": ("formats.py", "approval.py", "Batch.lean"),
    "credit": ("runtime.py", "proof.py", "report.py", "receipts.py", "Binding.lean", "Contract.lean",
               "Projection.lean", "Receipts.lean", "Iris.lean"),
}


def implementation(modules):
    modules = set(modules)
    sources = [HERE / "lean-toolchain", HERE / "factory/projects.py", HERE / "factory/audit.lean.in"]
    sources.extend(BASE / part for part in ("__init__.py", "__main__.py", "protocol.py", "runner.py",
                                           "proof.py", "plan.py", "report.py", "trees.py", "report.css", "Gate.lean"))
    folders = {m.split(".")[1] for m in modules}
    if "replicas" in folders:
        folders.update({"serving", "engine"})
    if "serving" in folders:
        folders.update({"fleet", "vllm"})
    if "engine" in folders:
        folders.add("vllm")
    if "integrations.iceberg.columns" in modules:
        base = INTEGRATIONS / "iceberg"
        sources.extend(base / part for part in ("columns.py", "pack.py"))
        sources.extend(base / "evolution" / part for part in
                       ("__init__.py", "archive.py", "layout.py", "proof.py", "Mapping.lean", "run.py"))
    if "corroborate" in folders:
        folders.add("credit")
    for folder in sorted(folders):
        for name in ("__init__.py", "run.py", *OFFLINE[folder]):
            sources.append(INTEGRATIONS / folder / name)
    return {p.relative_to(HERE).as_posix(): sha(p.read_bytes()) for p in sources}


def invoke(module, root, folder, output):
    env = {k: v for k, v in os.environ.items() if not k.startswith(("PYTHON", "LEAN_PATH", "LEAN_SRC_PATH"))}
    env.update(PYTHONOPTIMIZE="0", PYTHONDONTWRITEBYTECODE="1")
    args = [sys.executable, "-EBS", "-m", module, "--input", str(folder),
            "--root", str(root), "--out", str(output)]
    with tempfile.TemporaryFile() as log:
        with subprocess.Popen(args, cwd=HERE, env=env, stdin=subprocess.DEVNULL,
                              stdout=log, stderr=log, start_new_session=True) as child:
            try:
                code = child.wait(timeout=1800)
            except (subprocess.TimeoutExpired, KeyboardInterrupt):
                try:
                    os.killpg(child.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                raise
        if code not in CODES.values():
            log.seek(max(0, log.tell() - 1600))
            note = log.read().decode("utf-8", "replace")
            raise Failure(f"{module} returned {code}: {note!r}")
    return code


def measure(item, root, data, cases, modules, budget):
    req, inputs = item
    folder, output = data / req.name, cases / req.name
    try:
        code = invoke(modules[req.name], root, folder, output)
        require(inventory(folder, limit=budget) == inputs, "checker modified the input snapshot")
        files = inventory(output)
        result = read_document(output / "result.json")
        record = observe(req, result, code, files)
        summary = {**req.export(), "status": record.status, "summary": result["summary"],
                   "proofs": result["proofs"], "inputs": inputs, "artifacts": files,
                   "facts": len(record.facts), "evidenceSHA256": record.digest,
                   "identities": result[FIELDS[req.family]] if record.facts else []}
        return record, summary
    except (Failure, OSError, TypeError, ValueError, subprocess.TimeoutExpired) as exc:
        raise Failure(f"{req.name} ({req.family}): {exc}") from exc


def execute(root: Path, bundle: Bundle, out, verify, jobs: int, expected: str | None, expected_intent=None):
    bundle.separate(out or verify)
    with publication(out, verify) as (private, dest):
        data = private / "inputs"
        data.mkdir()
        frozen = snapshot(bundle, data)
        plan = [req for req, _ in frozen]
        approved = canonical(plan)
        if expected is not None:
            require(digest(expected) == sha(approved), "review plan digest mismatch")
        owner = intent(frozen)
        if expected_intent is not None:
            require(digest(expected_intent) == sha(owner), "owner intent digest mismatch")
        families = {req.family for req in plan}
        selected = projects(families)
        modules = {r.name: module_for(r, data / r.name) for r in plan}
        code_ids = implementation(modules.values())
        pins = prepare(root, selected, jobs)
        cases = dest / "cases"
        cases.mkdir()

        # Keep builds within each checkout sequential.
        def run_group(family):
            return [measure(item, root, data, cases, modules, bundle.budget) for item in frozen if item[0].family == family]

        with ThreadPoolExecutor(max_workers=jobs) as executor:
            by_id = {row[0].req.name: row for batch in executor.map(run_group, PROJECTS) for row in batch}
        observations = [by_id[req.name][0] for req in plan]
        status, conflicts = evaluate(plan, observations)
        checked = prove(dest / "gate", source(plan, observations, status, conflicts))
        report = {
            "schema": 1, "toolchain": TOOLCHAIN, "pins": pins, "implementation": code_ids,
            "planSHA256": sha(approved), "intentSHA256": sha(owner),
            "cases": [by_id[req.name][1] for req in plan],
            "conflicts": conflicts, "distinctConflicts": issue_counts(conflicts),
            "gate": checked, "status": status, "exit": CODES[status],
        }
        (dest / "plan.json").write_bytes(approved)
        (dest / "intent.json").write_bytes(owner)
        render(dest, report)
        (dest / "report.json").write_bytes(encoded(report))
        require(snapshot(bundle, None) == frozen, "original inputs changed during review")
        for p in selected:
            check_revision(root / p.name, p)
        require(implementation(modules.values()) == code_ids and projects(families) == selected,
                "review implementation changed during run")
    return report
