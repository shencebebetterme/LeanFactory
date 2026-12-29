"""Fit one or two updates per logical batch to the archived single-channel Q16 observations.

The initial state and input batches are trusted. A fit does not identify a PyTorch call site.
"""

from decimal import Decimal, localcontext
from fractions import Fraction
from statistics import mean, pvariance, variance
from typing import NamedTuple

from .common import Record, require, same

TICKS = 1 << 16


class _Fit(NamedTuple):
    copies: int
    training: list[int]
    output: list[int]
    count: int


def _normalize(xs, center, spread):
    def decimal(value):
        return Decimal(value.numerator) / Decimal(value.denominator)

    with localcontext() as ctx:
        ctx.prec = 60
        scale = TICKS / (decimal(spread) + Decimal("0.00001")).sqrt()
        values = [(decimal(x) - decimal(center)) * scale for x in xs]
        # All archived ticks have a clear margin from either rounding boundary.
        require(all(abs(y - round(y)) < Decimal("0.4999999999") for y in values), "near rounding tie")
        return [round(y) for y in values]


def _prefixes(initial, momentum, copies, moments):
    """Use a closed weighted sum, independent of the observed intermediate buffers."""
    count = initial["num_batches_tracked"]
    decay = None if momentum is None else (1 - Fraction(momentum, TICKS)) ** copies

    def buffer(field, values):
        seed = Fraction(initial[field], TICKS)
        if decay is None:
            return (count * seed + copies * sum(values)) / (count + copies * len(values))
        tail = sum(x * decay**i for i, x in enumerate(reversed(values)))
        return decay**len(values) * seed + (1 - decay) * tail

    states = []
    for i in range(1, len(moments) + 1):
        means, variances = zip(*moments[:i], strict=True)
        m = buffer("running_mean", means)
        v = buffer("running_var", variances)
        states.append(dict(num_batches_tracked=count + copies * i,
                           running_mean=m * TICKS, running_var=v * TICKS))
    return states


def _fit(record):
    doc = record.raw
    training, moments = [], []
    for step in doc["steps"]:
        xs = [Fraction(x) for chunk in step["chunks"] for x in chunk]
        avg = mean(xs)
        moments.append((avg, variance(xs)))
        ticks = _normalize(xs, avg, pvariance(xs))
        require(same(ticks, step["training"]), "training ticks disagree with population variance")
        training.extend(ticks)

    matches = []
    for copies in (1, 2):
        predicted = _prefixes(doc["initial"], doc["momentum"], copies, moments)
        if predicted == [f["after"] for f in doc["steps"]]:
            matches.append((copies, predicted[-1]))
    require(len(matches) == 1, "running prefixes do not identify a unique update count")
    copies, last = matches[0]
    require(last == doc["frozen"], "evaluation changed a running buffer")
    output = _normalize(doc["probe"], last["running_mean"] / TICKS, last["running_var"] / TICKS)
    require(same(output, doc["evaluation"]), "evaluation ticks disagree with reconstructed buffers")
    return _Fit(copies, training, output, last["num_batches_tracked"])


def evaluate(records: list[Record]) -> dict:
    fits = [_fit(r) for r in records]
    direct, repeated = fits[0], fits[-1]
    first, last = records[0].raw, records[-1].raw
    require(all(same(first[key], last[key]) for key in ("probe", "initial", "momentum")),
            "different BatchNorm settings")
    require([s["chunks"] for s in first["steps"]] == [s["chunks"] for s in last["steps"]],
            "different training inputs")
    copies = [f.copies for f in fits]
    require(copies == [1, 1, 2] and records[1].raw["momentum"] is None, "unexpected update counts")
    require(len(direct.training) == 14 and direct.training == repeated.training, "training tick mismatch")
    pairs = zip(direct.output, repeated.output, strict=True)
    changes = [i for i, (a, b) in enumerate(pairs) if a != b]
    require(changes == [0, 1, 2, 3], "unexpected evaluation differences")
    effective = 1 - (1 - Fraction(last["momentum"], TICKS)) ** repeated.copies
    return dict(updatesPerBatch=copies, finalCounts=[f.count for f in fits],
                r1R3MatchingTrainingTicks=len(direct.training),
                r1R3ChangedEvaluationPositions=changes, r3EffectiveWeight=str(effective))
