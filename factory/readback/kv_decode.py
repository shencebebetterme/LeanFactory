"""The decoded KV object and the Lean trace have identical fields and units."""

from copy import deepcopy


def project(doc: dict) -> dict:
    # Keep every key, nested list, integer and null. Raw JSON spelling is external.
    return deepcopy(doc)


def reconstruct(value: dict) -> dict:
    # Row.parent is the only Option. Physical row zero is a real parent.
    trace = deepcopy(value)
    for frame in trace["frames"]:
        for row in frame["rows"]:
            parent = row["parent"]
            if parent is not None:
                row["parent"] = ("some", parent)
    return trace
