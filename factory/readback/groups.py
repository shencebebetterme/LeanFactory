"""Project a decoded parquet-groups-v1 recording onto Parquet.Multi.Trace.

Format, source metadata, SQL text and the pruning display stay outside the
typed record. Metric text has a unique spelling in this input grammar.
"""
from copy import deepcopy
import re


def project(doc: dict) -> dict:
    if doc["format"] != "parquet-groups-v1":
        raise ValueError("unexpected groups input format")

    fields = ("query", "groups", "kept", "leaf", "filtered", "unpruned", "duck")
    return {key: deepcopy(doc[key]) for key in fields}


def reconstruct(value: dict) -> dict:
    """Build Parquet.Multi.Trace from the projected input, preserving physical order."""
    def option(x):
        return None if x is None else ("some", x)

    def rows(pairs):
        return [(None, index, option(cell)) for index, cell in pairs]

    def chunk(group):
        bounds = group["bounds"]
        if bounds is not None:
            lo, hi = bounds
            bounds = dict(lo=lo, hi=hi)
        return dict(index=group["index"], offset=group["offset"], rows=rows(group["rows"]),
                    bounds=option(bounds), nullCount=option(group["nullCount"]))

    def counters(run):
        match = re.fullmatch(r"(0|[1-9][0-9]*) total → (0|[1-9][0-9]*) matched", run["metric"])
        if match is None:
            raise ValueError("invalid group metric")
        total, matched = map(int, match.groups())
        return dict(total=total, matched=matched, outputRows=run["outputRows"])

    q = value["query"]
    guard = {"raw": ("raw",), "time": ("time",)}[q["guard"]]
    leaf, filtered, unpruned = value["leaf"], value["filtered"], value["unpruned"]
    return dict(
        query=dict(beforeUs=q["beforeUs"], atUs=q["atUs"], guard=guard),
        groups=[chunk(g) for g in value["groups"]], kept=list(value["kept"]),
        leaf=counters(leaf), scan=rows(leaf["rows"]),
        filtered=counters(filtered), hits=list(filtered["ids"]),
        unpruned=counters(unpruned), baseline=list(unpruned["ids"]),
        duck=list(value["duck"]),
    )
