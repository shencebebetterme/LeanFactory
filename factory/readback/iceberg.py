"""Use the same ordinal space for file paths as position deletes and Arrow scan tasks."""
from copy import deepcopy


def project(doc: dict) -> dict:
    if doc["format"] != "iceberg-v2-positions-v1":
        raise ValueError("unknown Iceberg position trace")
    for key in ("files", "deletes"):
        paths = [item["path"] for item in doc[key]]
        if paths != sorted(set(paths)):
            raise ValueError("ambiguous Iceberg path index")
    q = doc["query"]
    value = dict(sequence=doc["snapshot"]["sequence"], minimum=q["minimum"],
                 fromFile=q["fromFile"], limit=q["limit"], pushdown=q["pushdown"],
                 files=[dict(seq=f["seq"], values=f["values"].copy()) for f in doc["files"]],
                 deletes=[dict(seq=d["seq"], targets=deepcopy(d["targets"])) for d in doc["deletes"]],
                 tasks=[dict(file=p["file"], deletes=p["deletes"].copy()) for p in doc["tasks"]],
                 loaded=deepcopy(doc["loaded"]))
    for key in ("scan", "page", "duck", "duckPage"):
        value[key] = [dict(file=i, pos=j, amount=a) for i, j, a in doc[key]]
    return value


def reconstruct(value: dict) -> dict:
    record = deepcopy(value)
    for f in record["files"]:
        f["values"] = [None if x is None else ("some", x) for x in f["values"]]
    for d in record["deletes"]:
        d["targets"] = [(None, i, j) for i, j in d["targets"]]
    record["loaded"] = [(None, i, j) for i, j in record["loaded"]]
    return record
