"""Recompute the two VNNI banks and both scalar outputs for the captured single-column runs.

Trust the recorded operand bytes and CPU observations. Offsets here fit signed 32-bit arithmetic.
"""

from .common import Record, require, same


def _dot(x, w, a=0, b=0):
    return sum((u - a) * (v - b) for u, v in zip(x, w, strict=True))


def _journal(doc):
    x, w, a, b = doc["packedX"], doc["packedW"], doc["za"], doc["zw"]
    seen, order = doc["seen"], doc["order"]
    n = len(doc["w"])
    require(sorted(order) == list(range(n)) and len(x) == len(w) == (n + 15) // 16 * 16,
            "physical width or permutation")
    require(x == [doc["x"][j] for j in order] + [a] * (len(x) - n), "activation layout")
    expected = [doc["w"][j] for j in order] + [b] * (len(w) - n)
    misplaced = [j for j, v in enumerate(w) if v != expected[j]]

    # A register lane receives one four-byte dot every other block.
    terms = [_dot(x[k:k + 4], w[k:k + 4]) for k in range(0, len(x), 4)]
    states = [[[sum(terms[4 * bank + lane:end:8]) for lane in range(4)] for bank in range(2)]
              for end in range(4, len(terms) + 1, 4)]
    require(seen["states"] == states, "prefix register mismatch")
    require(seen["merged"] == [sum(terms[j::4]) for j in range(4)], "merged register mismatch")
    require((seen["raw"], seen["sumX"], seen["sumW"]) == (_dot(x, w), sum(x), sum(w)), "physical sums")
    physical = _dot(x, w, a, b)
    logical = _dot(doc["x"], doc["w"], a, b)
    error = (doc["crossK"] - len(x)) * a * b
    require(seen["output"] == physical + error and seen["onnx"] == logical, "centered outputs")
    return misplaced, error, physical - logical


def _coefficients(doc):
    """Measure the affine error one legal input coordinate at a time."""
    def gap(row):
        packed = [row[j] for j in doc["order"]]
        a, b = doc["za"], doc["zw"]
        return _dot(packed, doc["packedW"][:len(row)], a, b) - _dot(row, doc["w"], a, b)

    base = doc["x"]
    require(min(base) > 0 and base[0] == base[11] == 255 and gap(base) == 0, "masked row")
    slopes = [-gap(base[:j] + [v - 1] + base[j + 1:]) for j, v in enumerate(base)]
    return [[i, slope] for i, slope in enumerate(slopes) if slope]


def evaluate(records: list[Record]) -> dict:
    slots, count_errors, weight_errors = [], [], []
    for record in records:
        doc = record.raw
        require(same(doc, dict(record.view, version=1)), "VNNI readback")
        misplaced, bias, gap = _journal(doc)
        slots.append(misplaced)
        count_errors.append(bias)
        weight_errors.append(gap)
        valid = not misplaced and doc["crossK"] == len(doc["packedX"])
        require(record.status == int(not valid), "layout or cross-term verdict")
    require(slots == [[], [], [], [0, 1], [0, 1]], "misplaced packed weights")
    require(count_errors == [0, 0, 21131, 0, 0], "cross-term drift")
    require(weight_errors == [0, 0, 0, 0, 6885], "weight drift")
    good, _, _, swap, probe = (r.raw for r in records)
    require(good == dict(swap, packedW=good["packedW"]), "R4 hidden swap")
    require(probe["x"] == [0] + swap["x"][1:]
            and probe == dict(swap, x=probe["x"], packedX=probe["packedX"], seen=probe["seen"]),
            "R5 deployment")
    slopes = _coefficients(swap)
    require(slopes == [[0, -27], [11, 27]], "swap coefficients")
    predicted = sum((probe["x"][j] - swap["x"][j]) * slope for j, slope in slopes)
    require(predicted == weight_errors[4], "R5 coordinate prediction")
    return dict(registerDwords=sum(8 * len(r.raw["seen"]["states"]) for r in records),
                countErrors=count_errors, weightErrors=weight_errors, swappedSlots=slots[3],
                maskedOutput=swap["seen"]["output"], inputIndexAndSlope=slopes, predictedProbeGap=predicted)
