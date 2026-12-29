"""Derive alternative scans from the recorded rows without running an engine."""
from copy import deepcopy
import json
from pathlib import Path

DAY_US = 86_400_000_000


def _could_match(group, query):
    """Find the first target time in the closed interval, even across midnight."""
    if group["nullCount"] == len(group["rows"]):
        return False
    if group["bounds"] is None:
        return True  # The recorded cutoffs all permit at least one earlier day.
    low, high = group["bounds"]
    first = low + (query["atUs"] - low) % DAY_US
    return first <= high and first < query["beforeUs"]


def _plan(trace, kept, *, forget_nulls=False, cutoff=None):
    doc = deepcopy(trace)
    groups, query = doc["groups"], doc["query"]
    if forget_nulls:
        for group in groups:
            if group["nullCount"] == len(group["rows"]):
                group["nullCount"] = None
    if cutoff is not None:
        old = str(query["beforeUs"])
        for key in ("sql", "duckSQL", "pruningPredicate"):
            if doc[key].count(old) != 1:
                raise ValueError(f"Expected one cutoff in {key}")
            doc[key] = doc[key].replace(old, str(cutoff))
        query["beforeUs"] = cutoff

    def matches(rows):
        return [i for i, ts in rows if ts is not None and ts < query["beforeUs"]
                and ts % DAY_US == query["atUs"]]

    full = matches(row for group in groups for row in group["rows"])
    if cutoff is None and not full == doc["duck"] == doc["unpruned"]["ids"]:
        raise ValueError("Captured baselines disagree with the direct row scan")
    rows = [row for group in groups if group["index"] in kept for row in group["rows"]]
    hits = matches(rows)
    metric = f"{len(groups)} total → {len(kept)} matched"
    doc["kept"] = kept
    doc["leaf"].update(metric=metric, outputRows=len(rows), rows=deepcopy(rows))
    doc["filtered"].update(metric=metric, outputRows=len(rows), ids=hits)
    doc["unpruned"]["ids"] = full
    doc["duck"] = full.copy()
    uncertain = any(_could_match(g, query) for g in groups if g["index"] not in kept)
    return int(hits != full or uncertain), doc


def cases(root: Path):
    """Each adjacent pair scans the same number of groups and physical rows."""
    examples = root / "examples"
    one = json.loads((examples / "groups-unsafe.json").read_bytes())
    midnight = json.loads((examples / "groups-alt.json").read_bytes())
    boundary = midnight["groups"][4]["bounds"][0]

    def trial(tag, reason, *args, **kwargs):
        status, doc = _plan(*args, **kwargs)
        return tag, status, reason, doc

    yield trial("keep-twins", "The mixed group retains both matching IDs at the same timestamp.",
                one, [1, 2, 3, 5])
    yield trial("drop-twins", "An equal-sized replacement loses both IDs despite matching timestamps elsewhere.",
                one, [1, 2, 4, 5])

    yield trial("keep-overnight", "The scan keeps the midnight-spanning interval and skips a single-time group.",
                midnight, [1, 4, 5, 6])
    yield trial("drop-overnight", "No hit disappears, but the skipped interval includes a possible midnight.",
                midnight, [3, 4, 5, 6])

    yield trial("keep-unknown", "The group with missing bounds and null count stays in the scan.",
                midnight, [1, 2, 4, 5, 6], forget_nulls=True)
    yield trial("drop-unknown", "The rows are all NULL, but the missing count cannot justify skipping them.",
                midnight, [0, 1, 3, 4, 5], forget_nulls=True)

    yield trial("at-cutoff", "A midnight exactly at the strict cutoff cannot match.",
                midnight, [1, 3, 5], cutoff=boundary)
    yield trial("past-cutoff", "One more microsecond admits a midnight that the unchanged scan misses.",
                midnight, [1, 3, 5], cutoff=boundary + 1)
