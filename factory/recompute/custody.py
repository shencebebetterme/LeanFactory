"""Compare packed approvals, vault returns and token refunds at every recorded prefix.

Trust the local deployment roles, authorized callbacks and complete captured logs.
This replays the accounting of the recorded data without executing the contracts.
"""

from collections import Counter

from .common import Record, require, same


ASSET = "0x8f7a45ebde059392e46a46dcc14ab24681a961ea"
VAULT = "0xe52dd5d8bab96cacde411df0f1fc4d5075eb563c"
APPROVAL = (
    "0xe60d0cd4e01ab7d1e0cf1917bddb6779ca8db0fb23138e3b7a4bab6a727b9661",
    "0x" + "00" * 12 + "22" * 20, "0x" + "00" * 32,
)
PAYMENT = (
    "0xddf252ad1be2c89b69c2b068fc378daa952ba7f163c4a11628f55a4df523b3ef",
    "0x" + "00" * 12 + "39c2540cc64c8562269200ee459dc2853aab9d87", "0x" + "00" * 12 + "33" * 20,
)


def _approval(action, data):
    require(data[:10] == "0x702cab54", "callback selector")
    args = bytes.fromhex(data[10:])
    start = int.from_bytes(args[96:128], "big")
    length = int.from_bytes(args[start:start + 32], "big")
    body = args[start + 32:start + 32 + length]
    require(length == len(body) == 81 and body[:33] == b"\x04" + b"\x22" * 20 + bytes(12),
            "callback framing")
    amounts = [int.from_bytes(body[j:j + 16], "big") for j in (33, 49, 65)]
    fill = int(action["filled"])
    require(amounts == [fill, 2 * fill, int(action["cancelled"])], "callback amounts disagree with action")
    return amounts[2]


def _history(record):
    paid = approved = returned = 0
    first = None
    logs = Counter()
    previous = record.view["initial"]
    for n, step in enumerate(record.view["steps"], 1):
        call, after = step["call"], step["after"]
        action = record.raw["steps"][n - 1]["action"]
        amount = 0
        if not step["success"]:
            require(not call["logs"] and same(previous, after) and int(call["returnData"], 16) != 0,
                    "rollback mismatch")
        elif action["op"] == "settle":
            amount = _approval(action, call["data"])
        elif action["op"] == "refund":
            returned += int(call["returnData"], 16)
        logged = 0
        for event in call["logs"]:
            emitter, topics = event["address"], tuple(event["topics"])
            logs[emitter, topics, event["data"]] += 1
            if emitter == ASSET and topics == PAYMENT:
                paid += int(event["data"], 16)
            if emitter == VAULT and topics == APPROVAL:
                logged += int(event["data"], 16)
        require(amount == logged, "cancellation event disagrees with callback")
        approved += amount
        require(returned + int(after["refund"]) == approved, "vault refund liability")
        require(paid == int(after["receiverAssets"]), "receiver balance disagrees with transfers")
        require(int(after["ownerAssets"]) + int(after["escrowAssets"]) + paid == int(after["assetSupply"]),
                "asset supply mismatch")
        require(int(after["escrowShares"]) + int(after["receiverShares"]) == int(after["shareSupply"]),
                "share supply mismatch")
        if paid > approved and first is None:
            first = dict(record=record.index, prefix=n, approved=approved, returned=returned, paid=paid)
        previous = after
    return logs, previous, paid, first


def evaluate(records: list[Record]) -> dict:
    first_excesses, refunds = [], []
    pairs = 0
    reference = None
    for r in records:
        logs, end, paid, first = _history(r)
        require(r.status == int(first is not None), f"R{r.index} refund verdict")
        refunds.append(paid)
        if first is not None:
            require(first["approved"] == first["returned"], "unexpected vault return at first excess")
            first_excesses.append(first)
        if r.original:
            continue
        if reference is None:
            reference = logs, end
        else:
            require(reference[0] == logs and same(reference[1], end), "derived pair terminal mismatch")
            pairs += 1
            reference = None
    observed = [(f["record"], f["prefix"], f["paid"], f["approved"]) for f in first_excesses]
    require(observed == [(3, 8, 40, 20), (5, 8, 40, 20), (7, 8, 24, 12),
                         (9, 14, 100, 60), (11, 20, 60, 56)], "first excesses")
    require(pairs == 4 and refunds[7] == 120, "derived round count or R8 total")
    return dict(firstExcesses=first_excesses, finalRefunds=refunds, equalLogAndBalancePairs=pairs)
