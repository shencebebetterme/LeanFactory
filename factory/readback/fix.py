"""Read back all FIX order, report, delivery and active-lot fields."""
from copy import deepcopy

KINDS = {"0": "ack", "F": "trade", "G": "correct", "H": "bust"}


def project(doc):
    view = {k: deepcopy(doc[k]) for k in ("order", "frames")}
    for frame in view["frames"]:
        report = frame["wire"]["report"]
        report["kind"] = KINDS[report["kind"]]
    return view


def reconstruct(view):
    trace = deepcopy(view)
    for frame in trace["frames"]:
        wire = frame["wire"]
        report = wire["report"]
        report["kind"] = (report["kind"],)
        for obj, key in [(frame, "callback"), (wire, "original")]:
            if obj[key] is not None:
                obj[key] = ("some", obj[key])
    return trace
