"""Input selection for independent replay. Submitted files are data only."""

from copy import deepcopy
from dataclasses import replace
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from ..certificates import sha
from ..projects import HERE, check_revision, parse_json, read_json, read_lock
from ..readback import MODELS
from ..readback.runner import compare_rows, scalar_count, source_cases
from ..scorecard import additional, reports
from ..variants import PAIRS
from .common import Record, require, same


def evidence():
    report = read_json(HERE / "evidence/readback.json")
    pins = {p.name: p for p in read_lock()}
    require(set(report) == set(MODELS) == set(PAIRS), "incomplete readback evidence")
    for label, row in report.items():
        project = pins[PAIRS[label].project]
        require((row["project"], row["revision"]) == (project.name, project.revision),
                f"different project revision for {label}")
    return report


def compact(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def records(key, reference, raw_inputs, exported=None):
    """Check each projection against the published digest and, when supplied, the Lean readback."""
    rows = []
    inputs = reference["inputs"]
    for i, (meta, raw) in enumerate(zip(inputs, raw_inputs, strict=True), 1):
        label = f"{key}/R{i}"
        require(sha(raw) == meta["inputSHA256"], f"wrong input at {label}")
        doc = parse_json(raw, label)
        view = MODELS[key].project(deepcopy(doc))
        require(sha(compact(view)) == meta["projectionSHA256"] and scalar_count(view) == meta["scalars"],
                f"wrong projection at {label}")
        rows.append(Record(i, doc, view, meta["exit"], meta["tag"], meta["path"] is not None))
    views = [r.view for r in rows]
    compare_rows(views, views if exported is None else exported)
    require(sha((json.dumps(views, sort_keys=True, indent=2) + "\n").encode()) == reference["projectionsSHA256"],
            f"wrong projection file for {key}")
    if exported is not None:
        return [replace(row, view=value) for row, value in zip(rows, exported, strict=True)]
    return rows


def checkout_records(root, labels, report):
    """Reconstruct from the pinned recordings, without invoking the Lean compiler or a child checker."""
    _, live = reports()
    profiles = additional(live)
    variants = read_json(HERE / "evidence/variants.json")
    projects = {p.name: p for p in read_lock()}
    result = {}
    for key in labels:
        row = report[key]
        project = projects[row["project"]]
        folder = root / project.name
        check_revision(folder, project)
        originals = live[project.name]["compared"]
        with TemporaryDirectory() as tmp:
            cases = source_cases(folder, key, Path(tmp), originals, profiles[key], variants.get(key))
            data = []
            for item, (tag, raw, status, digest, path) in zip(row["inputs"], cases, strict=True):
                require(same([tag, status, digest, path], [item[k] for k in ("tag", "exit", "proofSHA256", "path")]),
                        f"changed recording or certificate for {key}/{tag}")
                data.append(raw)
        result[key] = records(key, row, data)
        check_revision(folder, project)
    return result


# Largest current file is under 3 MiB. Bound the read before inspecting any content.
LIMIT = 8 * 1024 * 1024


def regular(path, digest):
    require(not path.is_symlink() and path.is_file() and path.stat().st_size <= LIMIT,
            f"expected a regular file of at most {LIMIT} bytes at {path}")
    with path.open("rb") as stream:
        raw = stream.read(LIMIT + 1)
    require(len(raw) <= LIMIT and sha(raw) == digest, f"file differs at {path}")
    return raw


def members(path):
    require(not path.is_symlink() and path.is_dir(), f"expected an ordinary directory at {path}")
    return {p.name for p in path.iterdir()}


def archived_records(folder, labels, report):
    """Authenticate the entire submitted tree, even if the caller selects a single command."""
    found = members(folder)
    available = found - {"report.json"}
    require("report.json" in found and set(labels) <= available <= report.keys(), "unexpected readback selection")
    expected = {k: report[k] for k in sorted(available)}
    regular(folder / "report.json", sha((json.dumps(expected, sort_keys=True, indent=2) + "\n").encode()))
    result = {}
    for key, row in expected.items():
        path = folder / key
        files = {name + ".lean": digest for name, digest in row["modules"].items()}
        files["projections.json"] = row["projectionsSHA256"]
        for i, record in enumerate(row["inputs"], 1):
            files[f"R{i}.json"] = record["inputSHA256"]
            files[f"R{i}.lean"] = record["proofSHA256"]
        require(members(path) == files.keys(), f"missing or unexpected file in {path}")
        checked = {name: regular(path / name, digest) for name, digest in files.items()}
        if key in labels:
            views = parse_json(checked["projections.json"], key)
            raw = [checked[f"R{i+1}.json"] for i in range(len(row["inputs"]))]
            result[key] = records(key, row, raw, views)
    return result
