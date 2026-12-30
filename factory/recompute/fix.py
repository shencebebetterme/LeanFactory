"""Recompute active executions by subtracting referenced IDs at every FIX prefix."""
from .common import require, same


def surviving(reports):
    retired = {r["ref"] for r in reports if r["kind"] in ("correct", "bust")}
    return {r["exec"]: [r["last"], r["price"]] for r in reports
            if r["kind"] in ("trade", "correct") and r["exec"] not in retired}


def amounts(lots):
    return [sum(q for q, _ in lots.values()), sum(q * p for q, p in lots.values())]


def inspect(record):
    t = record.view
    require(record.raw["schema"] == "fix44-lots-v1", "unexpected record schema")
    order = t["order"]
    require(min(order.values()) > 0 and t["frames"], "empty order")
    originals, reports, refs, replays, misses = {}, [], [], [], []
    totals = []
    for index, frame in enumerate(t["frames"]):
        w = frame["wire"]
        seq, r = w["seq"], w["report"]
        eid, kind, ref = r["exec"], r["kind"], r["ref"]
        if w["original"] is not None:
            first = originals.get(seq)
            require(first and first["sent"] == w["original"] <= w["sent"]
                    and same(first["report"], r), "PossDup payload")
            require(frame["callback"] is None, "PossDup callback redelivered")
            replays.append(seq)
        else:
            require(seq == len(reports) + 2 and frame["callback"] == eid, "session sequence")
            require(eid > 0 and r["order"] > 0 and r["total"] == order["quantity"]
                    and all(order[k] == r[k] for k in ("client", "account"))
                    and all(p["exec"] != eid and p["order"] == r["order"] for p in reports),
                    "order or execution identity")
            require((kind == "ack") == (not reports), "initial acknowledgement")
            if kind in ("correct", "bust"):
                require(ref in surviving(reports), "already retired reference")
                refs.append([eid, ref])
            else:
                require(not ref, "unexpected reference")
            if kind in ("trade", "correct"):
                require(min(r["last"], r["price"]) > 0, "nonpositive fill")
            else:
                require(r["last"] == r["price"] == 0, "unexpected fill")
            originals[seq] = w
            reports.append(r)
        require(frame["target"] == len(originals) + 2, "wrong expected target")
        active = surviving(reports)
        qty, amount = amounts(active)
        leaves = order["quantity"] - qty
        latest = reports[-1]
        require(latest["cum"] == qty and latest["leaves"] == leaves >= 0
                and latest["status"] == (0 if not qty else 1 if leaves else 2), "state transition")
        require(latest["avg"] * qty == amount and (qty or not latest["avg"]), "weighted price")
        observed = {l["exec"]: [l["quantity"], l["price"]] for l in frame["book"]}
        require(len(observed) == len(frame["book"]), "repeated live ExecID")
        require(amounts(observed) == [qty, amount], "quantity or gross value mismatch")
        totals.append([qty, amount])
        if active != observed:
            missing = sorted(active.keys() - observed.keys())
            stale = sorted(observed.keys() - active.keys())
            require(len(missing) == len(stale) == 1 and active[missing[0]] == observed[stale[0]]
                    and all(active[k] == observed[k] for k in active.keys() & observed.keys()),
                    "unexpected change to booking economics")
            misses.append(dict(index=index, missing=missing[0], stale=stale[0]))
    require(bool(misses) == bool(record.status), "booking identity verdict")
    return dict(originals=len(reports), resends=replays, retirements=refs,
                prefixQuantityAndValue=totals, differences=misses, finalIDs=sorted(observed))


def evaluate(records):
    require([r.status for r in records] == [0, 0, 1], "expected two valid runs and a booking fault")
    good, alternate, bad = runs = [inspect(r) for r in records]
    require(alternate["resends"] and any(ref in {i for i, _ in alternate["retirements"][:n]}
            for n, (_, ref) in enumerate(alternate["retirements"])), "missing correction chain")

    def delivery(t):
        return [t["order"], [[f["wire"], f["target"], f["callback"]] for f in t["frames"]]]

    require(same(delivery(records[0].view), delivery(records[2].view)), "different FIX deliveries")
    require(good["prefixQuantityAndValue"] == bad["prefixQuantityAndValue"], "changed totals")
    first = bad["differences"][0]
    fault = records[2].view["frames"][first["index"]]["wire"]
    require(fault["report"]["kind"] == "correct" and fault["report"]["ref"] == first["stale"],
            "not a misapplied correction")
    return dict(runs=runs, identicalDelivery=True, equalAllPrefixTotals=True,
                firstFaultSeq=fault["seq"], firstFaultExec=fault["report"]["exec"])
