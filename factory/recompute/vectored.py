"""Reassemble the captured public bytes and refill the scattered read buffers.

Assume sequential, successful file operations. OS behavior and payload meaning stay external.
"""

from io import BytesIO

from .common import Record, require, same


def _replay(record):
    doc = record.raw
    payload, stored = (bytes.fromhex(doc[k]) for k in ("payload", "file"))
    frame = len(payload).to_bytes(2, "big") + payload
    require(same(list(payload), record.view["payload"]), "public bytes")
    file = BytesIO()
    bad_offers, counts = [], []
    for j, call in enumerate(doc["writes"]):
        start, n = file.tell(), call["count"]
        offer = bytes.fromhex("".join(call["buffers"]))
        require(call["offset"] == start and 0 < n <= len(offer), "write cursor")
        if offer != frame[start:start + len(offer)]:
            bad_offers.append(j)
        counts.append(file.write(offer[:n]))
    require(file.getvalue() == stored and len(stored) == len(frame), "written file")
    changes = [i for i, (a, b) in enumerate(zip(frame, stored, strict=True)) if a != b]

    # A full read into each successive vector leaves any unused slots at their initial marker.
    file.seek(0)
    unused, slot, reads = 0, None, []
    for j, call in enumerate(doc["reads"]):
        start = file.tell()
        require(start == call["offset"], "read cursor")
        for k, data in enumerate(call["buffers"]):
            before = file.tell()
            scratch = bytearray(b"\xa5" * (len(data) // 2))
            unused += len(scratch) - file.readinto(scratch)
            require(scratch == bytes.fromhex(data), "read buffer")
            if changes and before <= changes[0] < file.tell():
                slot = [j, k, changes[0] - before]
        reads.append(file.tell() - start)
        require(reads[-1] == call["count"], "read count")
    require(file.tell() == len(frame), "incomplete readback")
    require(bad_offers == ([1] if record.index == 3 else []), "offered bytes")
    require(int(bool(bad_offers or changes)) == record.status, "file outcome")

    stats = dict(writeCounts=counts, readCounts=reads, unusedReadBytes=unused, fileChanges=len(changes))
    if changes:
        i = changes[0]
        require(changes == list(range(743, 770)) and slot == [2, 3, 13], "changed positions")
        retry = [bytes.fromhex(v) for v in doc["writes"][1]["buffers"]]
        require(retry == [frame[i - 1:changes[-1]], frame[changes[-1] + 1:]], "displaced retry")
        require((frame[i], stored[i]) == (174, 129), "first changed byte")
        stats.update(firstOffset=i, firstReadSlot=slot, expectedByte=frame[i], actualByte=stored[i])
    return stats


def evaluate(records: list[Record]) -> dict:
    result = {f"record{r.index}": _replay(r) for r in records}
    good, header, fault = (result[f"record{i}"] for i in (1, 2, 3))
    require(good["writeCounts"] == fault["writeCounts"] == [743, 59], "body write counts")
    require(good["readCounts"] == fault["readCounts"] == [1, 410, 391, 0], "body read counts")
    require(header["writeCounts"] == [1, 1185], "split header")
    require([good["fileChanges"], header["fileChanges"], fault["fileChanges"]] == [0, 0, 27],
            "frame differences")
    require(records[0].raw["payload"] == records[2].raw["payload"], "public inputs differ")
    return result
