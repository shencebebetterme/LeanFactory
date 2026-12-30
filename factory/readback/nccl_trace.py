"""Recover process-group keys, local Flight Recorder IDs and DDP bucket layouts."""

from copy import deepcopy


def project(doc: dict) -> dict:
    if doc["format"] != "ddp-fr-v1" or doc["backend"] not in ("gloo", "nccl"):
        raise ValueError("unexpected DDP recording")

    def key(row):
        return dict(group=row["group"], seq=row["seq"])

    def segments(b):
        return [dict(name=list(p["name"].encode("ascii")), width=p["width"]) for p in b["layout"]]

    return dict(
        backend=doc["backend"],
        calls=[dict(key=key(c), members=c["members"].copy()) for c in doc["calls"]],
        events=[dict(key=key(e), rank=e["rank"], recordId=e["recordId"], pgId=e["pgId"],
                     inputWidth=e["inputWidth"], outputWidth=e["outputWidth"]) for e in doc["events"]],
        buckets=[dict(key=key(b), rank=b["rank"], layout=segments(b), inputs=b["inputs"].copy(),
                      reduced=b["reduced"].copy()) for b in doc["buckets"]],
    )


def reconstruct(value: dict) -> dict:
    if value["backend"] not in ("gloo", "nccl"):
        raise ValueError("unexpected DDP backend")
    return dict(backend=(value["backend"],), calls=deepcopy(value["calls"]),
                events=deepcopy(value["events"]), buckets=deepcopy(value["buckets"]))
