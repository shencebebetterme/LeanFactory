"""Normalize the ranked pgoutput stream and complete SQL observations."""
from copy import deepcopy


def _row(x):
    if x is None:
        return None
    tenant, sku, units = x
    return dict(tenant=tenant, sku=sku, units=units)


def _cut(c):
    return dict(cursor=c["cursor"], rows=[dict(id=k, units=u) for k, u in c["rows"]])


def project(doc: dict) -> dict:
    if doc["format"] != "pgoutput-inventory-v1":
        raise ValueError("unknown CDC trace")
    commits, sessions = [], []
    for c in doc["commits"]:
        changes = [dict(old=_row(op["old"]), new=_row(op["new"])) for op in c["changes"]]
        commits.append(dict(changes=changes, source=list(map(_row, c["source"]))))
    for s in doc["sessions"]:
        deliveries = [dict(commit=d["commit"], cut=_cut(d["cut"]), writes=d["writes"])
                      for d in s["deliveries"]]
        sessions.append(dict(start=s["start"], confirmed=s["confirmed"], deliveries=deliveries))
    return dict(initial=list(map(_row, doc["initial"])), bootstrap=_cut(doc["bootstrap"]),
                commits=commits, sessions=sessions)


def reconstruct(value: dict) -> dict:
    record = deepcopy(value)
    for tx in record["commits"]:
        for change in tx["changes"]:
            for name in ("old", "new"):
                if change[name] is not None:
                    change[name] = ("some", change[name])
    return record
