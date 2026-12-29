"""Check named CPU shards, sample order, StepLR clocks and repeatability of recorded transitions.

Trust the captured gradients and masks. These checks do not execute AdamW or the CPU generator.
"""

from struct import unpack

from .common import Record, require, same


def _placement(opt):
    # Address each scalar by source name, rank and global coordinate.
    target = sorted((p["info"]["name"], t["rank"], j, p["cells"][j])
                    for p in opt["saved"] for t in p["target"]
                    for j in range(t["offset"], t["offset"] + t["count"]))
    placed = sorted((p["origin"], t["rank"], t["offset"] + j, cell)
                    for p in opt["loaded"] for t in p["shards"]
                    for j, cell in enumerate(t["cells"]))
    require(target == placed, "shard contents disagree with named target")
    saved = {p["info"]["name"]: p["info"] for p in opt["saved"]}
    require(all(p["info"] == saved.get(p["origin"]) for p in opt["loaded"]), "optimizer metadata")
    return len(target)


def _float(word):
    return unpack("<d", word.to_bytes(8, "little"))[0]


def _inspect(record):
    raw = record.raw
    params = raw["optimizer"]["saved"]
    beta = [p["info"]["options"]["beta2"] for p in params for _ in p["cells"]]
    faults, draws, moments = set(), {}, {}
    for side, branch in (("saved", "reference"), ("restored", "resumed")):
        state = raw[side]
        clock = state["schedule"]
        gamma = _float(clock["gamma"])
        require(gamma == 0.5, "unexpected StepLR gamma")
        cursor = state["cursor"]
        prior = [c[2] for p in params for c in p["cells"]]
        for step, frame in enumerate(raw[branch]):
            ids = state["order"][cursor:cursor + state["batch"]]
            require(ids and same(ids, frame["ids"]), "sampler order")
            cursor += len(ids)
            if frame["cursor"] != cursor:
                faults.add("cursor")
            epoch = clock["epoch"] + step
            require((frame["epoch"], frame["calls"]) == (epoch + 1, epoch + 2), "scheduler clock")
            for tick, key in ((epoch, "rates"), (epoch + 1, "next_rates")):
                factor = gamma ** (tick // clock["period"])
                want = [_float(r) * factor for r in clock["initial"]]
                if want != [_float(r) for r in frame[key]]:
                    require(key == "next_rates", "applied learning rate")
                    faults.add("nextRates")

            # Use all 5,056 incoming generator bytes, packed as words in the compiled view.
            rng = record.view[branch][step]["rng_in"]
            width = 5 * len(ids)
            require(len(rng) == 79 and len(frame["mask"]) == width, "draw dimensions")
            draws.setdefault((tuple(rng), width), set()).add(tuple(frame["mask"]))
            values = [cell[2] for cell in frame["cells"]]
            for old, grad, b, v in zip(prior, frame["gradients"], beta, values, strict=True):
                moments.setdefault((old, grad, b), set()).add(v)
            prior = values
        require(cursor == len(state["order"]), "sampler suffix incomplete")
    if any(len(v) > 1 for v in draws.values()):
        faults.add("dropoutMask")
    for words in moments.values():
        if len(words) > 1:
            faults.add("secondMoment")
    return sorted(faults)


def _changes(raw):
    counts = []
    for a, b in zip(raw["reference"], raw["resumed"], strict=True):
        pairs = list(zip(a["cells"], b["cells"], strict=True))
        counts.append([sum(x[j] != y[j] for x, y in pairs) for j in range(3)])
    return counts


def evaluate(records: list[Record]) -> dict:
    controls, conflicts = {}, {}
    checked = 0
    for record in records:
        raw = record.raw
        checked += _placement(raw["optimizer"])
        changed = [key for key in raw["saved"] if raw["saved"][key] != raw["restored"][key]]
        if changed:
            controls[f"r{record.index}"] = changed
        issues = _inspect(record)
        if issues:
            require(same(raw["reference"], raw["resumed"]), "expected an error shared by both histories")
            conflicts[f"r{record.index}"] = issues

    require(controls == dict(r3=["rng"], r4=["cursor"], r5=["order"], r6=["schedule"]),
            "restore differences")
    require(conflicts == dict(r8=["nextRates"], r10=["cursor"], r12=["secondMoment"], r14=["dropoutMask"]),
            "unexpected shared history conflicts")
    drift = _changes(records[2].raw)[0]
    late = records[5].raw
    delayed = _changes(late)
    equal_rates = [f["rates"] == g["rates"] for f, g in zip(late["reference"], late["resumed"], strict=True)]
    require(drift == [17, 17, 17], "R3 dropout drift")
    require(delayed == [[0, 0, 0], [17, 0, 0], [17, 14, 14]], "R6 optimizer drift")
    require(equal_rates == [True, False, True], "R6 applied rate differences")
    return dict(checkedShardCells=checked, changedCheckpointFields=controls, sharedHistoryConflicts=conflicts,
                r3FirstWeightDifferences=drift[0], r6EqualAppliedRates=equal_rates,
                r6WeightDifferences=[x[0] for x in delayed], r6FirstMomentDifferences=[x[1] for x in delayed],
                r6SecondMomentDifferences=[x[2] for x in delayed])
