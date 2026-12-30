"""Recreate the paged-cache event sum and each physical allocation lease."""
from copy import deepcopy


def _table(rows):
    return [dict(block=b, born=i) for b, i in rows]


def _event(e):
    tag = e["op"]
    if tag == "run":
        v = {key: deepcopy(e[key]) for key in ("request", "version", "adapter", "tokens")}
        v.update(table=_table(e["table"]), values=deepcopy(e["values"]))
        f = dict(view=v)
        f.update({key: deepcopy(e[key]) for key in
                  ("past", "reads", "writes", "fresh", "logits", "reference", "gate", "up")})
        return dict(op=tag, frame=f)
    if tag == "fork":
        return dict(op=tag, source=e["source"], target=e["target"], table=_table(e["table"]),
                    copies=deepcopy(e["copies"]))
    if tag in ("free", "load", "evict", "reset"):
        return deepcopy(e)
    raise ValueError("unexpected paged-cache event")


def project(doc):
    if doc["schema"] != "hf-paged-v2":
        raise ValueError("unexpected paged-cache schema")
    return dict(layout=deepcopy(doc["layout"]), releases=deepcopy(doc["releases"]),
                events=[_event(e) for e in doc["events"]])


def _constructor(e):
    tag = e["op"]
    if tag == "run":
        return (tag, deepcopy(e["frame"]))
    if tag == "fork":
        pairs = [(None, src, dst) for src, dst in e["copies"]]
        return (tag, e["source"], e["target"], deepcopy(e["table"]), pairs)
    if tag == "free":
        return (tag, e["request"])
    if tag == "load":
        return (tag, e["version"])
    if tag in ("reset", "evict"):
        return (tag,)
    raise ValueError("unexpected paged-cache event")


def reconstruct(value):
    return dict(layout=deepcopy(value["layout"]), releases=deepcopy(value["releases"]),
                events=[_constructor(e) for e in value["events"]])
