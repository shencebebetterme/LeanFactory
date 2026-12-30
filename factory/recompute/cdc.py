"""Reconstruct both possible sink policies from the same logical publication."""
from .common import Record, require, same


def _rows(table):
    return [[tenant, sku, units] for (tenant, sku), units in sorted(table.items())]


def _unpack(cut):
    return [[*divmod(c["id"], 1 << 16), c["units"]] for c in cut["rows"]]


def _source(raw):
    """Replay the decoded before/after images with composite SQL identities."""
    active = {(a, b): n for a, b, n in raw["initial"]}
    require(same(raw["initial"], _rows(active)), "CDC initial table")
    states = [_rows(active)]
    moved, reused = [], []
    for commit in raw["commits"]:
        deleted = set()
        require(commit["changes"], "empty CDC commit")
        for change in commit["changes"]:
            old, new = change["old"], change["new"]
            require(old is not None or new is not None, "empty CDC change")
            if old is not None:
                k = tuple(old[:2])
                require(active.pop(k, None) == old[2], "CDC source before image")
                if new is None:
                    deleted.add(k)
                elif old[:2] != new[:2]:
                    moved.append([old[:2], new[:2]])
            if new is not None:
                k = tuple(new[:2])
                require(k not in active and new[1] < 65536, "CDC key collision")
                if old is None and k in deleted:
                    reused.append(new[:2])
                active[k] = new[2]
        states.append(_rows(active))
        require(same(commit["source"], states[-1]), "CDC source commit does not match replay")
    return states, moved, reused


def _merge(table, changes):
    """Apply physical DELETE and UPSERT operations. Count only rows actually touched."""
    writes = 1  # UPDATE of the checkpoint, including a no-change greatest() update
    for change in changes:
        old, new = change["old"], change["new"]
        if old is not None and (new is None or new[:2] != old[:2]):
            writes += int(table.pop(tuple(old[:2]), None) is not None)
        if new is not None:
            table[tuple(new[:2])] = new[2]
            writes += 1
    return writes


def _reconcile(record: Record, states):
    # Infer the consumer from its effects. No policy flag is stored in the trace.
    stream, view = record.raw["commits"], record.view
    first = view["bootstrap"]
    require(first["cursor"] == 0 and same(_unpack(first), states[0]), "CDC bootstrap")
    candidates = {kind: {(a, b): n for a, b, n in states[0]} for kind in ("guarded", "blind")}
    ack = high = 0
    arrivals, writes, mismatches, retries, acknowledgements = [], [], [], [], []
    for s in view["sessions"]:
        require(ack == s["start"] and s["deliveries"], "CDC session start")
        for order, d in enumerate(s["deliveries"], 1):
            incoming = d["commit"]
            require(incoming == ack + order and incoming <= len(stream), "CDC slot sequence")
            duplicate = incoming <= high
            high = max(high, incoming)
            arrivals.append(incoming)
            writes.append(d["writes"])
            if duplicate and d["writes"]:
                retries.append(len(arrivals))
            require(d["cut"]["cursor"] == high, "CDC checkpoint differs from highest delivery")
            actual = _unpack(d["cut"])
            for kind, table in list(candidates.items()):
                count = (0 if duplicate and kind == "guarded"
                         else _merge(table, stream[incoming-1]["changes"]))
                if count != d["writes"]:
                    del candidates[kind]
            require(candidates, "CDC trigger delta inconsistent with sink writes")
            candidates = {kind: t for kind, t in candidates.items() if same(actual, _rows(t))}
            require(candidates, "CDC keyed rows inconsistent with delivery and trigger count")
            if not same(actual, states[high]):
                truth = states[high]
                require([r[:2] for r in actual] == [r[:2] for r in truth], "CDC key set changed")
                total = sum(row[2] for row in truth)
                require(total == sum(row[2] for row in actual), "CDC quantity drift")
                changed = [[a, b, x, observed[2]] for (a, b, x), observed in zip(truth, actual, strict=True)
                           if x != observed[2]]
                mismatches.append(dict(delivery=len(arrivals), sourceRank=high, rowCount=len(truth),
                                       total=total, tenantSkuExpectedActual=changed))
        require(ack <= s["confirmed"] <= arrivals[-1], "CDC acknowledgement outside session")
        ack = s["confirmed"]
        acknowledgements.append(ack)
    require(ack == high == len(stream), "CDC incomplete publication")
    require(len(candidates) == 1, "CDC consumer behavior ambiguous")
    require(same(_rows(next(iter(candidates.values()))), states[-1]), "CDC terminal state")
    require(record.status == int(bool(mismatches or retries)), "CDC acceptance differs from cuts")
    return dict(policy=next(iter(candidates)), delivered=arrivals, confirmed=acknowledgements,
                triggerWrites=writes, duplicateWritesAt=retries, divergent=mismatches)


def evaluate(records: list[Record]) -> dict:
    first, alternate, fault = records
    states, moved, reused = _source(first.raw)
    for r in (alternate, fault):
        require(all(same(r.raw[k], first.raw[k]) for k in ("initial", "commits")),
                "different CDC publications")
    require(moved == [[[1, 11], [2, 17]]] and reused == [[2, 7]], "CDC move and reinsert")
    runs = [_reconcile(r, states) for r in records]
    good, other, bad = runs
    require(good["delivered"] == bad["delivered"] == [1, 2, 1, 2, 3] and
            other["delivered"] == [1, 2, 3, 2, 3], "CDC reconnect coverage")
    require([r["policy"] for r in runs] == ["guarded", "guarded", "blind"], "CDC policy inference")
    require(bad["duplicateWritesAt"] == [3, 4] and len(bad["divergent"]) == 1,
            "CDC duplicate write or cut coverage")
    drift = bad["divergent"][0]
    require(drift["delivery"] == 3 and drift["total"] == 105 and
            drift["tenantSkuExpectedActual"] == [[1, 7, 30, 50], [2, 7, 70, 50]],
            "CDC same-total tenant divergence")
    return dict(keyMoves=moved, reinserted=reused, commonFinalRows=states[-1], runs=runs)
