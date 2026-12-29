"""Compare direct and transposed window copies on the finite recorded grids.

Assume the admitted graph templates and the supplied signed index intervals.
"""

from itertools import count, product
from math import prod
import re

from .common import Record, require, same


def _transpose(m):
    return [list(row) for row in zip(*m, strict=True)]


def _copy(base, patch, view, starts, wrap, target):
    x, y = (_transpose(base), _transpose(patch)) if target else ([row[:] for row in base], patch)
    h, w = view[::-1] if target else view
    wr, wc, rr, rc = (1, 0, 3, 2) if target else (0, 1, 2, 3)

    def start(j, n, width):
        s = starts[j]
        if s < 0 and (not target or wrap[j]):
            s += n
        return max(0, min(s, n - width))

    top, left = start(wr, len(x), len(y)), start(wc, len(x[0]), len(y[0]))
    for r, row in enumerate(y, top):
        x[r][left:left + len(row)] = row
    u, v = start(rr, len(x), h), start(rc, len(x[0]), w)
    crop = [row[v:v + w] for row in x[u:u + h]]
    return dict(cache=_transpose(x), view=_transpose(crop)) if target else dict(cache=x, view=crop)


def _differences(src, dst):
    return {k: [[r, c] for r, row in enumerate(matrix) for c, x in enumerate(row)
                if x != dst[k][r][c]] for k, matrix in src.items()}


def _observe(record):
    doc = record.raw
    ids = count()
    base, patch = ([[next(ids) for _ in row] for row in doc[k]] for k in ("original", "patch"))
    values = [v for row in doc["original"] + doc["patch"] for v in row]
    ir = doc["target"]["stablehlo"]
    # The signed select's unadjusted operand identifies the corresponding start argument.
    wrap = [f", %arg{j} : tensor<i1>" in ir for j in range(2, 6)]
    sizes = re.search(r"sizes = \[(\d+), (\d+)\]", doc["source"]["stablehlo"])
    view = list(map(int, sizes.groups()))
    require(same(wrap, record.view["wrap"]) and same(view, record.view["shapes"]["view"]),
            "window graph parameters")

    def pair(starts):
        return [_copy(base, patch, view, starts, wrap, target) for target in (False, True)]

    def words(ports):
        return {k: [[values[j] for j in row] for row in m] for k, m in ports.items()}

    src, dst = pair(doc["starts"])
    for side, ports in (("source", src), ("target", dst)):
        require(same(ports, doc[side]["probe"]), "window origin replay")
        require(same(words(ports), doc[side]["words"]), "window value replay")

    spans = [range(a, b + 1) for a, b in doc["intervals"]]
    require(all(s in span for s, span in zip(doc["starts"], spans, strict=True)), "window start")
    total = prod(map(len, spans))
    require(total <= 4320, "window grid exceeds archived range")
    bad, hidden = [], 0
    for starts in product(*spans):
        a, b = pair(starts)
        if a != b:
            bad.append(starts)
            hidden += words(a) == words(b)
    require(int(bool(bad)) == record.status, "window profile outcome")
    result = {}

    if record.index == 3:
        changes = {k: len(v) for k, v in _differences(src, dst).items()}
        agreed = sum(len(row) for m in src.values() for row in m)
        require(agreed == 26 and changes == {"cache": 12, "view": 6} and words(src) == words(dst),
                "window masking")
        values[patch[1][1]] += 1  # Perturb a local copy, keeping both recorded matrices intact.
        a, b = words(src), words(dst)
        cells = _differences(a, b)
        sums = {k: sum(map(sum, a[k])) for k in a}
        require(all(len(cells[k]) == 2 and sums[k] == sum(map(sum, b[k])) for k in a),
                "window center perturbation")
        result["capturedR3"] = dict(agreeingWords=agreed, changedOrigins=changes,
                                    centerPlusOne=cells, commonSums=sums)
    if record.index == 5:
        rows = [s[0] for s in bad]
        require(src == dst and list(spans[0]) == [-4, -3, -2, -1, 0] and rows == [-3, -2, -1],
                "window interior failures")
        result["derivedR5"] = dict(failingWriteRows=rows)
    return total, len(bad), hidden, result


def evaluate(records: list[Record]) -> dict:
    grid_sizes, failures, masked = [], [], []
    result = {}
    for record in records:
        count, changed, hidden, detail = _observe(record)
        grid_sizes.append(count)
        failures.append(changed)
        masked.append(hidden)
        result.update(detail)
    return dict(gridSizes=grid_sizes, differentOrigins=failures, equalWordsDespiteChanges=masked, **result)
