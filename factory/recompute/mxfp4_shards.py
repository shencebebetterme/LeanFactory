"""Locate each archived shard in the single-expert source and replay exact probes.

The selected Safetensors, rank order and activation slices are trusted. The
calculation uses integer ticks and makes no claim about other floating reductions.
"""

import base64
from collections import Counter
from fractions import Fraction
import json
import math
import struct

from .common import Record, require, same


def _tensors(encoded):
    raw = base64.b64decode(encoded, validate=True)
    start = 8 + struct.unpack_from("<Q", raw)[0]
    header = json.loads(raw[8:start])
    body = raw[start:]
    return {k: body[slice(*v["data_offsets"])] for k, v in header.items()}


def _words(data):
    return [w for w, in struct.iter_unpack("<H", data)]


def _source(d):
    tensors = _tensors(d["source"])
    name = f"block.{d['layer']}.mlp.mlp1"
    bias = _words(tensors[name + "_bias"])
    scales = tensors[name + "_weight.scales"]
    magnitudes = (0.0, 0.5, 1.0, 1.5, 2.0, 3.0, 4.0, 6.0)
    decoded = []
    for j, byte in enumerate(tensors[name + "_weight.blocks"]):
        for nibble in (byte & 15, byte >> 4):
            magnitude = magnitudes[nibble & 7]
            value = math.ldexp(-magnitude if nibble & 8 else magnitude, scales[j // 16] - 127)
            low, high = struct.unpack("<HH", struct.pack("<f", value))
            require(low == 0, "source coefficient off BF16 grid")
            decoded.append(high)
    width = len(decoded) // len(bias)
    rows = [decoded[i:i + width] for i in range(0, len(decoded), width)]
    return list(zip(*rows, strict=True)), bias


def _ticks(word):
    value, = struct.unpack("<f", struct.pack("<HH", 0, word))
    n, d = value.as_integer_ratio()
    # Every finite BF16 number is an exact multiple of 2^-133.
    return (n << 133) // d


def _affine(cols, bias, lane):
    chosen = cols if lane is None else [col for j, col in enumerate(cols) if j == lane]
    return [_ticks(b) + sum(_ticks(c[r]) for c in chosen) for r, b in enumerate(bias)]


def _probes(d, source, bias, parts):
    probes = d["probes"]
    for mode, k in (("ones", None), ("basis", d["lane"])):
        full = _affine(source, bias, k)
        partial = [_affine(cols, b, None if k is None else k - start) for cols, b, start in parts]
        local = [sum(row) for row in zip(*partial, strict=True)]
        require(same(list(map(str, full)), probes["full_" + mode]), f"wrong source {mode} probe")
        require(same([list(map(str, p)) for p in partial], probes["partial_" + mode]),
                f"wrong rank {mode} partials")
        require(same(list(map(str, local)), probes["local_" + mode]), f"wrong reduced {mode} probe")
        if mode == "ones":
            require(full == local, "all-ones outputs differ")


def evaluate(records: list[Record]) -> dict:
    counts, differences, shifted = [], [], {}
    for record in records:
        d = record.raw
        src, bias = _source(d)
        parts, gathered, starts = [], [], []
        coverage = Counter()
        for encoded in d["shards"]:
            tensors = _tensors(encoded)
            cols = list(struct.iter_unpack(f"<{len(bias)}H", tensors["weight"]))
            b = _words(tensors["bias"])
            require(b == (bias if not parts else [0] * len(bias)), "incorrect bias ownership")
            # Search by entire columns, including zero signs, before using the intended offsets.
            matches = [i for i in range(len(src)) if src[i:i + len(cols)] == cols]
            require(len(matches) == 1, "rank has no unique source interval")
            starts.append(matches[0])
            coverage.update(range(matches[0], matches[0] + len(cols)))
            parts.append((cols, b, len(gathered)))
            gathered.extend(cols)
        require(len(gathered) == len(src), "wrong total rank width")
        _probes(d, src, bias, parts)
        counts.append(len(src) * len(bias))
        changed = [(k, r) for k, col in enumerate(gathered) for r, w in enumerate(col) if w != src[k][r]]
        require(int(bool(changed)) == record.status, "physical difference disagrees with verdict")
        basis = [k for k in range(len(src)) if _affine(src, bias, k) != _affine(gathered, bias, k)]
        differences.append(len(basis))
        if changed:
            repeated = [k for k in range(len(src)) if coverage[k] > 1]
            omitted = [k for k in range(len(src)) if not coverage[k]]
            require(repeated == [20] and omitted == [73], "unexpected duplicated or omitted column")
            require(src[repeated[0]] == src[omitted[0]], "all-ones collision has different endpoints")
            same_value = [[k, r] for k, r in changed if _ticks(gathered[k][r]) == _ticks(src[k][r])]
            require(len(changed) == 99 and same_value == [[42, 0]], "unexpected signed zero discrepancies")
            lane = d["lane"]
            require(basis and lane == basis[0], "probe misses first differing basis")
            delta = [str(Fraction(_ticks(a) - _ticks(b), 1 << 133))
                     for a, b in zip(gathered[lane], src[lane], strict=True)]
            shifted[f"r{record.index}"] = dict(
                intendedStarts=[p[2] for p in parts], observedStarts=starts,
                repeated=repeated, omitted=omitted, changedWords=len(changed),
                changedValues=len(changed) - len(same_value), zeroSigns=same_value,
                firstDifferingBasis=basis[0], basisDelta=delta,
            )
    require(counts == [192, 256, 192] and differences == [0, 0, 52], "unexpected source or basis counts")
    return dict(weightWords=counts, differingBasisVectors=differences, shifted=shifted)
