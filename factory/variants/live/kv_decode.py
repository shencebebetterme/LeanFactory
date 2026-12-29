"""Run clean CPU Llama schedules and replay the supplied operations on integer K/V.

The fresh cached and uncached passes are the reference. Faults are exercised
on the recorded grid. Logit comparisons use the recorded scores and the clean
passes only. Cache and context counts are individual K/V scalars, support
counts are per query and layer, and origins are per row and K/V tensor.
"""

from pathlib import Path
import runpy


# Which measurements should differ from the corresponding clean execution?
_DIFFERENCES = {
    "three-way-cycle": set(),
    "inverse-value-cycle": {"bad_gathers", "wrong_origins"},
    "split-append": set(),
    "double-identity": {"bad_gathers", "extra_calls"},
    "reverse-layers": set(),
    "stale-layer-order": {"cache_changes", "context_changes"},
    "masked-twin": set(),
    "masked-twin-read": {"support_changes"},
}


def _replay(tag, doc, clean):
    import torch

    def cells(sequence):
        # [slot, layer, K/V, channel], on the recorder's integer grid.
        return torch.tensor([[[p["key"], p["value"]] for p in cell] for cell in sequence],
                            dtype=torch.int64, device="cpu")

    # Two variants permute labels after capture. The model itself is unchanged.
    reverse = tag in ("reverse-layers", "stale-layer-order")
    if reverse:
        for source in clean["requests"]:
            for step in source["steps"]:
                step["kv"].reverse()
    if any(doc[k] != clean[k] for k in ("requests", "layers", "vocab", "headDim")):
        raise ValueError(f"{tag}: uncached Llama reference differs")
    sources = [cells(s["kv"] for s in source["steps"]) for source in clean["requests"]]
    survivor = clean["frames"][-1]["rows"][0]["request"]
    pad = clean["frames"][0]["width"] - clean["requests"][survivor]["prompt"]
    diff = dict(bad_gathers=0, wrong_origins=0, extra_calls=0, cache_changes=0,
                support_changes=0, context_changes=0, logit_changes=0)
    previous = None
    calls = logits = 0
    for frame, measured in zip(doc["frames"], clean["frames"], strict=True):
        rows = frame["rows"]
        cache = torch.stack([cells(r["cache"]) for r in rows])
        reference = torch.stack([cells(r["cache"]) for r in measured["rows"]])
        if reverse:
            reference = reference.flip(2)
        if cache.shape != reference.shape:
            raise ValueError(f"{tag}: cache shape differs")
        # Seed only the masked prefill slot. Later copies must survive the gathers.
        if previous is None and tag in ("masked-twin", "masked-twin-read"):
            if pad < 1:
                raise ValueError(f"{tag}: no masked slot")
            row = next(i for i, r in enumerate(rows) if r["request"] == survivor)
            reference[row, pad - 1] = reference[row, pad]

        native = measured["gathers"][::-1] if reverse else measured["gathers"]
        for layer, (operations, recorded) in enumerate(zip(frame["gathers"], native, strict=True)):
            for channel, key in enumerate(("key", "value")):
                actual = operations[key]
                expected = recorded[key]
                if len(actual) < len(expected):
                    raise ValueError(f"{tag}: missing {key} gather")
                calls += len(actual)
                diff["bad_gathers"] += actual != expected
                diff["extra_calls"] += len(actual) - len(expected)
                if previous is not None:
                    history = previous[:, :, layer, channel]
                    origins = torch.arange(len(history), device="cpu")
                    for indices in actual:
                        index = torch.tensor(indices, device="cpu")
                        history = history.index_select(0, index)
                        origins = origins.index_select(0, index)
                    parents = torch.tensor(expected[0], device="cpu")
                    diff["wrong_origins"] += int((origins != parents).sum())
                    fresh = reference[:, -frame["width"]:, layer, channel]
                    reference[:, :, layer, channel] = torch.cat((history, fresh), dim=1)
        diff["cache_changes"] += int((cache != reference).sum())

        for i, (row, target) in enumerate(zip(rows, measured["rows"], strict=True)):
            request = row["request"]
            if request != target["request"] or row["parent"] != target["parent"]:
                raise ValueError(f"{tag}: request or planned parent differs")
            for q, observed in zip(row["queries"], target["queries"], strict=True):
                if any(q[k] != observed[k] for k in ("token", "position", "slot")):
                    raise ValueError(f"{tag}: token or position differs")
                stop = q["position"] + 1
                step = clean["requests"][request]["steps"][stop - 1]
                if step["token"] != q["token"] or step["logits"] != observed["logits"]:
                    raise ValueError(f"{tag}: clean cached and uncached outputs differ")
                logits += len(step["logits"])
                pairs = zip(q["logits"], step["logits"], strict=True)
                diff["logit_changes"] += sum(a != b for a, b in pairs)
                support = observed["reads"][::-1] if reverse else observed["reads"]
                for layer, (slots, allowed) in enumerate(zip(q["reads"], support, strict=True)):
                    diff["support_changes"] += slots != allowed
                    context = cache[i, :, layer].index_select(0, torch.tensor(slots, device="cpu"))
                    prefix = sources[request][:stop, layer]
                    if context.shape != prefix.shape:
                        raise ValueError(f"{tag}: context extent differs")
                    diff["context_changes"] += int((context != prefix).sum())
        previous = cache

    if {key for key, value in diff.items() if value} != _DIFFERENCES[tag]:
        raise ValueError(f"{tag}: unexpected CPU replay differences {diff}")
    return dict(logits=logits, gather_calls=calls, **diff,
                same_events=not (diff["context_changes"] or diff["logit_changes"]))


def run(project: Path, records: dict[str, dict]) -> dict:
    if records.keys() != _DIFFERENCES.keys():
        raise ValueError("Expected all eight KV variants")
    capture = runpy.run_path(str(project / "scripts" / "capture_kv.py"))
    model = capture["make_model"]()
    result = {}
    for tag, doc in records.items():
        prompts = [[s["token"] for s in src["steps"][:src["prompt"]]] for src in doc["requests"]]
        plan = [(f["width"], [row["request"] for row in f["rows"]]) for f in doc["frames"]]
        clean = capture["observe"](model, prompts, plan)
        result[tag] = _replay(tag, doc, clean)
    return result
