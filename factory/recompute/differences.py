"""Compare projected observations at ordered JSON Pointer positions."""

from itertools import combinations

from ..certificates import sha
from .common import require
from .sources import compact


def changes(a, b, path=""):
    """Count an inserted or removed subtree once. Preserve the distinction between null and absence."""
    if type(a) is type(b) is dict:
        for key in sorted(a.keys() | b.keys()):
            suffix = key.replace("~", "~0").replace("/", "~1")
            p = path + "/" + suffix
            if key not in a:
                yield dict(path=p, after=b[key])
            elif key not in b:
                yield dict(path=p, before=a[key])
            else:
                yield from changes(a[key], b[key], p)
    elif type(a) is type(b) is list:
        for i in range(max(len(a), len(b))):
            p = f"{path}/{i}"
            if i >= len(a):
                yield dict(path=p, after=b[i])
            elif i >= len(b):
                yield dict(path=p, before=a[i])
            else:
                yield from changes(a[i], b[i], p)
    elif type(a) is not type(b) or a != b:
        yield dict(path=path, before=a, after=b)


def comparison(a, b, limit):
    entries = list(changes(a.view, b.view))
    require(entries, f"identical projections at R{a.index} and R{b.index}")
    return dict(records=[a.index, b.index], tags=[a.tag, b.tag], exits=[a.status, b.status],
                theorem=f"apart{min(a.index, b.index)}_{max(a.index, b.index)}",
                count=len(entries), changes=entries[:limit])


def summary(rows):
    pairs = [comparison(a, b, 1) for a, b in combinations(rows, 2)]
    opposite = [p for p in pairs if p["exits"][0] != p["exits"][1]]
    require(opposite, "expected examples of both statuses")
    return dict(pairs=len(pairs), differentExits=len(opposite),
                oneChange=sum(p["count"] == 1 for p in pairs),
                oneChangeDifferentExits=sum(p["count"] == 1 for p in opposite),
                example=min(opposite, key=lambda p: p["count"]), firstDifferencesSHA256=sha(compact(pairs)))
