"""Compare calldata, events, counters and refreshed waits on the archived Anvil branches.

Assume the recorded branch choice and complete observations of the dedicated
single-log contract. This calculation does not establish chain finality.
"""

from .common import Record, require


def _credits(state):
    return {item["item"]: item["units"] for item in state["credits"]}


def _branch(record, label):
    anchor = record.view["anchor"]
    balances = _credits(anchor["state"])
    nonce = anchor["state"]["nonce"]
    parent = anchor["hash"]
    slots = []
    for raw, block in zip(record.raw[label], record.view[label], strict=True):
        require(block["parentHash"] == parent, "branch linkage")
        parent = block["hash"]
        rows = zip(raw["rows"], block["rows"], block["transactions"], strict=True)
        for index, (source, row, txid) in enumerate(rows):
            tx, receipt = row["transaction"], row["receipt"]
            require(tx["hash"] == txid and tx["nonce"] == nonce, "nonce or transaction hash")
            nonce += 1
            position = dict(blockHash=parent, blockNumber=block["number"],
                            transactionIndex=index, transactionHash=txid)
            event, = receipt["logs"]
            require(all(obj[k] == v for obj in (receipt, event) for k, v in position.items()),
                    "receipt or log location")
            require(receipt["status"] == 1 and not event["removed"], "unsuccessful delivery")
            require(tx["from"] == receipt["from"] == event["topics"][1] == record.view["from"]
                    and tx["to"] == receipt["to"] == event["address"] == record.view["to"],
                    "delivery participants")

            # Decode raw calldata separately from the emitted item and units.
            data = bytes.fromhex(source["transaction"]["input"][2:])
            require(len(data) == 68 and data[:4].hex() == "7b8ac66b", "delivery ABI")
            call = int.from_bytes(data[4:36], "big"), int.from_bytes(data[36:], "big")
            require(call == (event["topics"][2], event["data"]), "calldata and log disagree")
            balances[call[0]] += call[1]
            slots.append((position, call))
        state = block["state"]
        require(_credits(state) == balances, "wrong per-item credit at block boundary")
        require(state["total"] == sum(balances.values()) and state["nonce"] == nonce, "block total or nonce")
    return slots, balances


def _waits(view, old, live):
    head = view["adopted"][-1]["number"]
    depths = []
    for prior, current, query, wait in zip(old, live, view["probes"], view["waits"], strict=True):
        prev, now = prior[0], current[0]
        txid = prev["transactionHash"]
        require(query == dict(hash=txid, result=None) and wait["requested"] == txid, "rollback lookup")
        require(prev["blockHash"] != now["blockHash"] and wait["resolved"] == now
                and wait["status"] == "success", "refreshed receipt")
        cached, fresh = (head - p["blockNumber"] + 1 for p in (prev, now))
        require(wait["cachedDepth"] == cached, "wrong cached depth")
        require(wait["depth"] == fresh >= view["minimum"], "wrong fresh depth")
        changed = txid != now["transactionHash"]
        require(wait["lookup"] == (None if changed else now), "fresh hash lookup")
        reason = None if not changed else ("repriced" if prior[1] == current[1] else "replaced")
        require(wait["reason"] == reason, "replacement reason")
        depths.append(dict(cached=cached, fresh=fresh, reason=reason))
    return depths


def evaluate(records: list[Record]) -> dict:
    observations = []
    for record in records:
        view = record.view
        intent = [(int(c["item"], 16), int(c["units"], 16)) for c in record.raw["requests"]]
        require(view["anchor"] == view["rollback"], "rollback state")
        old, expected = _branch(record, "removed")
        live, actual = _branch(record, "adopted")
        require([call for _, call in old] == intent, "original wallet intent")
        depths = _waits(view, old, live)
        mismatch = [i for i, (planned, (_, got)) in enumerate(zip(intent, live, strict=True))
                    if planned != got]
        delta = [dict(item=k, units=actual[k] - v) for k, v in expected.items() if actual[k] != v]
        require(record.status == int(bool(mismatch)), "wallet decision")
        observations.append(dict(record=record.index, secondWait=depths[1], successful=len(live),
                                 mismatchedSlots=mismatch, creditDelta=delta,
                                 finalTotal=sum(actual.values())))
    redirected = [dict(item=8, units=3), dict(item=9, units=-3)]
    require([row["creditDelta"] for row in observations] == [[], [], redirected], "wallet allocation")
    require(all(row["finalTotal"] == 13 for row in observations), "delivery total")
    return dict(observations=observations)
