"""Project the typed window record from an admitted JAX graph pair.

Format, backend, JAX versions and raw IR text are external to the record.
Assume the closed graph family with four signed starts in write/read order.
"""

from copy import deepcopy
import re


def _wrap(graph):
    # A target clamp consumes either the raw start or the signed select.
    selects = dict(re.findall(r"(%\d+) = stablehlo\.select %\d+, %\d+, (%arg\d+) :", graph))
    operands = re.findall(r"stablehlo\.maximum (%\w+),", graph)
    if [selects.get(v, v) for v in operands] != [f"%arg{i}" for i in range(2, 6)]:
        raise ValueError("unexpected target start operands")
    return [v in selects for v in operands]


def project(doc: dict) -> dict:
    if doc["format"] != "jax-window-v1" or doc["backend"] != "cpu":
        raise ValueError("unexpected window input format")

    def shape(matrix):
        return [len(matrix), len(matrix[0])]

    def observation(side):
        return {run: {port: doc[side][run][port] for port in ("cache", "view")}
                for run in ("words", "probe")}

    return {
        "shapes": {"original": shape(doc["original"]), "patch": shape(doc["patch"]),
                   "view": shape(doc["source"]["words"]["view"])},
        "intervals": doc["intervals"],
        "wrap": _wrap(doc["target"]["stablehlo"]),
        "starts": doc["starts"],
        "original": doc["original"],
        "patch": doc["patch"],
        "source": observation("source"),
        "target": observation("target"),
    }


def reconstruct(value: dict) -> dict:
    """Build a named Window.Record from the projected data."""
    def point(key):
        row, col = value["shapes"][key]
        return {"row": row, "col": col}

    axes = ("writeRow", "writeCol", "readRow", "readCol")
    plan = {"size": point("original"), "patch": point("patch"), "view": point("view")}
    for key, (lo, hi), wrap in zip(axes, value["intervals"], value["wrap"], strict=True):
        plan[key] = {"lo": lo, "hi": hi, "wrap": wrap}
    starts = dict(zip(axes, value["starts"], strict=True))
    # Observation and output field names already match the Lean structures.
    return {"plan": plan, "starts": starts,
            **{k: deepcopy(value[k]) for k in ("original", "patch", "source", "target")}}
