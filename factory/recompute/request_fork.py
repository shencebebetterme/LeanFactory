"""Rebuild each archived queue branch from its ordered admissions and check provenance.

Block labels and complete logs are trusted. The calculation assumes one system call per block.
"""

from copy import deepcopy

from .common import Record, require, same


def _wire(view):
    """Restore raw bytes including any leading zeros and the wire order of withdrawal amounts."""
    width = {"withdrawal": 76, "consolidation": 116}[view["kind"]]

    def word(n):
        return n.to_bytes(width, "big").hex()

    doc = deepcopy(view)
    frames = doc["common"] + doc["abandoned"] + doc["replacement"]
    for frame in frames:
        frame["returns"] = "0x" + "".join(map(word, frame["returns"]))
        frame["events"] = ["0x" + word(n) for n in frame["events"]]
    for snap in [doc["restored"], *(f["after"] for f in frames)]:
        for row in snap["live"]:
            row["entry"] = "0x" + word(row["entry"])
    return doc


def _ledger(doc, branch):
    """Derive slot numbers from cumulative admissions since the last drain."""
    withdrawals = doc["kind"] == "withdrawal"
    cap = 16 if withdrawals else 2
    log, errors = [], []
    parent = served = reset = 0
    for frame in doc["common"] + doc[branch]:
        after = frame["after"]
        tip = after["tip"]
        require(frame["parent"] == parent, "wrong parent")
        parent = tip
        for j, body in enumerate(frame["events"]):
            log.append(dict(entry=body, source=[tip, j, len(log) - reset]))
        previous = served
        served = min(served + cap, len(log))
        wire = bytearray()
        for j, (row, actual) in enumerate(zip(log[previous:served], frame["sources"], strict=True)):
            data = bytes.fromhex(row["entry"][2:])
            wire.extend(data[:-8] + data[-8:][::-1] if withdrawals else data)
            if actual != row["source"]:
                errors.append(dict(block=tip, row=j, actual=actual.copy(), expected=row["source"]))
        require("0x" + wire.hex() == frame["returns"], "wrong system return")
        if served == len(log):
            reset = served
        require((after["head"], after["tail"]) == (served - reset, len(log) - reset),
                "queue pointer mismatch")
        require(after["live"] == log[served:], "live queue mismatch")
    return served, errors


def evaluate(records: list[Record]) -> dict:
    served, faults = [], []
    for record in records:
        doc = record.raw
        require(same(doc, _wire(record.view)), "fork readback")
        frames = doc["common"] + doc["abandoned"] + doc["replacement"]
        labels = [0] + [f["after"]["tip"] for f in frames]
        require(len(set(labels)) == len(labels), "duplicate block label")
        require(doc["restored"] == doc["common"][-1]["after"], "wrong fork checkpoint")
        require(not _ledger(doc, "abandoned")[1], "original branch source mismatch")
        count, errors = _ledger(doc, "replacement")
        served.append(count)
        faults.extend(dict(index=record.index, **e) for e in errors)
        require(record.status == int(bool(errors)), "replacement source verdict")

    good, withdrawals, stale = (r.raw for r in records)
    old, new = good["abandoned"][0], good["replacement"][0]
    require(old["returns"] == new["returns"] and old["sources"][0] == new["sources"][0]
            and old["sources"][1] != new["sources"][1], "shared return and different origins")
    require(faults == [dict(index=3, block=30, row=1, actual=[20, 0, 3], expected=[30, 0, 3])],
            "stale source location")
    corrected = deepcopy(stale)
    corrected["replacement"][0]["sources"][1] = faults[0]["expected"]
    require(same(good, corrected), "additional stale record difference")
    frame = withdrawals["common"][1]
    returned = bytes.fromhex(frame["returns"][2:])
    amount = returned[76:152][-8:]
    require(amount == bytes(range(8, 0, -1)), "withdrawal amount bytes")
    return dict(canonicalEmitted=served, sourceErrors=faults,
                identicalReturnBytes=len(bytes.fromhex(new["returns"][2:])), withdrawalAmountLE=amount.hex())
