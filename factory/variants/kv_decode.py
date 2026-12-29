"""Four paired transformations of recorded DynamicCache traces."""

from copy import deepcopy
import json
from pathlib import Path


def _select(frame, parents):
    """Install a single physical selection on each key and value tensor."""
    for row, parent in zip(frame["rows"], parents, strict=True):
        row["parent"] = parent
    for layer in frame["gathers"]:
        layer["key"] = [parents.copy()]
        layer["value"] = [parents.copy()]


def cases(root: Path):
    def capture(name):
        return json.loads((root / "examples" / "kv" / f"{name}.json").read_bytes())

    swap = capture("swap")

    # A swap is its own inverse. Three indistinguishable histories separate
    # the two directions without changing a single observed tensor.
    cycle = deepcopy(capture("equal"))
    a, b = cycle["requests"]
    assert a == b
    cycle["requests"].append(deepcopy(a))
    prefill, decode = cycle["frames"]
    order = list(range(len(cycle["requests"])))
    rotated = order[1:] + order[:1]
    for frame, ids in ((prefill, order), (decode, rotated)):
        first, second = frame["rows"]
        assert first["cache"] == second["cache"] and first["queries"] == second["queries"]
        frame["rows"] = [dict(deepcopy(first), request=i) for i in ids]
    _select(decode, rotated)
    yield "three-way-cycle", 0, "Three requests with equal histories rotate together.", deepcopy(cycle)
    inverse = [rotated.index(i) for i in order]
    assert inverse != rotated
    decode["gathers"][-1]["value"] = [inverse]
    yield "inverse-value-cycle", 1, "Only the last layer's values follow the inverse cycle.", cycle

    # Split an append at a causal boundary. Later calls still see the same
    # complete cache, and the rows keep their order between the two halves.
    split = deepcopy(swap)
    frames = split["frames"]
    turn = next(i for i, f in enumerate(frames) if i and f["width"] > 1)
    chunk = frames[turn]
    tail = deepcopy(chunk)
    frames.insert(turn + 1, tail)
    chunk["width"], tail["width"] = 1, chunk["width"] - 1
    for left, right in zip(chunk["rows"], tail["rows"], strict=True):
        del left["queries"][1:]
        del left["cache"][-tail["width"]:]
        del right["queries"][:1]
    identity = list(range(len(tail["rows"])))
    _select(tail, identity)
    yield "split-append", 0, "Splitting a causal chunk preserves each request prefix.", deepcopy(split)
    tail["gathers"][0]["key"].append(identity)
    yield "double-identity", 1, "An extra identity gather repeats a key selection.", split

    # Layer labels are arbitrary if the same bijection is used everywhere.
    layers = deepcopy(swap)
    for source in layers["requests"]:
        for step in source["steps"]:
            step["kv"].reverse()
    for frame in layers["frames"]:
        frame["gathers"].reverse()
        for row in frame["rows"]:
            for cell in row["cache"]:
                cell.reverse()
            for query in row["queries"]:
                query["reads"].reverse()
    yield "reverse-layers", 0, "Layer labels reverse in both the cache and reference.", deepcopy(layers)
    oldest = layers["frames"][-1]["rows"][0]["cache"][0]
    assert oldest[0] != oldest[-1]
    oldest.reverse()
    yield "stale-layer-order", 1, "One retained slot reverts to the old layer order.", layers

    # A masked padding slot may hold any initial data, provided each gather
    # preserves it. Equal projections do not make that slot a legal read.
    twin = deepcopy(capture("compact"))
    survivor = twin["frames"][-1]["rows"][0]
    request = survivor["request"]
    pad = twin["frames"][0]["width"] - twin["requests"][request]["prompt"]
    assert pad > 0
    for frame in twin["frames"]:
        row = next(r for r in frame["rows"] if r["request"] == request)
        row["cache"][pad - 1] = deepcopy(row["cache"][pad])
    yield "masked-twin", 0, "Masked padding can mirror the first visible projection.", deepcopy(twin)
    reads = survivor["queries"][-1]["reads"][-1]
    assert reads[0] == pad and survivor["cache"][pad - 1] == survivor["cache"][pad]
    reads[0] = pad - 1
    yield "masked-twin-read", 1, "The last layer reads identical data from a masked slot.", twin
