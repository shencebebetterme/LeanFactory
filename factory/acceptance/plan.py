"""Explicit, reviewable input plans for single cases and entire directories."""
from __future__ import annotations

from dataclasses import dataclass
import os
from pathlib import Path

from . import INTEGRATIONS, MAX_CASES, PROJECTS
from .protocol import Requirement, digest, direction, encoded, label, require, sha
from .trees import MAX_BYTES, directory, inventory, read_document


@dataclass(frozen=True)
class Input:
    name: str
    family: str
    source: Path
    expected: str | None = None


@dataclass(frozen=True)
class Bundle:
    cases: list[Input]
    container: Path | None = None
    budget: int = MAX_BYTES

    def complete(self):
        if self.container is not None:
            with directory(self.container) as folder:
                require(set(os.listdir(folder)) == {item.name for item in self.cases},
                        "inputs must contain exactly the directories in the plan")

    def separate(self, path: Path | None):
        if not path:
            return
        target = path.resolve()
        for item in self.cases:
            origin = item.source.resolve()
            require(not target.is_relative_to(origin) and not origin.is_relative_to(target),
                    "choose disjoint locations for inputs and review artifacts")
        if self.container:
            require(not target.is_relative_to(self.container.resolve()), "keep reports outside --inputs")


def sample():
    return Bundle([Input(name, name, INTEGRATIONS / name / "sample") for name in PROJECTS])


def parse(plan: Path, inputs: Path | None = None):
    doc = read_document(plan, 128 * 1024)
    require(type(doc) is dict and doc.keys() == {"schema", "cases"} and type(doc["schema"]) is int
            and doc["schema"] == 1 and type(doc["cases"]) is list
            and 1 <= len(doc["cases"]) <= MAX_CASES, "invalid or empty review plan")
    src = inputs or plan.parent / "inputs"
    specs = []
    for item in doc["cases"]:
        require(type(item) is dict and item.keys() in ({"id", "direction"}, {"id", "direction", "inputSHA256"}),
                "invalid plan entry")
        name = label(item["id"])
        expected = digest(item["inputSHA256"]) if "inputSHA256" in item else None
        specs.append(Input(name, direction(item["direction"]), src / name, expected))
    require(len({i.name.casefold() for i in specs}) == len(specs), "duplicate case id")
    require(len({i.expected is None for i in specs}) == 1, "partially sealed plan")
    return Bundle(specs, src)


def snapshot(bundle: Bundle, private: Path | None):
    bundle.complete()
    result = []
    for item in bundle.cases:
        files = inventory(item.source, private / item.name if private else None, bundle.budget)
        observed = sha(encoded(files))
        require(item.expected is None or item.expected == observed, f"{item.name} differs from the sealed plan")
        result.append((Requirement(item.name, item.family, observed), files))
    bundle.complete()
    return result


def canonical(plan: list[Requirement]):
    return encoded({"schema": 1, "cases": [p.export() for p in plan]})


def intent(frozen):
    """Owner-supplied inputs, frozen independently of observations and journal rows."""
    cases = []
    for req, files in frozen:
        if req.family == "rollout":
            candidates = ("fleet.json", "vllm.json", "release.json", "scheduler/vllm.json", "replicas.json")
            names = [n for n in candidates if n in files]
            require(len(names) == 1 or names == ["fleet.json", "vllm.json"],
                    "select a release, a fleet and/or V1 order, a completed engine or a replica order")
        elif req.family == "iceberg":
            names = [n for n in ("batch.json", "evolution.json") if n in files]
            require(len(names) == 1, "select either batch.json or evolution.json")
        else:
            # The peer must share the primary's exact owner, journal and archive files.
            paired = "nodes.json" in files
            base = "primary/" if paired else ""
            registration = (["iris/registration.json", "iris/orders.json"] if base + "iris/" in files
                            else ["bridge/deployment.json"])
            names = (["nodes.json"] if paired else []) + [base + n for n in (*registration, "merchant/policy.json")]
        require(all(name in files and files[name].get("bytes", 0) > 0 for name in names),
                f"{req.name} requires owner files {', '.join(names)}")
        cases.append({"id": req.name, "direction": req.family, "files": {n: files[n] for n in names}})
    return encoded({"schema": 1, "cases": cases})


def freeze_intent(bundle: Bundle, path: Path):
    bundle.separate(path)
    body = intent(snapshot(bundle, None))
    with path.open("xb") as output:
        output.write(body)
    return {"cases": len(bundle.cases), "intentSHA256": sha(body)}


def seal(bundle: Bundle, path: Path):
    bundle.separate(path)
    requirements = [r for r, _ in snapshot(bundle, None)]
    body = canonical(requirements)
    with path.open("xb") as output:
        output.write(body)
    return {"cases": len(requirements), "planSHA256": sha(body)}
