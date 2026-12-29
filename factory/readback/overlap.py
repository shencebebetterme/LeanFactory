"""Project a decoded overlap capture onto the data stored in Lean."""

from copy import deepcopy


def project(doc: dict) -> dict:
    data = deepcopy(doc)
    # Fixed schema markers are validated on input and absent from Recording.
    if data.pop("format") != "gloo-overlap-v1":
        raise ValueError("unexpected overlap format")
    for group in data["groups"]:
        version = group.pop("version")
        if type(version) is not int or version != 1:
            raise ValueError("unexpected collective version")
        for rank in group["ranks"]:
            for event in rank["events"]:
                if "root" in event and (type(event["root"]) is not int or event["root"] < 0):
                    raise ValueError("an explicit broadcast root must be a natural number")
                event.setdefault("send", [])
                event.setdefault("recv", [])
                event.setdefault("root", None)
    return data


def reconstruct(value: dict) -> dict:
    """Build a closed Recording literal from the independent projection."""
    operations = {
        "all_reduce": "allReduce", "all_gather": "allGather",
        "reduce_scatter": "reduceScatter", "all_to_all": "allToAll",
        "broadcast": "broadcast", "send_recv": "sendRecv",
    }

    def event(e):
        if e["dtype"] not in ("int32", "int64"):
            raise ValueError("unknown collective dtype")
        return dict(op=(operations[e["op"]],), dtype=(e["dtype"],),
                    input=e["input"].copy(), output=e["output"].copy(),
                    send=e["send"].copy(), recv=e["recv"].copy(),
                    root=None if e["root"] is None else ("some", e["root"]))

    def group(g):
        ranks = [dict(rank=r["rank"], events=[event(e) for e in r["events"]]) for r in g["ranks"]]
        return dict(group=g["group"].copy(), ranks=ranks)

    def step(row):
        kind, gid, index, *extra = row
        if kind not in ("sync", "submit", "wait", "timeout", "retry") or len(extra) != int(kind == "timeout"):
            raise ValueError("invalid host step")
        return (None, (kind, *extra), (None, gid, index))

    return dict(groups=[group(g) for g in value["groups"]],
                streams=[[step(row) for row in stream] for stream in value["streams"]])
