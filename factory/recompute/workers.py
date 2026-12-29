"""Check the recorded peer segments, then recompute integer expert runs from source data.

Trust the source scores, features, gates and model. The check covers the
archived integer observations, excluding floating-point kernels and liveness.
"""

from .common import Record, require


def _dot(a, b):
    return sum(x * y for x, y in zip(a, b, strict=True))


def _pre_relu(layer, features):
    return [_dot(row, features) + bias for row, bias in zip(layer["up"], layer["bias"], strict=True)]


def _live(record):
    ranks = record.raw["transport"]["ranks"]
    for events in zip(*(r["events"] for r in ranks), strict=True):
        for source, tx in enumerate(events):
            require(sum(tx["send"]) == len(tx["input"]) and sum(tx["recv"]) == len(tx["output"]),
                    "split lengths")
            for dest, rx in enumerate(events):
                a, b = sum(tx["send"][:dest]), sum(rx["recv"][:source])
                n = tx["send"][dest]
                require(n == rx["recv"][source] and tx["input"][a:a+n] == rx["output"][b:b+n],
                        "peer segment mismatch")

    slots, wire = {}, []
    for r, w in zip(ranks, record.view["workers"], strict=True):
        packets = w["dispatch"]["output"]
        words = [v for p in packets for v in [p["job"], p["row"], *p["features"]]]
        require(words == r["events"][1]["output"], "receive packet projection")
        wire.extend(w["back"]["output"])
        for local, row in enumerate(w["rows"]):
            for c in row["slots"]:
                if c is not None:
                    require(c["job"] not in slots, "reused job")
                    slots[c["job"]] = w["rank"], local, row["layer"], c, packets[c["offset"]]
    doc = record.raw
    require(len(slots) == len(wire) == doc["k"] * len(doc["scores"]), "job coverage")
    require(sorted(doc["inverse"]) == list(range(len(wire))), "inverse permutation")
    require([wire[j] for j in doc["inverse"]] == [[j, y] for j, y in enumerate(doc["restored"])],
            "restored reply tags")
    return slots


def _compare(record, slots):
    doc = record.raw
    faults, restored, totals = {}, [], []
    for token, scores in enumerate(doc["scores"]):
        order = sorted(range(len(scores)), key=scores.__getitem__, reverse=True)
        x = doc["features"][token]
        total = 0
        for pos, expert in enumerate(order[:doc["k"]]):
            job = token * doc["k"] + pos
            rank, row, local_layer, cell, received = slots[job]
            layer = doc["experts"][expert]
            require((rank, row) == divmod(expert, doc["perRank"]) and layer == local_layer, "expert mapping")
            hidden = [max(0, z) for z in _pre_relu(layer, x)]
            y = _dot(hidden, layer["down"]) + layer["shift"]
            gate = doc["gates"][token][expert]
            restored.append(y)
            total += gate * y
            for field, ref in (("features", x), ("hidden", hidden), ("value", y)):
                if cell[field] != ref:
                    faults.setdefault(field, []).append(job)
            if received != dict(job=job, row=row, features=cell["features"]):
                faults.setdefault("receive", []).append(job)
            if gate != doc["weights"][job]:
                faults.setdefault("weight", []).append(job)
        totals.append(total)
    k = doc["k"]
    combined = [_dot(doc["weights"][j:j+k], doc["restored"][j:j+k]) for j in range(0, len(slots), k)]
    require(combined == doc["combined"], "recorded weighted sum")
    # The named result compares complete runs by unique job, omitting gather offsets and weights.
    holds = (totals == combined and restored == doc["restored"]
             and not faults.keys() & {"features", "hidden", "value"})
    return faults, holds, totals == combined


def evaluate(records: list[Record]) -> dict:
    expected = {3: {"features": [5], "receive": [5]}, 4: {"value": [5]}, 7: {"receive": [2, 3]},
                9: {"hidden": [2]}, 11: {"features": [2]}, 13: {"weight": [0, 1]}}
    inspected, rejections = [], []
    count = 0
    for record in records:
        slots = _live(record)
        count += len(slots)
        faults, holds, combined_ok = _compare(record, slots)
        i = record.index
        for field in ("features", "receive", "value", "hidden", "weight"):
            require(faults.get(field) == expected.get(i, {}).get(field),
                    f"unexpected jobs with mismatched {field} in R{i}")
        require(record.status == int(bool(faults)), "worker decision")
        if faults:
            rejections.append(dict(record=i, jobsByField=faults, resultHolds=holds,
                                   combinedMatches=combined_ok))
        if i in (1, 3):
            _, _, layer, cell, packet = slots[5]
            pre = _pre_relu(layer, cell["features"])
            require(pre == ([-10, 6] if i == 1 else [-9, 6]) and cell["value"] == -11, "inactive neuron")
            inspected.append(dict(record=i, received=packet["features"][0], consumed=cell["features"][0],
                                  preRelu=pre, response=cell["value"]))
    require([x["record"] for x in rejections if x["resultHolds"]] == [7, 13], "worker result projection")
    require([x["record"] for x in rejections if not x["combinedMatches"]] == [4], "worker totals")
    return dict(jobs=count, jobFive=inspected, rejections=rejections)
