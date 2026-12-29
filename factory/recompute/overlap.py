"""Count completion orders for recorded Gloo payloads and host streams.

Sequential ranks, independent buffers and nonblocking submissions are assumed.
Allowing a timeout to return early makes no prediction about real elapsed time.
"""

from functools import cache

from .common import Record, require, same


def _payloads(record):
    require(same(record.raw["streams"], record.view["streams"]), "host stream readback")
    for group, view in zip(record.raw["groups"], record.view["groups"], strict=True):
        ranks = group["ranks"]
        require([r["rank"] for r in ranks] == group["group"] == view["group"], "participant order")
        gather, reduce = zip(*(r["events"] for r in ranks), strict=True)
        joined = [x for event in gather for x in event["input"]]
        totals = [sum(column) for column in zip(*(e["input"] for e in reduce), strict=True)]
        for rank, typed in zip(ranks, view["ranks"], strict=True):
            events = [dict(e, send=[], recv=[], root=None) for e in rank["events"]]
            require(same(dict(rank=rank["rank"], events=events), typed), "group readback")
        for events, op, dtype, result in ((gather, "all_gather", "int32", joined),
                                          (reduce, "all_reduce", "int64", totals)):
            require(all((e["op"], e["dtype"], e["output"]) == (op, dtype, result) for e in events),
                    f"{op} payload")


def _orders(before):
    """Count linear extensions by their first completion, sharing identical remaining sets."""
    @cache
    def count(left):
        if not left:
            return 1
        return sum(count(left - {call}) for call in left if before[call].isdisjoint(left))

    return count(frozenset(before))


def _schedule(doc):
    hard = {(g, i): set() for g in range(len(doc["groups"])) for i in range(2)}
    relaxed = {key: set() for key in hard}
    handles = fifo = True
    for rank, stream in enumerate(doc["streams"]):
        groups = [g for g, group in enumerate(doc["groups"]) if rank in group["group"]]
        history = {(g, i): [] for g in groups for i in range(2)}
        posts = {(g, i): j for j, (op, g, i, *_) in enumerate(stream) if op in ("sync", "submit")}
        require(posts.keys() == history.keys(), "missing collective post")
        fifo &= all(posts[g, 0] < posts[g, 1] for g in groups)
        for j, (op, g, i, *extra) in enumerate(stream):
            history[g, i].append(op)
            if op == "timeout":
                require(len(extra) == 1 and extra[0] > 0, "timeout duration")
            # Every successful wait precedes completion of any call posted later on this rank.
            for call, posted in posts.items():
                if posted > j and op != "submit":
                    hard[call].add((g, i))
                    if op != "timeout":
                        relaxed[call].add((g, i))
        handles &= all(h in (["sync"], ["submit", "wait"], ["submit", "timeout", "retry"])
                       for h in history.values())
    return _orders(hard), _orders(relaxed), handles, fifo


def evaluate(records: list[Record]) -> dict:
    strict, relaxed, bad_handles, bad_fifo = [], [], [], []
    for record in records:
        _payloads(record)
        hard, soft, handles, fifo = _schedule(record.raw)
        strict.append(hard)
        relaxed.append(soft)
        if not handles:
            bad_handles.append(record.index)
        if not fifo:
            bad_fifo.append(record.index)
        require(record.status == int(not (handles and fifo and hard)),
                "strict completion verdict" if handles and fifo else "local protocol verdict")
    require(strict == [1, 6, 0, 1, 1, 720, 1, 0, 0, 720, 720], "strict order counts")
    require(relaxed == [1, 6, 1, 1, 1, 720, 3, 0, 0, 720, 720], "timeout order counts")
    require(bad_handles == [10] and bad_fifo == [11], "local fault attribution")
    good, cycle, relay = (records[i].raw for i in (0, 2, 6))
    require(good["groups"] == cycle["groups"] == relay["groups"], "R1/R3/R7 group observations")
    require(cycle["streams"][0] == relay["streams"][0]
            and ["timeout", 0, 1, 150] in cycle["streams"][0], "R3/R7 timeout")
    return dict(strictOrders=strict, timeoutAllowedOrders=relaxed, handleFaults=bad_handles,
                fifoFaults=bad_fifo, timeoutMs=next(s[3] for s in cycle["streams"][0] if s[0] == "timeout"))
