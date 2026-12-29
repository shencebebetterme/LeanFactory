"""Vary one signed start at a time on two captured JAX window graph pairs."""

from copy import deepcopy
from itertools import product
import json
from pathlib import Path


def _addresses(doc, side, starts):
    """Trace each output cell backwards to an original or patch coordinate."""
    def shape(matrix):
        return len(matrix), len(matrix[0])

    h, w = shape(doc["original"])
    ph, pw = shape(doc["patch"])
    vh, vw = shape(doc["source"]["probe"]["view"])
    graph = doc[side]["stablehlo"]

    def first(axis, size, span):
        i = starts[axis]
        if i < 0 and f"stablehlo.compare  LT, %arg{axis + 2}," in graph:
            i += size
        # Choose the nearest legal placement by trying every possible origin.
        return min(range(size - span + 1), key=lambda j: abs(j - i))

    top, left = first(0, h, ph), first(1, w, pw)
    row, col = first(2, h, vh), first(3, w, vw)

    def origin(r, c):
        if top <= r < top + ph and left <= c < left + pw:
            return h * w + (r - top) * pw + c - left
        return r * w + c

    return {
        "cache": [[origin(r, c) for c in range(w)] for r in range(h)],
        "view": [[origin(row + r, col + c) for c in range(vw)] for r in range(vh)],
    }


def _case(base, axis, measured, bounds, tag, reason):
    doc = deepcopy(base)
    doc["starts"][axis] = measured
    doc["intervals"] = [[i, i] for i in doc["starts"]]
    doc["intervals"][axis] = list(bounds)
    values = [v for row in doc["original"] + doc["patch"] for v in row]
    for side in ("source", "target"):
        ids = _addresses(doc, side, doc["starts"])
        doc[side]["probe"] = ids
        doc[side]["words"] = {k: [[values[i] for i in row] for row in m] for k, m in ids.items()}

    grid = product(*(range(lo, hi + 1) for lo, hi in doc["intervals"]))
    unsafe = any(_addresses(doc, "source", s) != _addresses(doc, "target", s) for s in grid)
    return tag, int(unsafe), reason, doc


def cases(root: Path):
    folder = root / "examples/window"
    omitted = json.loads((folder / "omitted.json").read_bytes())
    saturated = json.loads((folder / "saturated.json").read_bytes())

    floor = -len(omitted["original"])
    yield _case(omitted, 0, floor, (floor - 1, floor), "write-row-floor",
                "Both writes start at row zero at and below the negative height.")
    yield _case(omitted, 0, floor, (floor, 0), "write-row-interior",
                "Both endpoints agree but interior starts move the patch down one row.")

    edges = deepcopy(saturated)
    edges["starts"][0], edges["starts"][3] = -(2**31), 2**31 - 1
    yield _case(edges, 1, 0, (0, 1), "write-column-zero",
                "Both legal write columns agree even with opposite signed extremes on other axes.")
    yield _case(edges, 1, 0, (-1, 1), "write-column-negative",
                "Admitting minus one shifts the write column despite a matching call at zero.")

    floor = -len(saturated["original"])
    yield _case(saturated, 2, floor, (floor - 1, floor), "read-row-floor",
                "The row correction still lands at or below zero throughout the interval.")
    yield _case(saturated, 2, floor + 1, (floor, floor + 1), "read-row-successor",
                "One step above the negative height selects the second row only in the source.")

    uniform = deepcopy(saturated)
    for key in ("original", "patch"):
        uniform[key] = [[0] * len(row) for row in uniform[key]]
    yield _case(uniform, 3, 0, (0, 1), "read-column-uniform",
                "Both read columns preserve every origin even with a uniform payload.")
    yield _case(uniform, 3, -1, (-1, 0), "read-column-masked",
                "All words remain zero while a negative read column changes the view origins.")
