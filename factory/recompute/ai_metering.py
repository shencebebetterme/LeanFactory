"""Reprice the statement and bill only acknowledged deliveries in integer nanodollars."""
from .common import require


def price(rate, usage):
    p, c, out = (usage[k] for k in ("prompt", "cached", "completion"))
    require(c <= p and p + out == usage["total"], "token split")
    return p * rate["input"] + out * rate["output"] - c * (rate["input"] - rate["cached"])


def replay(t):
    attempts = {a["id"]: a for a in t["attempts"]}
    costs = {}
    for row in t["statement"]:
        aid = row["attempt"]
        require(aid in attempts and aid not in costs, "unknown or reused attempt")
        observed = attempts[aid]["usage"]
        require(observed is None or observed == row["usage"], "stream/statement usage")
        costs[aid] = price(t["provider"], row["usage"])
        require(costs[aid] == row["amount"], "provider amount")
    require(len(t["attempts"]) == len(attempts), "reused attempt")
    pending = sorted(attempts.keys() - costs.keys())
    delivered, billed = {}, {}
    for a in attempts.values():
        if a["delivered"]:
            key = (a["tenant"], a["request"])
            require(a["stop"] and a["usage"] and key not in delivered, "duplicate or incomplete delivery")
            delivered[key] = a["id"], price(t["retail"], a["usage"])
    for c in t["ledger"]:
        billed[c["tenant"], c["request"]] = c["attempt"], c["amount"]
    require(len(billed) == len(t["ledger"]) and billed.keys() == delivered.keys(), "ledger coverage")
    offenders = [dict(tenant=k[0], request=k[1], charged=billed[k][0], delivered=delivered[k][0],
                      delta=billed[k][1] - delivered[k][1]) for k in sorted(billed) if billed[k] != delivered[k]]
    return dict(observedCost=sum(costs.values()), pending=pending, billed=sum(c for _, c in billed.values()),
                expected=sum(c for _, c in delivered.values()), differences=offenders,
                observedUndeliveredCost=sum(costs[i] for i in costs if not attempts[i]["delivered"]))


def evaluate(records):
    stats = [replay(r.view) for r in records]
    for row, item in zip(records, stats, strict=True):
        require(item["billed"] == item["expected"], "invoice total")
        require(bool(item["differences"] or item["pending"]) == bool(row.status), "delivery verdict")
    require([r["pending"] for r in stats] == [[], [], [], [11]], "unreported attempt")
    require(stats[0]["billed"] == stats[3]["billed"] and not stats[3]["differences"] and
            stats[0]["observedCost"] - stats[3]["observedCost"] == stats[0]["observedUndeliveredCost"],
            "pending statement gap")
    return dict(runs=stats)
