"""Recover checkpoint values, finite differences and exact two-view SGD writes.

Trust the strict load, recorded object identities, storage offsets and optimizer order.
Only the recorded linear probe is evaluated. No floating-point rounding is simulated.
"""

from fractions import Fraction
import json
import struct

from .common import Record, require


def _weights(checkpoint):
    data = bytes.fromhex(checkpoint)
    n = struct.unpack_from("<Q", data)[0]
    header = json.loads(data[8:8 + n])
    payload = data[8 + n:]
    base = header["embedding.weight"]
    require(header["__metadata__"]["lm_head.weight"] == "embedding.weight", "checkpoint alias")
    require(base["dtype"] == "F32" and base["data_offsets"] == [0, len(payload)], "checkpoint extent")
    return base["shape"], [Fraction(x) for (x,) in struct.iter_unpack("<f", payload)]


def _f32(bits):
    return Fraction(struct.unpack("<f", bits.to_bytes(4, "little"))[0])


def _step(run, probe, shape, weights, options):
    base, head = run["base"], run["head"]
    width = base["cols"]

    def loss(embedding, output):
        lookup = sum(embedding[t * width + j] * g
                     for t, row in zip(probe["tokens"], probe["upstream"], strict=True)
                     for j, g in enumerate(row))
        linear = sum(output[i * width + j] * x * dy
                     for i, dy in enumerate(probe["dy"]) for j, x in enumerate(probe["x"]))
        return lookup + linear

    require([base["rows"], width] == shape and base["offset"] == 0, "checkpoint shape")
    require(base["storage"] == head["storage"], "shared backing")
    # A perturbation of a shared Parameter moves both named views.
    leaves = {}
    for view in (base, head):
        start = view["offset"]
        values = weights[start:start + view["rows"] * view["cols"]]
        require(values == list(map(_f32, view["before"])), "checkpoint view")
        require(leaves.setdefault(view["parameter"], values) == values, "inconsistent shared leaf")
    require(len(leaves) == run["parameters"], "optimizer cardinality")
    views = [leaves[v["parameter"]] for v in (base, head)]
    initial = loss(*views)
    require(initial == _f32(run["loss"]), "linear loss")
    memory, counter = weights.copy(), weights.copy()
    rate, decay = Fraction(options["learning_rate"]), Fraction(options["weight_decay"])
    visited, gradients = {}, []
    for v, values in zip((base, head), views, strict=True):
        grad = []
        for j in range(len(values)):
            values[j] += 1
            grad.append(loss(*views) - initial)
            values[j] -= 1
        require(grad == list(map(_f32, v["grad"])), "finite difference disagrees with gradient")
        gradients.extend(grad)
        parameter = v["parameter"]
        require(v["slot"] == visited.get(parameter, len(visited)), "optimizer order")
        if parameter in visited:
            continue
        visited[parameter] = v["slot"]
        for j, g in enumerate(grad, v["offset"]):
            memory[j] -= rate * (g + decay * memory[j])
            counter[j] += 1
    for v in (base, head):
        start = v["offset"]
        observed = list(map(_f32, v["after"]))
        require(memory[start:start + v["rows"] * v["cols"]] == observed, "SGD write mismatch")
    return initial, gradients, memory, counter


def _different(a, b):
    return [j for j, (x, y) in enumerate(zip(a, b, strict=True)) if x != y]


def evaluate(records: list[Record]) -> dict:
    expected = [(74, 0, 0, 0), (18, 0, 0, 0), (74, 14, 8, 8), (18, 0, 6, 4), (-383, 0, 0, 4)]
    rows = []
    for r, reference in zip(records, expected, strict=True):
        shape, weights = _weights(r.raw["checkpoint"])
        args = r.raw["probe"], shape, weights, r.raw["optimizer"]
        loss, grad, source, counter = _step(r.view["source"], *args)
        other_loss, other_grad, loaded, other_counter = _step(r.view["loaded"], *args)
        grads = _different(grad, other_grad)
        updates = _different(source, loaded)
        visits = _different(counter, other_counter)
        require(loss == other_loss, f"R{r.index} initial losses")
        require((loss, len(grads), len(updates)) == reference[:3], f"R{r.index} step differences")
        require(len(visits) == reference[3], f"R{r.index} unit visit differences")
        require(r.status == int(bool(visits)), f"R{r.index} update plan verdict")
        row = dict(loss=str(loss), gradientDifferences=len(grads), sgdDifferences=len(updates),
                   unitVisitDifferences=visits)
        if r.index == 3:
            require(loaded[0] - source[0] == Fraction(-111, 16384), "split leaf delta")
            row["cellZeroDelta"] = str(loaded[0] - source[0])
        if r.index == 5:
            require(visits == [2, 3, 6, 7], "masked shift positions")
        rows.append(row)
    return dict(runs=rows)
