"""Verify the proof links on the directory cards and replay their examples."""
from __future__ import annotations

import os
from pathlib import Path
import re
import shlex
import subprocess

from .guide import COUNTERS, ENTRIES, INTEGRATIONS, Counterexample, Entry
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


def example_record(entry: Entry, line: int | None, case: Counterexample | None) -> dict:
    if type(line) is not int or line < 1:
        raise Failure(f"{entry.proof}: invalid proof line")
    result = dict(proof=entry.proof, theorem=entry.theorem, line=line, example=entry.example,
                  command=entry.command, exit=entry.status, signal=entry.signal)
    if case:
        result["counterexample"] = dict(exit=case.status, signal=case.signal, command=case.command,
                                        example=case.example)
        if case.stderr:
            result["counterexample"]["stream"] = "stderr"
    return result


def record(project: Project, entry: Entry, line: int, extra_line: int | None = None) -> dict:
    result = dict(name=project.name, revision=project.revision,
                  **example_record(entry, line, COUNTERS.get(project.name)))
    if project.name in INTEGRATIONS:
        extra, case = INTEGRATIONS[project.name]
        result["integration"] = example_record(extra, extra_line, case)
    return result


def run_example(folder: Path, entry: Entry | Counterexample) -> str:
    env = dict(os.environ, PYTHONOPTIMIZE="0")
    env.setdefault("LEAN_NUM_THREADS", "4")
    result = subprocess.run(shlex.split(entry.command), cwd=folder, env=env,
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                            text=True, errors="replace")
    diagnostic = isinstance(entry, Counterexample) and entry.stderr
    stream = result.stderr if diagnostic else result.stdout
    if result.returncode != entry.status or entry.signal not in stream:
        raise Failure(f"{entry.command}: expected exit {entry.status} and {'stderr' if diagnostic else 'stdout'} containing "
                      f"{entry.signal!r}, saw exit {result.returncode}\n"
                      f"{result.stdout[-800:]}\n{result.stderr[-800:]}")
    return stream.strip()


def demo(folder: Path, project: Project) -> tuple[dict, list[str]]:
    check_revision(folder, project)
    entry = ENTRIES[project.name]
    line = proof_line(folder, entry)
    command(folder, "lake", "build")
    outputs = [run_example(folder, entry)]
    if project.name in COUNTERS:
        case = COUNTERS[project.name]
        command(folder, "git", "ls-files", "--error-unmatch", "--", case.example)
        run_example(folder, case)
    extra_line = None
    if project.name in INTEGRATIONS:
        extra, bad = INTEGRATIONS[project.name]
        extra_line = proof_line(folder, extra)
        command(folder, "git", "ls-files", "--error-unmatch", "--", bad.example)
        outputs.append(run_example(folder, extra))
        run_example(folder, bad)
    check_revision(folder, project)
    return record(project, entry, line, extra_line), outputs


def format_demo(result: dict, outputs: list[str], show_output: bool) -> str:
    """Keep each command with its own output and expected counterexample."""
    entries = [result]
    if "integration" in result:
        entries.append(result["integration"])
    lines = []
    for entry, output in zip(entries, outputs, strict=True):
        lines.append(f"{entry['proof']}:{entry['line']}  {entry['theorem']}")
        lines.append(f"$ {entry['command']}  (exit {entry['exit']})")
        if show_output and output:
            preview = output[:800]
            if len(output) > 800:
                preview += "…"
                if entry["signal"] not in preview:
                    preview += "  " + entry["signal"]
            lines.append(preview)
        if counter := entry.get("counterexample"):
            lines.append(f"$ {counter['command']}  (expected exit {counter['exit']}, {counter['signal']})")
    return "\n  ".join(lines)


def suite(folder: Path, project: Project, logs: Path) -> str:
    """Run the offline suite at the exact pin and keep the full local output."""
    check_revision(folder, project)
    args = ["./scripts/check.sh"]
    if project.name in ("lean-ml-dsa-codec", "lean-ml-kem-ntt"):
        args.append("--lean")
    steps = [args]
    if project.name == "lean-resharding":
        steps.append(["./scripts/check_optimizer.sh"])
    log = logs / (project.name + ".log")
    env = dict(os.environ, PYTHONOPTIMIZE="0")
    env.setdefault("LEAN_NUM_THREADS", "4")
    env.setdefault("OPENBLAS_NUM_THREADS", "1")
    with log.open("x") as handle:
        for step in steps:
            print("$ " + shlex.join(step), file=handle, flush=True)
            proc = subprocess.run(step, cwd=folder, env=env, stdout=handle, stderr=subprocess.STDOUT)
            if proc.returncode:
                raise Failure(f"{shlex.join(step)} exited {proc.returncode}, see {log}\n"
                              f"{log.read_text(errors='replace')[-1400:]}")
    check_revision(folder, project)
    commands = " && ".join(shlex.join(step) for step in steps)
    return f"{commands}   {project.revision[:9]}"
