"""Untile SFB by physical byte, independently decode all E2M1 × E4M3 values.

The same payload is used twice. Only the scale lookup differs. These are
integer ticks of 2^-10 from the recordings, with no GPU rounding assumptions.
"""

from collections import Counter
from struct import iter_unpack

from .common import Record, require, same


def _scale(x):
    require(x < 127, "nonfinite or signed NVFP4 scale")
    e, m = divmod(x, 8)
    return m if not e else (m + 8) * 2**(e - 1)


def _fp4(x):
    e, m = divmod(x % 8, 2)
    magnitude = m if not e else (2 + m) * 2**(e - 1)
    return -magnitude if x >= 8 else magnitude


def _verify(row: Record):
    doc, t = row.raw, row.view
    b, n, k = doc["batches"], doc["rows"], doc["k"]
    g = k // 16
    require(same(t["shape"], dict(batches=b, rows=n, groups=g)), "shape mismatch")
    for key in ("source", "packed", "offsets", "owners", "qdata"):
        require(bytes.fromhex(doc[key]) == bytes(t[key]), "different physical bytes")
    nr, ng = -(-n // 128) * 128, -(-g // 4) * 4
    owner = [x for x, in iter_unpack("<H", bytes(t["owners"]))]
    offsets = [x for x, in iter_unpack("<H", bytes(t["offsets"]))]
    source = t["source"]
    require(Counter(filter(bool, owner)) == Counter(range(1, b*n*g + 1)),
            "origin tags are not a permutation of live groups")
    expected = [0] + source
    require([expected[label] for label in owner] == t["packed"],
            "packed bytes do not follow tagged source scales")
    batch_route, flat_route = True, True
    wrong_tags, bad_pad = 0, 0
    read = [None] * len(source)
    for pos, label in enumerate(owner):
        # Inverse physical address. No use of the producer's forward formula.
        tile, within = divmod(pos, 512)
        tile_row, tile_col = divmod(tile, ng // 4)
        line, inside = divmod(within, 16)
        word, col = divmod(inside, 4)
        outer, r = divmod(tile_row * 128 + word * 32 + line, nr)
        c = tile_col * 4 + col
        require(offsets[(outer * nr + r) * ng + c] == pos, "SFB offset differs from inverse tile")
        live = r < n and c < g
        src = (outer * n + r) * g + c
        flat_row = outer * nr + r
        flat_src = flat_row * g + c
        flat_route &= label == (flat_src + 1 if flat_row < b*n and c < g else 0)
        batch_route &= label == (src + 1 if live else 0)
        if live:
            wrong_tags += label != src + 1
            read[src] = t["packed"][pos]
        else:
            bad_pad += label != 0
    require(batch_route or flat_route, "owner tags fit neither measured swizzle")
    require(int(not batch_route) == row.status, "batched ownership disagrees with verdict")
    require(None not in read, "missing live scale")

    # Reconstruct every row projection on the all-ones input. Then consider
    # every one-hot input to count coefficient differences exactly.
    old, new = [0] * (b*n), [0] * (b*n)
    first, changes = None, 0
    for j, packed in enumerate(t["qdata"]):
        i = j // 8
        for lane, code in enumerate((packed & 15, packed >> 4)):
            x = _fp4(code)
            a, z = x * _scale(source[i]), x * _scale(read[i])
            old[i // g] += a
            new[i // g] += z
            if a != z:
                changes += 1
                if first is None:
                    first = [i // g // n, i // g % n, (j % (k // 2)) * 2 + lane, a, z]
    require(old == new, "all-ones probes differ")
    return dict(shape=[b, n, k], flat=flat_route, scaleBytes=len(owner), byteSum=sum(source),
                wrongLiveTags=wrong_tags, occupiedPadding=bad_pad,
                changedScales=sum(a != z for a, z in zip(source, read, strict=True)),
                changedCoefficients=changes, firstCoefficient1024=first,
                nonzeroRowsOnOnes=sum(x != 0 for x in old))


def evaluate(records: list[Record]) -> dict:
    facts = [_verify(r) for r in records]
    good, alt, bad = facts
    for key in ("source", "qdata", "offsets"):
        require(records[0].view[key] == records[2].view[key], "source, FP4 or SFB changed between runs")
    require(good["shape"] == bad["shape"] == [2, 96, 64] and alt["shape"] == [1, 33, 80],
            "unexpected SFB shape")
    require([x["flat"] for x in facts] == [False, True, True], "unexpected producer layout")
    require(good["byteSum"] == bad["byteSum"] == 53376 and bad["nonzeroRowsOnOnes"] == 96,
            "expected a nontrivial collision of aggregate probes")
    require(bad["changedCoefficients"] == 5376 and bad["changedScales"] == 384
            and bad["firstCoefficient1024"] == [1, 0, 0, 1024, 2048], "unexpected NVFP4 discrepancy")
    return dict(cases=facts)
