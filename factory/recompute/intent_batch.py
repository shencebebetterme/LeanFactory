"""Join local EVM delivery calldata to payouts and replay the two prefunded pool ledgers.

Assume complete, ordered logs and exact token movements. Isolation is a local policy.
"""

from collections import Counter

from .common import Record, require, same


def _site(s):
    return tuple(int(s[k]) for k in ("chainId", "call", "logIndex"))


def _domain(row):
    return int(row["source"]["chainId"]), int(row["source"]["escrow"], 16)


def _ledger(record):
    balances, orders = Counter(), {}
    for entry in record.raw["orders"]:
        pool, order = _domain(entry), entry["order"]
        balances[pool] += int(order["cap"])
        orders[(*pool, int(order["id"]))] = (int(order["beneficiary"], 16), int(order["units"]),
                                             int(entry["recipient"], 16))
    for entry in record.raw["orders"]:
        require(balances[_domain(entry)] == int(entry["opening"]), "opening balance")

    delivered, claims = {}, Counter()
    foreign, credits, stale = [], [], []
    for j, row in enumerate(record.raw["rows"]):
        t = row["transfer"]
        chain, amount = int(t["chainId"]), int(t["amount"])
        receiver = chain, int(t["to"], 16)
        if row["event"] == "fill":
            # Read the six words directly, before looking at any payment claim.
            raw = bytes.fromhex(row["call"]["data"][2:])
            require(len(raw) == 196 and raw[:4].hex() == "3c6bda31", "delivery calldata")
            words = tuple(int.from_bytes(raw[k:k + 32], "big") for k in range(4, 196, 32))
            args = record.view["rows"][j]["call"]["arguments"]
            require(same(list(map(str, words)), args), "delivery words")
            require(words[:3] == (*_domain(row), int(row["orderId"])), "delivery domain")
            require(words[3:] == orders[words[:3]] and words[3:5] == (receiver[1], amount), "fill terms")
            site = _site(row["site"])
            require(site not in delivered, "duplicate delivery site")
            delivered[site] = words
            continue

        sender = chain, int(t["from"], 16)
        require(sender == _domain(row) and t["token"] == "0x" + "22" * 20, "source token movement")
        if row["event"] == "pay":
            ref = _site(row["claim"])
            require(ref in delivered, "missing prior delivery")
            claims[ref] += 1
            words = delivered[ref]
            require((words[2], words[5]) == (int(row["orderId"]), receiver[1]), "order ID or payee")
            if words[:2] != sender:
                foreign.append(j)
        balances[sender] -= amount
        if receiver in balances:
            credits.append(dict(row=j, priorBalance=balances[receiver], amount=amount))
            balances[receiver] += amount
        observed = int(row["remaining"])
        if observed != balances[sender]:
            stale.append(dict(row=j, observed=observed, computed=balances[sender]))

    repeated = [ref[1] for ref, n in claims.items() if n > 1]
    complete = claims == Counter(delivered.keys())
    return foreign, credits, stale, repeated, complete, sorted(balances.values())


def evaluate(records: list[Record]) -> dict:
    result, matched = {}, []
    for record in records:
        i = record.index
        foreign, credits, stale, repeated, complete, final = _ledger(record)
        require(foreign == {3: [5], 4: [4, 5]}.get(i, []), "foreign payment rows")
        require(complete == (i != 3) and repeated == ([6] if i == 3 else []), "receipt assignments")
        readings = [(s["row"], s["observed"], s["computed"]) for s in stale]
        require(readings == {5: [(4, 110, 9)], 6: [(3, 0, 64)]}.get(i, []), "pool balance observation")
        credit_row = {6: 2, 7: 2, 8: 3, 9: 4}.get(i)
        movements = [(c["row"], c["amount"]) for c in credits]
        require(movements == ([] if credit_row is None else [(credit_row, 64)]), "pool isolation")
        require(final == ([0, 64] if credits else [0, 0]), "pool closing balances")
        conflict = bool(foreign or credits or stale or not complete)
        require(int(conflict) == record.status, "batch outcome")
        if not conflict:
            matched.append(i)
        if foreign:
            result[f"record{i}"] = dict(foreignRows=foreign, usedEachOnce=complete, repeatedCalls=repeated)
        elif credits or stale:
            result[f"record{i}"] = dict(credits=credits, staleReadings=stale, closingBalances=final)
        if i == 8:
            late = record.raw["rows"][credits[0]["row"]]["transfer"]
        if i == 10:
            transfer = record.raw["rows"][2]["transfer"]
            require(same(late, transfer), "cross-chain control transfer")
            registered = [int(e["source"]["chainId"]) for e in record.raw["orders"]
                          if e["source"]["escrow"] == transfer["to"]]
            require(registered == [137], "cross-chain pool registration")
            result["record10"] = dict(registeredChains=registered, closingBalances=final)
    return dict(matchingRecords=matched, **result)
