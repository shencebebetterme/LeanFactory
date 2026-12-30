"""A pinned collection of adjacent Lake projects, each built in isolation."""
from __future__ import annotations

import json
import math
import os
from pathlib import Path
import re
import subprocess
import tempfile
import tomllib
from dataclasses import dataclass

HERE = Path(__file__).resolve().parent.parent
OWNER = "shencebebetterme"
TOOLCHAIN = (HERE / "lean-toolchain").read_text().strip()
AUDIT = (HERE / "factory" / "audit.lean.in").read_text()
MODULE = re.compile(r"[A-Za-z_][A-Za-z0-9_]*(?:\.[A-Za-z_][A-Za-z0-9_]*)*")


class Failure(Exception):
    """A failed workspace precondition or validation."""


@dataclass(frozen=True)
class Project:
    name: str
    revision: str
    group: str

    @property
    def url(self) -> str:
        return f"https://github.com/{OWNER}/{self.name}"


def parse_json(raw: str | bytes, source: str):
    """Reject ambiguous members and non-finite numbers in manifests and saved observations."""
    def obj(pairs):
        parsed = dict(pairs)
        if len(parsed) != len(pairs):
            raise Failure(f"duplicate member in {source}")
        return parsed

    def finite(value):
        n = float(value)
        if not math.isfinite(n):
            raise Failure(f"non-finite number in {source}")
        return n

    return json.loads(raw, object_pairs_hook=obj,
                      parse_float=finite, parse_constant=finite)


def read_json(path: Path):
    return parse_json(path.read_text(encoding="utf-8"), path.name)


def equal_json(a, b):
    """Check the JSON values exactly, preserving array order and boolean versus integer types."""
    return json.dumps(a, sort_keys=True, allow_nan=False) == json.dumps(b, sort_keys=True, allow_nan=False)


def read_lock(path: Path = HERE / "projects.json") -> list[Project]:
    data = read_json(path)
    if type(data["schema"]) is not int or data["schema"] != 1 or data["toolchain"] != TOOLCHAIN:
        raise Failure(f"expected schema 1 with {TOOLCHAIN}")
    result, seen = [], set()
    for row in data["projects"]:
        p = Project(**row)
        if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", p.name) or p.name in seen:
            raise Failure(f"bad or duplicate project name {p.name!r}")
        if not re.fullmatch("[a-f0-9]{40}", p.revision):
            raise Failure(f"{p.name} needs a full git revision")
        if p.group not in ("new", "extended", "existing"):
            raise Failure(f"{p.name} has unknown group {p.group!r}")
        result.append(p)
        seen.add(p.name)
    if not result:
        raise Failure("empty project lock")
    return result


def command(cwd: Path, *args: str) -> str:
    env = dict(os.environ)
    env.setdefault("LEAN_NUM_THREADS", "4")
    proc = subprocess.run(args, cwd=cwd, env=env, stdout=subprocess.PIPE,
                          stderr=subprocess.STDOUT, text=True, errors="replace")
    if proc.returncode:
        raise Failure(f"{' '.join(args)} exited {proc.returncode}\n{proc.stdout[-5000:]}")
    return proc.stdout


def check_revision(folder: Path, project: Project, working_tree: bool = False) -> tuple[str, bool]:
    if not folder.is_dir() or not (folder / ".git").exists():
        raise Failure(f"missing checkout {folder}")
    rev = command(folder, "git", "rev-parse", "--verify", "HEAD").strip()
    if rev != project.revision and not working_tree:
        raise Failure(f"expected {project.revision}, found {rev}. Use a new --root for pinned clones")
    status = command(folder, "git", "status", "--porcelain")
    if status and not working_tree:
        raise Failure(f"checkout has changes\n{status[:600]}")
    if (folder / "lean-toolchain").read_text().strip() != TOOLCHAIN:
        raise Failure(f"expected {TOOLCHAIN}")
    return rev, bool(status)


