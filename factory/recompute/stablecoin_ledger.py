"""Independently rebuild each branch and compare ledger deltas as signed multisets."""
from collections import Counter

from .common import require


def key(k):
    return k["chainId"], k["token"], k["blockHash"], k["txHash"], k["logIndex"]


def replay(t):
    policy = t["policy"]
    orders = {o["id"]: o for o in policy["orders"]}
    available, seen, mismatches, qualified = {}, set(), [], []
    booked = Counter()
    for i, frame in enumerate(t["frames"]):
        chain, height = policy["anchorHash"], policy["anchorHeight"]
        balances, current, refunds = Counter(), {}, Counter()
        for block in frame["blocks"]:
            require(block["parent"] == chain and block["height"] == height + 1, "branch link")
            chain, height = block["hash"], block["height"]
            depth = frame["blocks"][-1]["height"] - height + 1
            for e in block["transfers"]:
                ident = key(e["key"])
                require(ident[:3] == (policy["chainId"], policy["token"], chain), "receipt identity")
                seen.add(ident)
                route = (e["sender"], e["recipient"])
                oid, = [k for k, o in orders.items() if {o["payer"], o["deposit"]} == set(route)]
                o = orders[oid]
                deposit = o["deposit"] == route[1]
                if deposit:
                    require(e["units"] == o["due"] and balances[oid] == 0, "order amount")
                else:
                    refunds[oid] += e["units"]
                    require(0 < refunds[oid] <= o["refundCap"] and balances[oid] >= e["units"], "refund")
                delta = e["units"] if deposit else -e["units"]
                balances[oid] += delta
                if depth >= policy["confirmations"]:
                    require(ident not in current, "duplicate transfer")
                    current[ident] = (oid, delta)

        require([balances[o] for o in orders] == frame["wallet"], "wallet observation")
        require(all(key(n) in seen for n in frame["notices"]), "unknown notification")
        qualified.append(len(current))
        changes = [(k, *current[k]) for k in current.keys() - available.keys()]
        changes.extend((k, available[k][0], -available[k][1]) for k in available.keys() - current.keys())
        journal = [(key(r["key"]), r["orderId"], r["delta"]) for r in frame["batch"]]
        missing = Counter(changes) - Counter(journal)
        if missing or len(changes) != len(journal):
            mismatches.append(dict(frame=i, missing=sum(missing.values())))
        for _, oid, amount in journal:
            booked[oid] += amount
        require([booked[oid] for oid in orders] == frame["posted"], "posted balance")
        available = current
    return dict(qualified=qualified, changedBatches=mismatches, final=[booked[o] for o in orders])


def evaluate(records):
    runs = [replay(r.view) for r in records]
    for r, run in zip(records, runs, strict=True):
        require(bool(run["changedBatches"]) == bool(r.status), "ledger verdict")
    return dict(runs=runs)
