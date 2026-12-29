"""Verify the proof links on the directory cards and replay their examples."""
from __future__ import annotations

import os
from pathlib import Path
import re
import shlex
import subprocess

from .guide import COUNTERS, ENTRIES, Counterexample, Entry
from .projects import Failure, Project, check_revision, command, modules


def proof_line(folder: Path, entry: Entry) -> int:
    """Link only to a tracked declaration in an audited library module."""
    module = entry.proof[:-5].replace("/", ".")
    if module not in modules(folder):
        raise Failure(f"{entry.proof} is not a tracked library module")
    command(folder, "git", "ls-files", "--error-unmatch", "--", entry.example)
    for relative in (entry.proof, entry.example):
        path = folder / relative
        if not path.is_file() or path.is_symlink():
            raise Failure(f"missing file or unsupported symlink: {path}")
    decl = re.compile(r"^\s*(?:@\[.*?\]\s*)?(?:theorem|lemma)\s+" +
                      re.escape(entry.theorem) + r"(?=[\s:({\[]|$)")
    lines = (folder / entry.proof).read_text().splitlines()
    matches = [i for i, line in enumerate(lines, 1) if decl.match(line)]
    if len(matches) != 1:
        raise Failure(f"expected one declaration of {entry.theorem} in {entry.proof}, found {matches}")
    return matches[0]


def record(project: Project, entry: Entry, line: int) -> dict:
    if type(line) is not int or line < 1:
        raise Failure(f"{project.name}: invalid proof line")
    result = dict(name=project.name, revision=project.revision, proof=entry.proof,
                  theorem=entry.theorem, line=line, example=entry.example, command=entry.command,
                  exit=entry.status, signal=entry.signal)
    if project.name in COUNTERS:
        case = COUNTERS[project.name]
        result["counterexample"] = dict(exit=case.status, signal=case.signal, command=case.command,
                                        example=case.example)
    return result


def run_example(folder: Path, entry: Entry | Counterexample) -> str:
    env = dict(os.environ, PYTHONOPTIMIZE="0")
    env.setdefault("LEAN_NUM_THREADS", "4")
    result = subprocess.run(shlex.split(entry.command), cwd=folder, env=env,
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                            text=True, errors="replace")
    if result.returncode != entry.status or entry.signal not in result.stdout:
        raise Failure(f"{entry.command}: expected exit {entry.status} and stdout containing "
                      f"{entry.signal!r}, saw exit {result.returncode}\n"
                      f"{result.stdout[-800:]}\n{result.stderr[-800:]}")
    return result.stdout.strip()


def demo(folder: Path, project: Project) -> tuple[dict, str]:
    check_revision(folder, project)
    entry = ENTRIES[project.name]
    line = proof_line(folder, entry)
    command(folder, "lake", "build")
    output = run_example(folder, entry)
    if project.name in COUNTERS:
        case = COUNTERS[project.name]
        command(folder, "git", "ls-files", "--error-unmatch", "--", case.example)
        run_example(folder, case)
    check_revision(folder, project)
    return record(project, entry, line), output


def suite(folder: Path, project: Project, logs: Path) -> str:
    """Run the offline suite at the exact pin and keep the full local output."""
    check_revision(folder, project)
    args = ["./scripts/check.sh"]
    if project.name in ("lean-ml-dsa-codec", "lean-ml-kem-ntt"):
        args.append("--lean")
    log = logs / (project.name + ".log")
    env = dict(os.environ, PYTHONOPTIMIZE="0")
    env.setdefault("LEAN_NUM_THREADS", "4")
    env.setdefault("OPENBLAS_NUM_THREADS", "1")
    with log.open("x") as handle:
        proc = subprocess.run(args, cwd=folder, env=env, stdout=handle, stderr=subprocess.STDOUT)
    if proc.returncode:
        raise Failure(f"{shlex.join(args)} exited {proc.returncode}, see {log}\n"
                      f"{log.read_text(errors='replace')[-1400:]}")
    check_revision(folder, project)
    return f"{shlex.join(args)}   {project.revision[:9]}"
