"""Independently differentiate the two-head objective and replay DDP by slot.

The analytic derivative is independent of parameter registration order. Only
the wire calculation uses the observed GradBucket packing on each rank.
"""
from .common import Record, require, same


def _gradients(rank, step, masked):
    # d/d(left,right) sum(left*x + right*y), under the measured linear loss.
    left = [u + 2 * rank + 2 * step for u in (2, 4)]
    if masked:
        return {"left": left, "right": left}
    return {"left": left,
            "right": [u + 4 * rank + 2 * step for u in (10, 6)]}


def _average(rows):
    result = []
    for column in zip(*rows, strict=True):
        q, r = divmod(sum(column), len(rows))
        require(r == 0, "nonintegral gradient mean")
        result.append(q)
    return result


def _table(rows):
    result = {(e["group"], e["seq"], e["rank"]): e for e in rows}
    require(len(result) == len(rows), "duplicate member observation")
    return result


def _inspect(record, masked=False):
    raw = record.raw
    require(raw["backend"] == "gloo", "expected the live CPU backend")
    events = _table(raw["events"])
    hooks = _table(raw["buckets"])
    expected = {(c["group"], c["seq"], r) for c in raw["calls"] for r in c["members"]}
    require(events.keys() == expected == hooks.keys(), "incomplete recording")
    group_map, aliases, ids = {}, {}, set()
    for (g, _, r), e in events.items():
        local = e["pgId"]
        require(group_map.setdefault((r, local), g) == g and aliases.setdefault((r, g), local) == local,
                "ambiguous rank-local process group ID")
        point = (r, e["recordId"])
        require(point not in ids, "ambiguous Flight Recorder entry")
        ids.add(point)
        require(e["inputWidth"] == e["outputWidth"] == 4, "unexpected collective width")

    steps, mismatches, totals, swapped = {}, [], [], []
    for call in raw["calls"]:
        g, seq, members = call["group"], call["seq"], call["members"]
        require(members == [g - 1, g] and g in (1, 2), "wrong neighboring ranks")
        step = steps.get(g, 0)
        steps[g] = step + 1
        means = {n: _average([_gradients(r, step, masked)[n] for r in members]) for n in ("left", "right")}
        names, sent = {}, []
        for r in members:
            b = hooks[g, seq, r]
            names[r] = [p["name"] for p in b["layout"]]
            require(sorted(names[r]) == ["left", "right"] and
                    [p["width"] for p in b["layout"]] == [2, 2], "changed parameter layout")
            actual = [v for n in names[r] for v in _gradients(r, step, masked)[n]]
            require(same(b["inputs"], actual), "input disagrees with derivative by name")
            sent.append(actual)
        if len({tuple(x) for x in names.values()}) != 1:
            swapped.append(g)
        received = _average(sent)
        totals.append(sum(received))
        for r in members:
            observed = hooks[g, seq, r]["reduced"]
            require(same(observed, received), "observed gradients disagree with flat all-reduce")
            reference = [v for n in names[r] for v in means[n]]
            wrong = [i for i in range(4) if reference[i] != observed[i]]
            if wrong:
                mismatches.append(dict(group=g, sequence=seq, rank=r, order=names[r],
                                       expected=reference, observed=observed, wrongSlots=wrong))
    require(swapped == ([2] if record.status else []), "incorrect parameter order verdict")
    require(bool(mismatches) == (bool(record.status) and not masked), "incorrect named gradient verdict")
    return totals, mismatches


def evaluate(records: list[Record]) -> dict:
    good, again, bad, masked = records
    one, two, three = map(_inspect, records[:3])
    hidden, wrong = _inspect(masked, masked=True)
    require(not wrong and hidden == [16, 24] and
            [b["layout"] for b in masked.raw["buckets"]] == [b["layout"] for b in bad.raw["buckets"]],
            "layout mismatch masked by equal derivatives")
    require(same(good.view["events"], bad.view["events"]), "different recorder projections")
    require(one[0] == three[0] == [28, 40] and two[0] == [28, 36, 40, 48],
            "changed per-call totals")
    count = sum(len(m["wrongSlots"]) for m in three[1])
    require(count == 8, "expected eight named discrepancies")
    local = [dict(rank=e["rank"], pgId=e["pgId"], recordId=e["recordId"])
             for e in bad.raw["events"] if e["group"] == 2]
    return dict(selectedCalls=[len(r.raw["calls"]) for r in records],
                totalsByCall=[one[0], two[0], three[0], hidden], maskedWrongNamedWords=0, sharedGroup2LocalIDs=local,
                identicalRecorderProjection=True, wrongNamedWords=count, differences=three[1])
