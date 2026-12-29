"""Pair two closed custody rounds, then move one payment across the boundary."""
from copy import deepcopy
import json
from pathlib import Path


def _join(first, second):
    """Only token balances carry over from a fully settled round."""
    doc = deepcopy(first)
    end = doc["steps"][-1]["after"]
    tail = deepcopy(second["steps"])
    for key, start in second["initial"].items():
        if key.endswith(("Assets", "Shares")):
            shift = int(end[key]) - int(start)
            for step in tail:
                row = step["after"]
                row[key] = str(int(row[key]) + shift)
        elif end[key] != start:
            raise ValueError(f"unsettled round or altered supply at {key}")
    doc["steps"].extend(tail)
    return doc


def _advance(doc, boundary, slot):
    """Move an identical transfer, keeping the log multiset and all final readings."""
    moved = deepcopy(doc)
    steps = moved["steps"]
    pulls = [i for i, step in enumerate(steps)
             if step["action"]["op"] == "refund" and int(step["call"]["returnData"], 16)]
    early = [i for i in pulls if i < boundary][slot]
    late = [i for i in pulls if i >= boundary][slot]
    transfer = steps[late]["call"]["logs"].pop(0)
    logs = steps[early]["call"]["logs"]
    if transfer != logs[0]:
        raise ValueError("the two payouts must match in asset, accounts and amount")
    logs.insert(0, transfer)
    amount = int(transfer["data"], 16)
    for step in steps[early:late]:
        row = step["after"]
        row["escrowAssets"] = str(int(row["escrowAssets"]) - amount)
        row["receiverAssets"] = str(int(row["receiverAssets"]) + amount)
    return moved, amount


def _expected(doc):
    """A later cancellation cannot authorize an earlier excess payout."""
    approved = 0
    for step in doc["steps"]:
        action = step["action"]
        if step["success"] and action["op"] == "settle":
            approved += int(action["cancelled"])
        if int(step["after"]["receiverAssets"]) > approved:
            return 1
    return 0


def cases(root: Path):
    examples = root / "examples"
    normal = json.loads((examples / "custody.evm.json").read_bytes())
    late = json.loads((examples / "custody-late-fill.evm.json").read_bytes())
    for tag, first, second, slot in (
        ("normal-twice", normal, normal, 0),
        ("late-twice", late, late, 0),
        ("normal-then-late", normal, late, 1),
        ("late-then-normal", late, normal, 2),
    ):
        doc = _join(first, second)
        moved, amount = _advance(doc, len(first["steps"]), slot)
        total = doc["steps"][-1]["after"]["receiverAssets"]
        reason = f"Refunds total {total} assets and never exceed approved cancellations."
        yield tag, _expected(doc), reason, doc
        reason = f"Paying {amount} assets a round early exceeds approval but leaves the final refund total at {total}."
        yield tag + "-advanced", _expected(moved), reason, moved
