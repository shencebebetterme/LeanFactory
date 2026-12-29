"""Compare opaque public bytes in arrival order and at their declared offsets.

Trust the selected source rows and captured fragment stream. This checks only
labels, byte coverage and ordering, independently of SQLite and text export.
"""

from .common import Record, require, same


def _assemble(record):
    differences, fragments, extent = [], 0, 0
    first_gap = None
    rows = zip(record.raw["source"], record.view["stream"], strict=True)
    for i, (source, parts) in enumerate(rows):
        label = dict(level=source["level"], testId=source["testId"])
        target = bytes.fromhex(source["hex"])
        covered = [0] * len(target)
        received = bytearray()
        for j, part in enumerate(parts):
            require(same(part["label"], label), "fragment label disagrees with source row")
            data = bytes(part["data"]["bytes"])
            start = part["offset"]
            require(data and len(data) == part["data"]["width"], "fragment width")
            require(start >= 0 and target[start:start + len(data)] == data, "wrong fragment interval")
            for k in range(start, start + len(data)):
                covered[k] += 1
            if first_gap is None and start != len(received):
                first_gap = dict(row=i, part=j, expected=len(received), observed=start)
            received.extend(data)
        require(all(n == 1 for n in covered), "source byte coverage")
        differences.append(sum(a != b for a, b in zip(target, received, strict=True)))
        fragments += len(parts)
        extent += len(target)
    return dict(sourceBytes=extent, fragments=fragments, changedByRow=differences,
                changedBytes=sum(differences), firstOffsetMismatch=first_gap)


def evaluate(records: list[Record]) -> dict:
    ordered, alternate, lexical = (r.raw for r in records)
    require(same(alternate["source"], ordered["source"][::-1]), "reversed row order")
    require(same(lexical["source"], ordered["source"]), "text sort source")
    rows = []
    for r in records:
        result = _assemble(r)
        fault = result["firstOffsetMismatch"] is not None or result["changedBytes"] != 0
        require(r.status == int(fault), f"R{r.index} transfer verdict")
        require(result["sourceBytes"] == 10356, "public byte count")
        rows.append(result)
    by_text = [sorted(parts, key=lambda p: str(p["offset"])) for parts in ordered["stream"]]
    require(same(lexical["stream"], by_text), "fragment permutation differs from text order")
    require(rows[2]["firstOffsetMismatch"] == dict(row=0, part=1, expected=512, observed=1024),
            "first offset mismatch")
    require(rows[2]["changedByRow"] == [1900, 2784, 4105], "changed byte positions")
    return dict(runs=rows)
