"""Decode observed Arrow views and recompute child ownership from the timestamp groups.

The supplied groups and in-memory List column are trusted. No Parquet or IPC reader runs here.
"""

from struct import unpack_from

from .common import Record, require, same


def _bit(bitmap, i):
    return bitmap is None or bool(bitmap[i // 8] & (1 << (i % 8)))


def _structs(view):
    """A missing struct is None. A present struct with a missing field is (None,)."""
    data = bytes(view["data"])
    for i in range(view["length"]):
        j = view["fieldOffset"] + i
        if not _bit(view["valid"], view["offset"] + i):
            yield None
        elif not _bit(view["fieldValid"], j):
            yield (None,)
        else:
            yield unpack_from("<h", data, 2 * j)


def _lists(views):
    for view in views:
        offsets = bytes(view["offsets"])
        children = list(_structs(view["child"]))
        for i in range(view["offset"], view["offset"] + view["length"]):
            start, end = unpack_from("<ii", offsets, i * 4)
            require(0 <= start <= end <= len(children), "invalid physical List span")
            row = children[start:end] if _bit(view["valid"], i) else None
            yield row, end - start


def _rebuild(record):
    raw, view = record.raw, record.view
    q = raw["query"]
    stamps = [(g, r, t) for g, group in enumerate(raw["groups"]) for r, t in enumerate(group)]
    keep = [None if t is None else t < q["beforeUs"] and t % 86_400_000_000 == q["atUs"]
            for _, _, t in stamps]
    flags = [_bit(c["bits"], i) if _bit(c["valid"], i) else None for c in view["mask"]
             for i in range(c["offset"], c["offset"] + c["length"])]
    require(same(flags, keep), "three-valued selection mask")
    parents = [[i, g, r] for i, (g, r, _) in enumerate(stamps) if keep[i]]
    require(same(parents, raw["selected"]), "selected parent identities")

    source = list(_lists(view["lists"]))
    require(len(source) == len(stamps), "input rows and timestamps differ")
    selected = [source[i][0] for i, _, _ in parents]
    require(selected == [row for row, _ in _lists(view["filtered"])], "filtered List values")
    owners, payload = [], []
    for parent, row in zip(parents, selected, strict=True):
        for slot, child in enumerate(row or []):
            owners.append(parent + [slot])
            payload.append(child)
    require(payload == [x for chunk in view["flat"] for x in _structs(chunk)], "flattened struct values")

    # Predict the specific error made by looking up batch-local indices on the full table.
    local = []
    start = 0
    for chunk in view["filtered"]:
        end = start + chunk["length"]
        for j, row in enumerate(selected[start:end]):
            local.extend(parents[j] + [k] for k in range(len(row or [])))
        start = end
    actual = raw["owners"]
    wrong = [i for i, (a, b) in enumerate(zip(owners, actual, strict=True)) if a != b]
    if wrong:
        require(same(local, actual), "incorrect owner tags differ from local-index gather")
    return dict(rows=[p[0] for p in parents], children=len(payload), wrongOwnerPositions=wrong,
                maskedChildren=sum(span for row, span in source if row is None),
                firstExpected=owners[wrong[0]] if wrong else None,
                firstObserved=actual[wrong[0]] if wrong else None)


def evaluate(records: list[Record]) -> dict:
    results = [_rebuild(record) for record in records]
    require([r["rows"] for r in results] == [[3, 9, 10, 16], [12, 15], [3, 9, 10, 16]], "query rows")
    require([r["children"] for r in results] == [8, 5, 8], "child counts")
    require([r["wrongOwnerPositions"] for r in results] == [[], [], [4, 5, 6, 7]], "owner mismatch positions")
    equal = same(records[0].view["flat"], records[2].view["flat"])
    require(equal, "R1 and R3 have different output buffers")
    return dict(scans=results, r1R3IdenticalOutputBuffers=equal)
