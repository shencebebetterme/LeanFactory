"""Check the archived per-axis ONNX graphs and recorded Q/DQ words on a 1/16 grid.

The text extraction covers these templates only. Trust capture and engine identity.
"""

from fractions import Fraction
from itertools import product
import json
import re

from .common import Record, require, same


def _parameters(text, side, plan):
    # Recover both axis attributes and the ordered coefficients from graph text.
    _, declaration, constants, _, *nodes, _ = text.splitlines()
    dims = [plan["shape"][i] for i in plan["perm"]]
    shapes = list(map(json.loads, re.findall(r"\[[0-9, ]+\]", declaration)))
    require(shapes == [plan["shape"], dims, dims], "transpose shapes differ")
    scales, offsets = re.findall(r"\{([^{}]+)\}", constants)
    steps = [Fraction(s.strip()) * 16 for s in scales.split(",")]
    zeros = [int(s) for s in offsets.split(",")]
    axes, ops = [], []
    for node in nodes:
        match = re.fullmatch(r"  (\w+) = (\w+)(?:<([^>]+)>)?\((.*)\)", node)
        require(match is not None, "unexpected ONNX text")
        lhs, op, attr, args = match.groups()
        ops.append((lhs, op, args.split(", ")[0]))
        if op == "Transpose":
            require(json.loads(attr.removeprefix("perm = ")) == plan["perm"], "transpose order")
        else:
            require(args.endswith(", Scale, Zero"), "unexpected graph parameters")
            axes.append(None if attr is None else int(attr.removeprefix("axis = ")))
    if side == "source":
        require(ops == [("B", "QuantizeLinear", "X"), ("A", "DequantizeLinear", "B"),
                        ("Q", "Transpose", "B"), ("Y", "Transpose", "A")], "source wiring")
    else:
        require(ops == [("T", "Transpose", "X"), ("Q", "QuantizeLinear", "T"),
                        ("Y", "DequantizeLinear", "Q")], "target wiring")
    q = plan[side]
    require(axes == [q["axis"]] * 2 and steps == q["steps"] and zeros == q["zeros"], "plan mismatch")
    return (1 if axes[0] is None else axes[0]), list(zip(map(int, steps), zeros, strict=True))


def _quantize(x, step, zero):
    # Round magnitude to even before shifting and clipping.
    n, r = divmod(abs(x), step)
    if 2 * r > step or (2 * r == step and n % 2):
        n += 1
    code = min(127, max(-128, zero + (n if x >= 0 else -n)))
    return code, (code - zero) * step


def _observe(rec):
    frames = 0
    plan = rec.view["plan"]
    graphs = rec.raw["graphs"]
    source, src = _parameters(graphs["source"], "source", plan)
    target, dst = _parameters(graphs["target"], "target", plan)
    # Enumerate input coordinates and sort them by their permuted coordinates.
    coords = product(*(range(n) for n in plan["shape"]))
    moved = sorted((tuple(c[k] for k in plan["perm"]), j, c[source]) for j, c in enumerate(coords))
    reads = [(j, a, out[target]) for out, j, a in moved]
    wrong = sum(a != b for _, a, b in reads)
    require(int(bool(wrong)) == rec.status, "unexpected channel mapping")
    stats = dict(positions=len(reads), wrongChannels=wrong)

    def compare(xs, run=None):
        nonlocal frames
        left = [_quantize(xs[i], *src[a]) for i, a, _ in reads]
        right = [_quantize(xs[i], *dst[b]) for i, _, b in reads]
        if run is None:
            require(all(code == 127 for code, _ in left + right), "expected saturation on both sides")
        else:
            for side, values in (("source", left), ("target", right)):
                codes, decoded = zip(*values, strict=True)
                expected = dict(q=list(codes), dq=list(decoded))
                for engine in ("reference", "ORT_DISABLE_ALL", "ORT_ENABLE_ALL"):
                    require(same(rec.raw[run][side][engine], expected), f"{run} {side} {engine}")
                    frames += 1
        return dict(q=sum(a[0] != b[0] for a, b in zip(left, right, strict=True)),
                    dq=sum(a[1] != b[1] for a, b in zip(left, right, strict=True)))

    for name in ("calibration", "probe"):
        stats[name] = compare(rec.raw[name]["input"], name)
    if rec.index == 3:
        require(wrong == 12 and stats["calibration"] == dict(q=12, dq=0)
                and stats["probe"] == dict(q=12, dq=7), "R3 Q/DQ changes")
        stats["modelOnlyConstant16384"] = compare([16384] * len(reads))
        require(stats["modelOnlyConstant16384"] == dict(q=0, dq=12), "R3 saturation")
    else:
        require(stats["calibration"] == stats["probe"] == dict(q=0, dq=0), "unexpected Q/DQ change")
    return frames, stats


def evaluate(records: list[Record]) -> dict:
    runs = []
    frames = 0
    for rec in records:
        measured, stats = _observe(rec)
        frames += measured
        runs.append(stats)
    return dict(measuredFrames=frames, changesByRecord=runs)
