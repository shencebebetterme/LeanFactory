"""Regenerate each proof from the trusted project before inspecting it."""

from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict
from pathlib import Path
from tempfile import TemporaryDirectory

from ..anchors import ANCHORS
from ..certificates import compiled_audit, sha
from ..profiles import PROFILES
from ..projects import Failure, HERE, Project, check_revision, command, equal_json, read_json
from .sources import Catalog, bindings, issue_all


def selection(catalog: Catalog) -> dict[str, list[str]]:
    """Use stable readback numbers even when earlier inputs were refused."""
    groups = {name: [name] for name in ANCHORS}
    for label, p in PROFILES.items():
        keys = groups[p.project]
        if label not in catalog.readback:
            keys.append(label)
            continue
        series = catalog.readback[label]["inputs"]
        if any(type(r["exit"]) is not int or r["exit"] not in (0, 1) for r in series):
            raise Failure(f"invalid command status for {label}")
        if [r["exit"] for r in series[:3]] != [0, 0, 1]:
            raise Failure(f"incomplete baseline for {label}")
        keys.extend(f"{label}/R{i}" for i, row in enumerate(series, 1) if row["exit"] == 0)
    return groups


def one(root: Path, project: Project, catalog: Catalog, keys: list[str]) -> dict:
    folder = root / project.name
    check_revision(folder, project)
    command(folder, "lake", "build")
    items = {}
    with TemporaryDirectory(prefix="lf-derivations-") as tmp:
        work = Path(tmp).resolve()
        for i, case in enumerate(issue_all(folder, work, catalog)):
            key = case.key
            if key in items or key not in keys:
                raise Failure(f"unexpected or duplicate derivation {key}")
            local = work / str(i)
            local.mkdir()
            count, dependency, trace = compiled_audit(folder, local, case.source, case.anchor)
            report = (catalog.primary[project.name] if key == project.name
                      else catalog.profiles[key.partition("/")[0]])
            if not equal_json(dependency, report["dependency"]):
                raise Failure(f"different compiled statements at {key}")
            inputs = [dict(location=k, sha256=v) for k, v in case.inputs.items()]
            items[key] = dict(project=project.name, revision=project.revision, inputs=inputs,
                              issued=case.issued, verified=case.verified, proofSHA256=sha(case.source),
                              theorems=count, leanchecker=True, **asdict(case.anchor), **trace)
    if list(items) != keys:
        raise Failure(f"incomplete derivations in {project.name}")
    check_revision(folder, project)
    return items


def run(root: Path, projects: list[Project], jobs: int, check: bool) -> dict:
    catalog = bindings()
    groups = selection(catalog)
    expected = read_json(HERE / "evidence/derivations.json") if check else {}
    if check and set(expected) != {key for group in groups.values() for key in group}:
        raise Failure("incomplete published derivations")
    result = {}
    with ThreadPoolExecutor(max_workers=jobs) as pool:
        futures = [pool.submit(one, root, p, catalog, groups[p.name]) for p in projects]
        for future in futures:
            for key, value in future.result().items():
                if key in result or (check and not equal_json(value, expected[key])):
                    raise Failure(f"duplicate or changed derivation {key}")
                result[key] = value
    return result
