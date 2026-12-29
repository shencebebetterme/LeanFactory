"""Recompute three archived MXFP4 dots and search every finite binary16 word.

These exact sums fit binary64 and a 2^-25 integer grid. No assumption about
intermediate precision on other reductions follows from these observations.
"""

from fractions import Fraction
import struct

from .common import Record, require


def _lanes(side):
    scale = Fraction(2) ** (side["scale"] - 127)
    for digit in side["codes"]:
        code = int(digit, 16)
        exponent, mantissa = divmod(code & 7, 2)
        magnitude = Fraction(2 + mantissa, 2) * 2 ** (exponent - 1) if exponent else Fraction(mantissa, 2)
        yield (-scale if code & 8 else scale) * magnitude


def _dot(record):
    total = Fraction()
    for raw, block in zip(record.raw["blocks"], record.view["blocks"], strict=True):
        left, right = _lanes(raw["left"]), _lanes(raw["right"])
        term = sum(x * y for x, y in zip(left, right, strict=True))
        for side in ("left", "right"):
            lanes = "".join(f"{c:x}" for c in block[side]["codes"])
            require(lanes == raw[side]["codes"].lower() and block[side]["scale"] == raw[side]["scale"],
                    "operand projection")
        observed = bytes.fromhex(raw["word"])
        require(term == struct.unpack(">f", observed)[0], "inexact block word")
        require(int.from_bytes(observed, "big") == block["word"], "block projection")
        total += term
    return total


def _closest(grid, ticks):
    distance = min(abs(x - ticks) for x in grid.values())
    return [w for w, x in grid.items() if abs(x - ticks) == distance]


def evaluate(records: list[Record]) -> dict:
    unit = 1 << 25
    grid = {w: int(struct.unpack(">e", w.to_bytes(2, "big"))[0] * unit)
            for w in range(65536) if (w & 0x7c00) != 0x7c00}
    results = []
    for record in records:
        exact = _dot(record)
        require(exact == float(exact) and (exact * unit).denominator == 1, "outside exact test grid")
        packed = struct.pack(">f", float(exact))
        single = struct.unpack(">f", packed)[0]
        cast = struct.pack(">e", single)
        ticks = int(exact * unit)

        # The direct answer comes only from the two operands of each block.
        closest = _closest(grid, ticks)
        best = min(closest, key=lambda w: w & 1)
        for key, word in (("accumulator", packed), ("output", cast), ("comparison", best.to_bytes(2, "big"))):
            require(word == bytes.fromhex(record.raw[key])
                    and int.from_bytes(word, "big") == record.view[key], f"wrong {key} word")
        actual = int.from_bytes(cast, "big")
        rounded = int(single * unit)
        cast_choices = _closest(grid, rounded)
        require(actual == min(cast_choices, key=lambda w: w & 1), "cast failed nearest-even search")
        require(record.status == int(actual != best), "narrow decision")
        results.append(dict(record=record.index, dotTicks=ticks, residualTicks=ticks - rounded,
                            cast=cast.hex(), direct=f"{best:04x}", nearestDot=[f"{w:04x}" for w in closest],
                            nearestAccumulator=[f"{w:04x}" for w in cast_choices],
                            excessErrorTicks=abs(grid[actual] - ticks) - abs(grid[best] - ticks)))
    require([row["residualTicks"] for row in results] == [1, 0, -1], "midpoint residuals")
    require(results[1]["nearestDot"] == ["83ff", "8400"] and results[1]["direct"] == "8400", "boundary tie")
    require(results[0]["nearestAccumulator"] == results[2]["nearestAccumulator"] == ["3c01", "3c02"],
            "common halfway accumulator")
    require([row["excessErrorTicks"] for row in results] == [0, 0, 2], "double rounding distance")
    return dict(finiteWords=len(grid), ticksPerUnit=unit, observations=results)