def checkout(root: Path, project: Project, https: bool = False) -> str:
    """Clone into a fresh directory. Never reset or pull an existing checkout."""
    folder = root / project.name
    if folder.exists() or folder.is_symlink():
        check_revision(folder, project)
        return "present"
    root.mkdir(parents=True, exist_ok=True)
    remote = project.url + ".git" if https else f"git@github.com:{OWNER}/{project.name}.git"
    with tempfile.TemporaryDirectory(dir=root, prefix=".lf-") as tmp:
        stage = Path(tmp) / project.name
        command(root, "git", "clone", "--no-checkout", remote, str(stage))
        command(stage, "git", "checkout", "--detach", project.revision)
        check_revision(stage, project)
        if folder.exists() or folder.is_symlink():
            raise Failure(f"{folder} appeared during clone")
        stage.rename(folder)
    return "cloned"


def modules(folder: Path) -> list[str]:
    """Tracked .lean library files for the flat Lake layout used in this collection."""
    lake = tomllib.loads((folder / "lakefile.toml").read_text())
    if lake.get("srcDir", ".") != ".":
        raise Failure("custom package srcDir requires an explicit module list")
    names, explicit = set(), set()
    for lib in lake["lean_lib"]:
        name = lib["name"]
        if lib.get("srcDir", ".") != ".":
            raise Failure(f"unsupported library layout: {lib}")
        names.add(name)
        # Additional entry points may expose independent readers. Still
        # audit *all* tracked modules below the library, including imports.
        for key in ("roots", "globs"):
            targets = lib.get(key, [name])
            if type(targets) is not list or name not in targets:
                raise Failure(f"unsupported library layout: {lib}")
            for target in targets:
                if key == "globs" and target == name + ".+":
                    continue
                if type(target) is not str or target.split(".", 1)[0] != name or not MODULE.fullmatch(target):
                    raise Failure(f"unsupported library target in {lib}")
                explicit.add(target)
    files = command(folder, "git", "ls-files", "-z", "*.lean").split("\0")
    mods = sorted(s[:-5].replace("/", ".") for s in files if s and s[:-5].split("/")[0] in names)
    # The eight standalone AI Labs entrypoints all define "main". Their own
    # package runs each as a separate Lean program, never as a library import.
    if lake["name"] == "lean-ai-labs":
        mods = [m for m in mods if m not in {name + ".Demo" for name in names}]
    for name in explicit:
        if name not in mods:
            raise Failure(f"missing tracked library root {name}.lean")
    if not mods or not all(MODULE.fullmatch(m) for m in mods):
        raise Failure(f"no modules or invalid module path in {folder}")
    return mods


def check_modules(folder: Path, mods: list[str]) -> int:
    source = AUDIT.replace("-- IMPORTS", "\n".join("import " + m for m in mods))
    source = source.replace("-- MODULES", ", ".join("`" + m for m in mods))
    with tempfile.TemporaryDirectory(prefix="leanfactory-") as tmp:
        probe = Path(tmp) / "Inspect.lean"
        probe.write_text(source)
        log = command(folder, "lake", "env", "lean", "-DwarningAsError=true", str(probe))
    results = re.findall(r"^LEANFACTORY_AUDIT (\d+) (\d+)$", log, re.M)
    if len(results) != 1 or int(results[0][0]) != len(mods):
        raise Failure(f"incomplete audit\n{log[-1000:]}")
    return int(results[0][1])


def audit(folder: Path, project: Project, working_tree: bool = False) -> dict:
    rev, dirty = check_revision(folder, project, working_tree)
    mods = modules(folder)
    command(folder, "lake", "build")
    count = check_modules(folder, mods)
    if (rev, dirty) != check_revision(folder, project, working_tree):
        raise Failure("checkout changed during audit")
    return dict(name=project.name, revision=rev, dirty=dirty, modules=len(mods), theorems=count)
