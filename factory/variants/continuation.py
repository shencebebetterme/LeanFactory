"""Continuation cases derived from two CPU captures by moving or remapping a checkpoint."""

from copy import deepcopy
import json
from pathlib import Path


def _state(base, patch):
    data = bytearray(base)
    for offset, value in patch:
        data[offset] = value
    return data


def _checkpoint(original, count):
    """Start a new replay just after an observed update, retaining its entire suffix."""
    doc = deepcopy(original)
    frame = doc["reference"][count - 1]
    base = bytes.fromhex(doc["rng_base"])
    checkpoint = _state(base, frame["rng"])
    doc["rng_base"] = checkpoint.hex()
    for name in ("saved", "restored"):
        state = doc[name]
        state.update(cursor=frame["cursor"], rng=[])
        state["schedule"].update(epoch=frame["epoch"], calls=frame["calls"],
                                 rates=frame["next_rates"].copy())
    for name in ("reference", "resumed"):
        doc[name] = doc[name][count:]
        for step in doc[name]:
            for field in ("rng_in", "rng"):
                data = _state(base, step[field])
                step[field] = [[i, v] for i, v in enumerate(data) if v != checkpoint[i]]

    # Frame cells follow saved names, even when the loader reversed parameters.
    opt = doc["optimizer"]
    loaded = {item["origin"]: item for item in opt["loaded"]}
    cells = iter(frame["cells"])
    for p, clock in zip(opt["saved"], frame["steps"], strict=True):
        info = p["info"]
        info["step"] = clock
        info["options"]["lr"] = frame["next_rates"][info["group"]]
        p["cells"] = [next(cells) for _ in p["cells"]]
        item = loaded[info["name"]]
        item["info"] = deepcopy(info)
        for shard in item["shards"]:
            start = shard["offset"]
            shard["cells"] = deepcopy(p["cells"][start:start + len(shard["cells"])])
    return doc


def cases(root: Path):
    source = root / "examples" / "continuation"
    replay = json.loads((source / "replay.json").read_bytes())
    other = json.loads((source / "reseeded.json").read_bytes())

    decayed = _checkpoint(replay, 1)
    late = deepcopy(decayed)
    yield "after-decay", 0, "The new checkpoint uses the decayed rates and next RNG state.", decayed
    for branch in ("reference", "resumed"):
        last = late[branch][-1]
        assert last["epoch"] % late["saved"]["schedule"]["period"] == 0
        last["next_rates"][-1] = last["rates"][-1]
    yield "missed-final-decay", 1, "The last group skips a required halving at epoch end.", late

    tail = _checkpoint(replay, 2)
    over = deepcopy(tail)
    yield "short-suffix", 0, "Only a short final batch remains after the next checkpoint.", tail
    step = over["saved"]["batch"]
    for branch in ("reference", "resumed"):
        last, = over[branch]
        assert len(last["ids"]) < step
        last["cursor"] = over["saved"]["cursor"] + step
    yield "rounded-cursor", 1, "The cursor overshoots the short final batch.", over

    groups = deepcopy(other)
    total = len(groups["saved"]["schedule"]["rates"])
    for side in ("saved", "loaded"):
        for p in groups["optimizer"][side]:
            p["info"]["group"] = total - 1 - p["info"]["group"]
    for side in ("saved", "restored"):
        sched = groups[side]["schedule"]
        sched["initial"].reverse()
        sched["rates"].reverse()
    for branch in ("reference", "resumed"):
        for frame in groups[branch]:
            frame["rates"].reverse()
            frame["next_rates"].reverse()
    moment = deepcopy(groups)
    yield "renumber-groups", 0, "Relabeling groups preserves all applied rates.", groups

    for branch in ("reference", "resumed"):
        previous, last = moment[branch]
        # These coordinates belong to the same parameter and hence share beta2.
        assert len(moment["optimizer"]["saved"][-1]["cells"]) >= 2
        assert previous["cells"][-2][2] == previous["cells"][-1][2]
        assert last["gradients"][-2] == last["gradients"][-1]
        assert last["cells"][-2][2] == last["cells"][-1][2]
        last["cells"][-1][2] ^= 1
    yield "split-second-moment", 1, "Identical second-moment inputs yield different bits.", moment

    wider = deepcopy(other)
    opt = wider["optimizer"]
    opt["world"] += 1
    loaded = {item["origin"]: item for item in opt["loaded"]}
    for p in opt["saved"]:
        cells = p["cells"]
        width = min(len(cells), opt["world"])
        p["target"] = []
        pieces = []
        for rank in range(width):
            lo, hi = rank * len(cells) // width, (rank + 1) * len(cells) // width
            p["target"].append(dict(rank=rank, offset=lo, count=hi - lo))
            pieces.append(dict(rank=rank, offset=lo, cells=deepcopy(cells[lo:hi])))
        loaded[p["info"]["name"]]["shards"] = pieces
    repeated = deepcopy(wider)
    yield "wider-world", 0, "The new shards cover every named parameter exactly once.", wider

    for branch in ("reference", "resumed"):
        first, last = repeated[branch]
        assert len(first["mask"]) == len(last["mask"]) and first["mask"] != last["mask"]
        first["rng"] = first["rng_in"].copy()
        last["rng_in"] = first["rng_in"].copy()
    yield "reused-generator", 1, "Identical RNG inputs yield conflicting dropout masks.", repeated
