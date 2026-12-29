"""Trace the three captured RGBA layouts backwards from their LLVM stores.

Assume distinct aligned outputs and faithful CPU bytes. Only the recorded shuffle subset is interpreted.
"""

import re

from .common import Record, require


def _origins(lines, name, program):
    start, = [i for i, line in enumerate(lines) if f"@{name}(" in line]
    graph, stores = {}, {}
    for line in lines[start + 1:lines.index("  ret void", start)]:
        regs = list(map(int, re.findall(r"%(\d+)", line)))
        if "shufflevector" in line:
            target, left, right = regs
            mask = list(map(int, re.findall(r"i32 (\d+)", line)))
            require(len(mask) == 16 and max(mask) < 32 and target > max(left, right), "shuffle inputs")
            graph[target] = (left, right, mask)
        else:
            src, ptr = regs
            require("store " in line and ptr not in stores, "pixel store")
            stores[ptr] = src

    # Restore the four output pointers and entry block omitted from compact register numbering.
    def ssa(index):
        return index if index < 4 else index + 5

    projected = {ssa(i): (ssa(op["left"]), ssa(op["right"]), op["mask"])
                 for i, op in enumerate(program["code"], 4)}
    require(graph == projected and stores == {i: ssa(k) for i, k in enumerate(program["outputs"], 4)},
            f"{name} register mapping")
    result = []
    for i in range(64):
        reg, lane = stores[4 + i // 16], i % 16
        while reg in graph:
            left, right, mask = graph[reg]
            side, lane = divmod(mask[lane], 16)
            reg = (left, right)[side]
        require(0 <= reg < 4, "pixel origin")
        result.append(16 * reg + lane)
    return result


def _errors(a, b):
    return [j for j, (x, y) in enumerate(zip(a, b, strict=True)) if x != y]


def evaluate(records: list[Record]) -> dict:
    ids = list(range(64))
    planes = [ids[j:j+16] for j in range(0, 64, 16)]
    interleaved = [v for pixel in zip(*planes, strict=True) for v in pixel]
    aligned, faults = [], []
    for record in records:
        raw = record.raw
        pack, unpack = (_origins(raw["llvm"], name, record.view["llvm"][name])
                        for name in ("pack", "unpack"))
        src, packed, decoded, restored = (list(bytes.fromhex("".join(raw[k])))
                                          for k in ("input", "packed", "decoded", "restored"))
        rows = interleaved
        if raw["bottom_up"]:
            rows = [v for j in (48, 32, 16, 0) for v in interleaved[j:j+16]]
        reference = [src[j] for j in rows]
        require(packed == [src[j] for j in pack], "packed CPU bytes differ from stores")
        require(decoded == [reference[j] for j in unpack], "independent CPU decode differs from stores")
        require(restored == [packed[j] for j in unpack] == src, "pixel round trip")
        bad = _errors(pack, rows)
        inverse = _errors([rows[j] for j in unpack], ids)
        round_trip = _errors([pack[j] for j in unpack], ids)
        require(not round_trip and bad == _errors(packed, reference) and
                inverse == _errors(decoded, src), "byte and origin differences")
        require(record.status == int(bool(bad or inverse)), "pixel verdict")
        if not bad:
            aligned.append(record.index)
        else:
            offset = bad[0]
            faults.append(dict(index=record.index, packedErrors=len(bad), decodedErrors=len(inverse),
                               roundTripErrors=len(round_trip), offset=offset, source=pack[offset],
                               expectedSource=rows[offset]))
    require(aligned == [1, 2] and len(faults) == 1, "pixel layout verdicts")
    fault = faults[0]
    require(fault["packedErrors"] == fault["decodedErrors"] == 32, "pixel layout differences")
    require((fault["offset"], fault["source"], fault["expectedSource"]) == (16, 8, 4),
            "first incorrect packed source")
    return dict(alignedRecords=aligned, swappedRows=fault)
