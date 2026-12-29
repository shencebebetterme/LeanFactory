"""Rebuild selected logs from archived Ganache receipts and check slots before filtering.

Trust the branch and complete receipt contents. Neither consensus nor finality is tested.
"""

from copy import deepcopy
from itertools import zip_longest

from .common import Record, require, same


def _scan(record):
    query = record.view["query"]
    selected = []
    bad_slots = 0
    parent = None
    heights = range(query["fromBlock"], query["toBlock"] + 1)
    for height, block in zip(heights, record.raw["blocks"], strict=True):
        require(block["number"] == hex(height), "unexpected receipt height")
        require(parent is None or parent == block["parentHash"], "disconnected receipt window")
        parent, offset = block["hash"], 0
        require(len(block["receipts"]) == len(block["transactions"]), "receipt coverage mismatch")
        for slot, tx in enumerate(block["transactions"]):
            receipt = block["receipts"][slot]
            loc = dict(transactionHash=tx, transactionIndex=hex(slot),
                       blockHash=parent, blockNumber=hex(height))
            require(loc.items() <= receipt.items(), "receipt in wrong transaction slot")
            require(receipt["status"] == "0x1" or not receipt["logs"], "reverted receipt with logs")
            for log in receipt["logs"]:
                require(loc.items() <= log.items() and log["removed"] is False, "log outside its receipt")
                bad_slots += int(log["logIndex"], 16) != offset
                offset += 1
                if query["address"] is not None and log["address"] not in query["address"]:
                    continue
                if all(j < len(log["topics"]) and (c is None or log["topics"][j] in c)
                       for j, c in enumerate(query["topics"])):
                    selected.append(log)
    return selected, bad_slots


def evaluate(records: list[Record]) -> dict:
    slots, scans, size_matches = [], [], 0
    for r in records:
        selected, faults = _scan(r)
        observed = r.raw["observed"]
        errors = sum(a != b for a, b in zip_longest(selected, observed))
        slots.append(faults)
        scans.append(errors)
        size_matches += len(selected) == len(observed)
    require(slots == [0, 0, 3, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1], "block-global slot differences")
    require(scans == [0, 0, 3, 4, 2, 0, 2, 0, 1, 0, 1, 0, 0], "filtered scan differences")
    for r, a, b in zip(records, slots, scans, strict=True):
        require(r.status == int(bool(a or b)), "unexpected receipt decision")

    # Derive R12 and R13 from the unfiltered R3 receipts without borrowing any scan indices.
    doc = deepcopy(records[2].raw)
    first, second = doc["blocks"][0]["receipts"]
    local = [int(e["logIndex"], 16) for e in second["logs"]]
    logs = first["logs"] + second["logs"]
    for i, e in enumerate(logs):
        e["logIndex"] = hex(i)
    require(same(logs, doc["observed"]), "R3 differs beyond log numbering")
    global_indices = [int(e["logIndex"], 16) for e in doc["observed"][len(first["logs"]):]]
    require(local == [0, 1, 2] and global_indices == [3, 4, 5], "R3 second receipt mismatch")
    doc["query"]["address"] = second["logs"][0]["address"]
    doc["observed"] = second["logs"]
    require(same(doc, records[11].raw), "R12 filter mismatch")
    first["logs"][-1]["logIndex"] = second["logs"][0]["logIndex"]
    require(same(doc, records[12].raw), "R13 differs beyond the hidden collision")
    return dict(equalCounts=size_matches, slotErrorsByRecord=slots, scanErrorsByRecord=scans,
                r3SecondReceipt=local, r3Scan=global_indices, r12AndR13Visible=len(doc["observed"]),
                r13ReusedSlot=global_indices[0])
