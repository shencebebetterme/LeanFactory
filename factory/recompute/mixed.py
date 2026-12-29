"""Replay the fixed-point PEFT layer and enumerate routes compatible with the CPU observations.

Trust the intended requests and hooks. Rational calculations do not model general F32 rounding.
"""

from fractions import Fraction
from itertools import product

from .common import Record, require, same


def _mul(matrix, vector):
    return tuple(sum(a * b for a, b in zip(row, vector, strict=True)) for row in matrix)


def _layer(r):
    d = r.raw

    def exact(x):
        if isinstance(x, list):
            return tuple(map(exact, x))
        return Fraction(x, d["units"])

    rows, base, bias = map(exact, (d["inputs"], d["base"], d["bias"]))
    names = [entry["name"] for entry in d["adapters"]]
    sent = [names[i] if i is not None else "__base__" for i in r.view["dispatched_ids"]]
    require(same(sent, d["dispatched"]), "dispatch names do not match finite keys")
    bank = {}
    for entry in d["adapters"]:
        name = entry["name"]
        a, b = exact(entry["a"]), exact(entry["b"])
        scale = Fraction(entry["alpha"], entry["rank"])
        bank[name] = a, b, scale
        coeffs = tuple(tuple(scale * z for z in _mul(b, col)) for col in zip(*a, strict=True))
        require(scale == exact(entry["scale"]) and tuple(zip(*coeffs, strict=True)) == exact(entry["delta"]),
                "adapter coefficient mismatch")
        inputs = tuple(v for v, k in zip(rows, sent, strict=True) if k == name)
        hidden = tuple(_mul(a, v) for v in inputs)
        require(inputs == exact(entry["gather"]), "gather mismatch")
        require(hidden == exact(entry["hidden"]), "hidden activation mismatch")
        require(tuple(_mul(b, h) for h in hidden) == exact(entry["response"]), "response mismatch")

    def run(v, keys):
        y = [x + z for x, z in zip(_mul(base, v), bias, strict=True)]
        for key in keys:
            if key != "__base__":
                a, b, scale = bank[key]
                for j, update in enumerate(_mul(b, _mul(a, v))):
                    y[j] += scale * update
        return tuple(y)

    table = [{key: run(v, [key]) for key in [*names, "__base__"]} for v in rows]

    def dispatch(route):
        return tuple(options[k] for options, k in zip(table, route, strict=True))

    observed = exact(d["mixed"])
    require(dispatch(sent) == observed and dispatch(d["requested"]) == exact(d["isolated"]), "batch mismatch")
    for field, keys in (("disabled", []), ("stacked", d["active"]), ("merged", d["merge_order"])):
        require(tuple(run(v, keys) for v in rows) == exact(d[field]), f"{field} output mismatch")
    require(bias == exact(d["merged_bias"]), "merged bias changed")
    for j, column in enumerate(zip(*exact(d["merged_weight"]), strict=True)):
        unit = tuple(int(i == j) for i in range(len(base[0])))
        expected = tuple(w + b for w, b in zip(column, bias, strict=True))
        require(run(unit, d["merge_order"]) == expected, "merged weight mismatch")

    swaps = sum(a != b for a, b in zip(sent, d["requested"], strict=True))
    differences = sum(x != y for a, b in zip(d["merged"], d["stacked"], strict=True)
                      for x, y in zip(a, b, strict=True))
    require(swaps == (2 if r.index == 3 else 0), "adapter dispatch mismatch")
    require(differences == (12 if r.index == 4 else 0), "merge output differences")
    partial = sorted(d["active"]) != sorted(d["merge_order"])
    require(r.status == int(bool(swaps or partial)), "unexpected mixed decision")
    if r.index != 3:
        return swaps, differences, None

    # Inputs at each hook determine its hidden and response arrays, verified above.
    routes = list(product([*names, "__base__"], repeat=len(rows)))
    matching = [p for p in routes if dispatch(p) == observed]
    compatible = [p for p in matching if all(
        tuple(v for v, key in zip(rows, p, strict=True) if key == e["name"]) == exact(e["gather"])
        for e in d["adapters"])]
    require(set(compatible) == {tuple(sent), tuple(d["requested"])}, "unexpected hook ambiguity")
    probe = [str(run((1, 0, 0), [k])[0]) for k in (sent[0], d["requested"][0])]
    distinct = len(set(map(dispatch, routes)))
    require(distinct == 324 and len(matching) == 4 and probe == ["3/2", "7/2"], "R3 basis or routes")
    ambiguity = dict(routes=len(routes), distinctOutputs=distinct, matchingOutput=len(matching),
                     matchingBranchArraysAndOutput=len(compatible), basisActualAndRequested=probe)
    return swaps, differences, ambiguity


def evaluate(records: list[Record]) -> dict:
    swaps, differences, ambiguity = zip(*map(_layer, records), strict=True)
    first, reverse, wrong, partial = [r.raw for r in records]
    require(first["active"] == reverse["active"][::-1] and
            same(first["merged"], reverse["merged"]), "R2 reversed merge")
    require(same(dict(first, dispatched=wrong["dispatched"]), wrong), "R3 changed more than dispatch")
    require(first["active"] == partial["active"] and partial["merge_order"] == ["blue"], "R4 merge order")
    return dict(routeErrors=list(swaps), mergedDifferences=list(differences), r3=ambiguity[2])
