"""Four transformations of Gloo observations and four faults with identical token sums."""
from copy import deepcopy
from itertools import combinations
import json
from pathlib import Path


def _slots(doc):
    for rank, rows in enumerate(doc["workers"]):
        for local, row in enumerate(rows):
            for slot in row["slots"]:
                if slot is not None:
                    yield rank * doc["perRank"] + local, slot


def _layers(doc):
    yield from doc["experts"]
    for rows in doc["workers"]:
        for row in rows:
            yield row["layer"]


def _packets(doc):
    width = len(doc["features"][0]) + 2
    for rank in doc["transport"]["ranks"]:
        wire = rank["events"][1]
        for words in (wire["input"], wire["output"]):
            for i in range(0, len(words), width):
                yield words[i], words, slice(i + 2, i + width)


def _dot(x, y):
    return sum(a * b for a, b in zip(x, y, strict=True))


def cases(root: Path):
    """Read a project checkout. Each verdict uses the local invariant varied by that pair."""
    main = json.loads((root / "examples/workers.json").read_bytes())
    alt = json.loads((root / "examples/workers-alt.json").read_bytes())

    # Physical slot order is free. Receive offsets still point at tagged packets.
    packed = deepcopy(main)
    rows = [row for rank in packed["workers"] for row in rank]
    packed["width"] = max(sum(s is not None for s in row["slots"]) for row in rows)
    for row in rows:
        live = [s for s in reversed(row["slots"]) if s is not None]
        row["slots"] = [None] * (packed["width"] - len(live)) + live
    crossed = deepcopy(packed)
    a, b = next((a, b) for rank in crossed["workers"]
                for a, b in combinations([s for row in rank for s in row["slots"] if s], 2)
                if a["job"] // main["k"] == b["job"] // main["k"])
    a["offset"], b["offset"] = b["offset"], a["offset"]
    for tag, doc, reason in (
        ("compact-slots", packed, "Reversing and right-aligning live slots keeps each receive offset."),
        ("cross-offsets", crossed, "Two jobs for one token exchange receive offsets despite equal features."),
    ):
        stride = len(doc["features"][0]) + 2
        buffers = [rank["events"][1]["output"] for rank in doc["transport"]["ranks"]]
        linked = all(buffers[e // doc["perRank"]][s["offset"] * stride] == s["job"]
                     for e, s in _slots(doc))
        yield tag, int(not linked), reason, doc

    # ReLU commutes with channel permutations. A zero output coefficient masks a lost activation.
    reversed_hidden = deepcopy(alt)
    for layer in _layers(reversed_hidden):
        for key in ("up", "bias", "down"):
            layer[key].reverse()
    for _, s in _slots(reversed_hidden):
        s["hidden"].reverse()
    erased = deepcopy(reversed_hidden)
    s, i = next((s, i) for e, s in _slots(erased) for i, h in enumerate(s["hidden"])
                if h > 0 and erased["experts"][e]["down"][i] == 0)
    s["hidden"][i] = 0
    for tag, doc, reason in (
        ("reverse-hidden", reversed_hidden, "Reversing both projections and hidden channels preserves replies."),
        ("erase-hidden", erased, "A missing positive activation has zero weight in the output projection."),
    ):
        valid = all(s["hidden"] == [max(0, _dot(w, s["features"]) + b)
                                    for w, b in zip(layer["up"], layer["bias"], strict=True)]
                    for e, s in _slots(doc) for layer in [doc["experts"][e]])
        yield tag, int(not valid), reason, doc

    # A vector orthogonal to both projection rows changes a packet without changing either dot product.
    flipped = deepcopy(main)
    for x in flipped["features"]:
        x.reverse()
    for layer in _layers(flipped):
        for row in layer["up"]:
            row.reverse()
    for _, s in _slots(flipped):
        s["features"].reverse()
    for _, words, region in _packets(flipped):
        words[region] = reversed(words[region])
    shifted = deepcopy(flipped)
    e, slot = next(_slots(shifted))
    a, b = shifted["experts"][e]["up"]
    delta = [a[i] * b[j] - a[j] * b[i] for i, j in ((1, 2), (2, 0), (0, 1))]
    if not any(delta) or _dot(a, delta) or _dot(b, delta):
        raise ValueError("expected two independent projection rows in three dimensions")
    slot["features"] = [x + dx for x, dx in zip(slot["features"], delta, strict=True)]
    for job, words, region in _packets(shifted):
        if job == slot["job"]:
            words[region] = slot["features"]
    for tag, doc, reason in (
        ("reverse-features", flipped, "Reversing feature order and projection columns preserves dot products."),
        ("shift-packet", shifted, "Both wire endpoints agree on a wrong vector invisible to the expert."),
    ):
        faithful = all(words[region] == doc["features"][job // doc["k"]]
                       for job, words, region in _packets(doc))
        yield tag, int(not faithful), reason, doc

    # Adding (v, -u) to the two gates leaves their weighted sum against (u, v) unchanged.
    stale = deepcopy(main)
    u, v = stale["restored"][:2]
    stale["weights"][0] += v
    stale["weights"][1] -= u
    balanced = deepcopy(stale)
    for e, s in _slots(balanced):
        if s["job"] < 2:
            balanced["gates"][0][e] = balanced["weights"][s["job"]]
    for tag, doc, reason in (
        ("balance-gates", balanced, "Opposite changes in two weighted contributions cancel exactly."),
        ("stale-gates", stale, "The weighted sum still agrees while both selected gates are stale."),
    ):
        if doc["k"] != 2 or _dot(doc["weights"][:2], [u, v]) != main["combined"][0]:
            raise ValueError("expected cancellation on the first token")
        aligned = all(doc["weights"][s["job"]] == doc["gates"][s["job"] // doc["k"]][e]
                      for e, s in _slots(doc))
        yield tag, int(not aligned), reason, doc
