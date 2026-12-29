"""Trace actual borrowed handles separately from the requested NumPy copy.

This calculation trusts complete serial events and whole-buffer identities.
It neither accesses native storage nor infers when the allocator freed it.
"""

from .common import Record, require, same


def _handoff(session):
    events = session["events"]
    require(session["dtype"] == "uint16" and events[0] == ["adopt", True], "missing CPU adoption")
    shells = [e for e in events if e[0] == "destroy"]
    require(shells == [["destroy", "used_dltensor_versioned"]], "wrong consumed shell")
    require(events.count(["release"]) == 1, "need exactly one callback")
    callback = events.index(["release"])
    live, issued = {0: 0}, {0}
    drops, reads, shared = [], [], []
    for j, (op, *args) in enumerate(events):
        if op not in ("copy", "alias", "read", "drop"):
            continue
        handle, storage = args[0]
        require(live.get(handle) == storage, "nonlive handle or changed storage identity")
        if op in ("copy", "alias"):
            child, actual = args[1]
            require(child not in issued, "reused handle")
            if op == "alias":
                require(actual == storage, "view detached from its parent")
            elif actual == storage:
                shared.append(dict(event=j, parent=handle, child=child, storage=storage))
            else:
                require(actual == child, "unexpected copy label")
            # Even for a wrong copy, follow the observed storage through its descendants.
            live[child] = actual
            issued.add(child)
        elif op == "read":
            require(same(args[1], session["words"]), "changed read payload")
            reads.append((j, handle, storage))
        elif live.pop(handle) == 0:
            drops.append(j)
    require(not live and drops, "missing borrowed drop")
    require(callback == max(drops) + 1, "callback does not follow final borrowed drop")
    require(all(s != 0 or j < callback for j, _, s in reads), "borrowed read after callback")
    return callback, reads, shared


def evaluate(records: list[Record]) -> dict:
    callbacks, read_counts, after, violations = [], [], [], {}
    outputs, replay = [], []
    for record in records:
        first, unused, refused = record.raw["sessions"]
        cleanup = [["destroy", "dltensor_versioned"], ["release"]]
        require(unused["events"] == cleanup, "wrong cleanup of discarded shell")
        require(refused["dtype"] == "bfloat16" and refused["events"] == [["refused"], *cleanup],
                "wrong cleanup after refused import")
        callback, reads, shared = _handoff(first)
        callbacks.append(callback)
        outputs.append([(e[1][0], e[2]) for e in first["events"] if e[0] == "read"])
        read_counts.append(sum(len(words) for _, words in outputs[-1]))
        after.append(sum(j > callback for j, _, _ in reads))
        if shared:
            violations[f"r{record.index}"] = shared
        require(int(bool(shared)) == record.status, "copy separation disagrees with verdict")
        if record.index == 3:
            # Insert a release before R3's event at the position observed in R1.
            replay = [h for j, h, s in reads if j >= callbacks[0] and s == 0]

    require(outputs[0] == outputs[1] == outputs[2] and read_counts == [16] * 3, "read traces differ")
    require(callbacks == [8, 7, 13] and after == [2, 2, 0], "unexpected handoff timeline")
    require(replay == [2, 3], "unexpected borrowed handles after moving callback")
    return dict(firstSessionCallbacks=callbacks, sampledWords=read_counts, readsAfterCallback=after,
                copiesSharingStorage=violations, r3BorrowedReadsIfReleasedAtR1=replay)
