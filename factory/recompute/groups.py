"""Recompute IDs and possible skipped matches on the archived microsecond timestamps.

Assume the decoded rows and the mapping of the two filters to SQL. The observed
leaf came from a separate run. Its membership describes emitted rows only.
"""

from datetime import datetime, timedelta
from itertools import combinations

from .common import Record, require, same

DAY = 86_400_000_000


def _ids(rows, query):
    # Either IS TRUE placement requires both comparisons to be true in WHERE.
    def instant(us):
        return datetime(1970, 1, 1) + timedelta(microseconds=us)

    cutoff = instant(query["beforeUs"])
    clock = instant(query["atUs"]).time()
    return [i for i, us in rows if us is not None and instant(us) < cutoff and instant(us).time() == clock]


def _stats_match(group, values):
    """The archived bounds, where present, are exact extrema."""
    count, bounds = group["nullCount"], group["bounds"]
    known = [v for v in values if v is not None]
    return (count is None or values.count(None) == count) and (
        bounds is None or bool(known) and same(bounds, [min(known), max(known)]))


def _risks(chunks, kept, q):
    for j, g in enumerate(chunks):
        if j in kept or g["nullCount"] == len(g["rows"]):
            continue
        lo, hi = g["bounds"] or (-(2**63), 2**63 - 1)
        # First target clock instant on or after the lower bound.
        target = lo + (q["atUs"] - lo) % DAY
        if target <= hi and target < q["beforeUs"]:
            yield j


def _same_stats_witness(group, full, query):
    """Try changing a single unobserved timestamp to the next day's target."""
    replacement = DAY + query["atUs"]
    values = [v for _, v in group["rows"]]
    for j, (key, _) in enumerate(group["rows"]):
        if _stats_match(group, values[:j] + [replacement] + values[j + 1:]):
            changed = [[i, replacement if i == key else v] for i, v in full]
            if key in _ids(changed, query):
                return key
    raise ValueError("no replacement preserves the observed statistics")


def evaluate(records: list[Record]) -> dict:
    lost, possible, hidden = {}, {}, {}
    choices, lossless = 0, []
    for record in records:
        d, name = record.raw, f"r{record.index}"
        chunks, q, scan = d["groups"], d["query"], d["leaf"]["rows"]
        seen = {i for i, _ in scan}
        full, kept = [], []
        for j, g in enumerate(chunks):
            values = [us for _, us in g["rows"]]
            require(_stats_match(g, values), "group statistics disagree with timestamps")
            require((g["index"], g["offset"]) == (j, len(full)), "incorrect group offset")
            numbered = [[i, v] for i, v in enumerate(values, len(full))]
            require(same(numbered, g["rows"]), "row IDs differ from file positions")
            full.extend(numbered)
            if any(i in seen for i, _ in numbered):
                kept.append(j)

        require(same(kept, d["kept"]), "leaf membership differs from group list")
        require(same(scan, [r for j in kept for r in chunks[j]["rows"]]), "incomplete leaf group")
        for run in (d["leaf"], d["filtered"]):
            require(run["metric"] == f"{len(chunks)} total → {len(kept)} matched"
                    and run["outputRows"] == len(scan), "scan counter mismatch")
        expected, hits = _ids(full, q), _ids(scan, q)
        require(same(expected, d["unpruned"]["ids"]) and same(expected, d["duck"]), "wrong full scan IDs")
        require(same(hits, d["filtered"]["ids"]), "wrong pruned IDs for leaf")
        risks = list(_risks(chunks, kept, q))
        if risks:
            possible[name] = risks
        if hits != expected:
            lost[name] = [k for k in expected if k not in hits]
        elif risks:
            hidden[name] = [_same_stats_witness(chunks[j], full, q) for j in risks]
        require(int(bool(risks)) == record.status, "unexpected skipped interval verdict")

        if record.index == 1:
            for js in combinations(range(len(chunks)), len(kept)):
                rows = [r for j in js for r in chunks[j]["rows"]]
                if len(rows) == len(scan):
                    choices += 1
                    if _ids(rows, q) == expected:
                        lossless.append(list(js))

    require(choices == 4 and lossless == [[1, 3, 5]], "unexpected R1 alternatives")
    require(lost == {"r3": [3], "r5": [9, 10], "r11": [12]}, "wrong observed omissions")
    require(hidden == {"r7": [3], "r9": [5]}, "missing same-statistics witnesses")
    return dict(r1SameCounterChoices=choices, r1LosslessChoices=lossless, lostIds=lost,
                skippedGroupsAllowingMatches=possible, extraIdsWithSameStatistics=hidden)
