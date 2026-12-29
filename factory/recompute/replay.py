"""Run bounded calculations and inject semantic errors after matching the recorded file digests."""

from copy import deepcopy
from importlib import import_module
from pathlib import Path

from ..certificates import sha
from ..projects import HERE, read_json
from .common import require, same
from .differences import summary
from .sources import compact


def replace_leaf(obj, path, before, after):
    require(type(path) is list and path and not same(before, after), "invalid edit")
    for i, key in enumerate(path):
        if type(obj) is list:
            require(type(key) is int and 0 <= key < len(obj), f"invalid index at {path}")
        else:
            require(type(obj) is dict and type(key) is str and key in obj, f"invalid key at {path}")
        if i == len(path) - 1:
            require(same(obj[key], before), f"different original value at {path}")
            obj[key] = deepcopy(after)
        else:
            obj = obj[key]


def challenge(evaluate, rows, edit, project):
    index, signal = edit["index"], edit["error"]
    require(type(index) is int and 1 <= index <= len(rows) and type(signal) is str and signal, "invalid control")
    trial = deepcopy(rows)
    row = trial[index - 1]
    targets = set()
    for field, path, before, after in edit["edits"]:
        require(field in ("raw", "view"), "controls may change only data")
        target = (field, *path)
        require(target not in targets, "duplicate change")
        replace_leaf(getattr(row, field), path, before, after)
        targets.add(target)
    require(not same(row.raw, rows[index - 1].raw), "control must change the original input")
    changed = not same(row.view, rows[index - 1].view)
    require(changed, "control must also change the projected record")
    # A mismatched view would let a file consistency check masquerade as a semantic failure.
    matches = same(project(deepcopy(row.raw)), row.view)
    require(matches, f"control {edit['name']} differs after projection")
    try:
        evaluate(trial)
    except ValueError as exc:
        require(signal in str(exc), f"wrong diagnosis for {edit['name']}: {exc}")
        return dict(index=index, diagnosis=str(exc), edits=len(targets), editedReadback=changed,
                    projectionMatched=matches)
    raise ValueError(f"missed control {edit['name']}")


def exact(value):
    if value is None or type(value) in (int, str, bool):
        return True
    if type(value) is list:
        return all(map(exact, value))
    return type(value) is dict and all(type(k) is str and exact(v) for k, v in value.items())


def replay(evaluate, rows, edits, project):
    original = compact([vars(r) for r in rows])
    facts = evaluate(rows)
    require(type(facts) is dict and facts and exact(facts), "expected exact JSON facts")
    require(original == compact([vars(r) for r in rows]), "calculation altered its inputs")
    controls = {}
    for edit in edits:
        name = edit["name"]
        require(type(name) is str and name and name not in controls, "invalid or repeated control name")
        controls[name] = challenge(evaluate, rows, edit, project)
    require(len(controls) == 2, "expected two independent negative controls")
    return dict(facts=facts, controls=controls, comparisons=summary(rows))


def run(samples, evidence, check):
    """Module names come only from the trusted, fixed command set."""
    from ..readback import MODELS

    edits = read_json(Path(__file__).with_name("controls.json"))
    require(edits.keys() == MODELS.keys() == evidence.keys(), "incomplete controls or command list")
    expected = read_json(HERE / "evidence/recompute.json") if check else {}
    if check:
        require(expected.keys() == evidence.keys(), "incomplete published calculations")
    results = {}
    for key, rows in samples.items():
        require(key in MODELS, f"unknown calculation {key}")
        evaluate = import_module("." + key.replace("-", "_"), __package__).evaluate
        row = evidence[key]
        try:
            item = replay(evaluate, rows, edits[key], MODELS[key].project)
        except ValueError as exc:
            raise ValueError(f"{key}: {exc}") from exc
        item.update(project=row["project"], revision=row["revision"], inputs=len(rows),
                    readbackSHA256=sha(compact(row)), controlsSHA256=sha(compact(edits[key])))
        require(item["comparisons"]["pairs"] == row["separations"], f"wrong comparison count for {key}")
        if check:
            require(same(item, expected[key]), f"different calculated facts for {key}")
        results[key] = item
    return results
