"""Derive receipt windows from two Ganache captures using their emitted topic triples."""

from copy import deepcopy
import json
from pathlib import Path


def _logs(doc):
    return [log for block in doc["blocks"] for receipt in block["receipts"] for log in receipt["logs"]]


def cases(root: Path):
    base = json.loads((root / "examples/receipt-window.json").read_bytes())
    fork = json.loads((root / "examples/receipt-collision.json").read_bytes())

    # Each emitter produces the same three topic triples. Use whole triples as
    # the oracle, independent of how the checker combines per-slot alternatives.
    logs = _logs(base)
    a, b, c = (row["topics"] for row in logs[:3])
    assert a[:2] == b[:2] and a[2] == c[2] != b[2] and a[0] != c[0]
    assert all(row["topics"] in (a, b, c) for row in logs)
    (emitter,) = base["query"]["address"]
    assert any(row["topics"] == c for row in base["observed"])

    changed = deepcopy(base)
    changed["query"]["topics"] = [a[0], None, [a[2], b[2]]]
    matches = [row for row in logs if row["address"] == emitter and row["topics"] in (a, b)]
    assert len(matches) == len(base["observed"]) and matches != base["observed"]
    stale = deepcopy(changed)
    changed["observed"] = deepcopy(matches)
    yield "topic-choice", 0, "Changing the topic choices preserves the count but changes the matches.", changed
    yield "stale-filter", 1, "The old scan has the right count but includes an excluded first topic.", stale

    suffix = deepcopy(base)
    suffix["blocks"] = suffix["blocks"][-2:]
    rows = _logs(suffix)
    addresses = list(dict.fromkeys(row["address"] for row in rows))
    assert len(addresses) == 2
    suffix["query"].update(fromBlock=suffix["blocks"][0]["number"],
                           address=addresses, topics=[None, None, a[2]])
    suffix["observed"] = deepcopy([row for row in rows if row["topics"] in (a, c)])
    assert len(suffix["observed"]) == len(base["observed"])
    duplicate = deepcopy(suffix)
    duplicate["observed"][-1] = deepcopy(duplicate["observed"][-2])
    yield "two-emitters", 0, "Both emitters contribute matching logs to the shorter window.", suffix
    yield "duplicate-slot", 1, "A repeated log displaces a distinct match at the same count.", duplicate

    empty = deepcopy(base)
    empty["query"]["topics"] = [c[0], None, b[2]]
    empty["observed"] = []
    yield "disjoint-topics", 0, "The first and last topics never occur together.", empty

    # A re-mined transaction has the same height, position and payload on both branches.
    other = deepcopy(base)
    original = other["observed"][0]
    branch = fork["observed"][0]
    assert {k for k in original if original[k] != branch[k]} == {"blockHash"}
    other["observed"][0] = deepcopy(branch)
    yield "other-branch", 1, "Only the block hash differs for this re-mined transaction.", other

    # Derive block-global offsets from receipt order before filtering by emitter.
    indexed = deepcopy(fork)
    (block,) = indexed["blocks"]
    for i, row in enumerate(_logs(indexed)):
        row["logIndex"] = hex(i)
    assert _logs(indexed) == fork["observed"]
    first, second = block["receipts"]
    address = second["logs"][0]["address"]
    indexed["query"]["address"] = address
    indexed["observed"] = [row for row in indexed["observed"] if row["address"] == address]
    assert indexed["observed"] == second["logs"]
    yield "global-offset", 0, "Block indices also count logs from the excluded emitter.", deepcopy(indexed)
    first["logs"][-1]["logIndex"] = second["logs"][0]["logIndex"]
    yield "hidden-collision", 1, "An excluded log and a selected log share a block index.", indexed
