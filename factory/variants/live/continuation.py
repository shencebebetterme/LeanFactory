"""Replay one shared CPU suffix and its rank-local AdamW steps from typed words.

Both histories are identical in each case. Recompute gradients from the common
checkpoint, sharing one backward pass across logical ranks in one process.
This tests local updates, with distributed transport and DCP loading excluded.
"""

from collections import Counter
from pathlib import Path
import runpy
import struct

import torch


def _double(bits):
    return struct.unpack("<d", bits.to_bytes(8, "little"))[0]


def _rng(base, patch):
    state = bytearray.fromhex(base)
    for offset, value in patch:
        state[offset] = value
    return torch.tensor(list(state), dtype=torch.uint8)


def _restore(rows, schedule):
    """Initialize a real AdamW and StepLR for one dense or sharded parameter set."""
    groups = [dict(params=[], lr=_double(lr), initial_lr=_double(initial))
              for lr, initial in zip(schedule["rates"], schedule["initial"], strict=True)]
    slots = {}
    for param, info, cells in rows:
        g = groups[info["group"]]
        opts = {k: _double(v) for k, v in info["options"].items()}
        if g["lr"] != opts["lr"]:
            raise ValueError("checkpoint group rate mismatch")
        g["params"].append(param)
        g.update(betas=(opts["beta1"], opts["beta2"]), eps=opts["eps"], weight_decay=opts["decay"])
        weight, first, second = torch.tensor(cells, dtype=torch.uint32).view(torch.float32).T
        with torch.no_grad():
            param.copy_(weight)
        slots[param] = dict(step=torch.tensor(info["step"], dtype=torch.float32),
                            exp_avg=first.contiguous(), exp_avg_sq=second.contiguous())
    opt = torch.optim.AdamW(groups, foreach=False, fused=False)
    opt.state.update(slots)
    scheduler = torch.optim.lr_scheduler.StepLR(opt, schedule["period"], _double(schedule["gamma"]))
    scheduler.load_state_dict(dict(last_epoch=schedule["epoch"], _step_count=schedule["calls"],
                                   _last_lr=[g["lr"] for g in groups]))
    return scheduler


def _dropout(x, frame, base, errors):
    incoming = _rng(base, frame["rng_in"])
    if not torch.equal(torch.get_rng_state(), incoming):
        errors["rngIn"] += 1
        # Also test the recorded incoming bytes independently of the running RNG.
        with torch.random.fork_rng(devices=[]):
            torch.set_rng_state(incoming)
            probe = torch.nn.functional.dropout(x, p=0.5)
            if probe.ne(0).int().flatten().tolist() != frame["mask"]:
                errors["maskFromRecordedState"] += 1
    dropped = torch.nn.functional.dropout(x, p=0.5)
    if dropped.ne(0).int().flatten().tolist() != frame["mask"]:
        raise ValueError("dropout mask disagrees with the uninterrupted generator")
    if not torch.equal(torch.get_rng_state(), _rng(base, frame["rng"])):
        errors["rngOut"] += 1
    return dropped


def _replay(api, doc):
    saved, log = doc["saved"], doc["reference"]
    if saved != doc["restored"] or log != doc["resumed"] or not log or saved["rng"]:
        raise ValueError("expected the same checkpoint and nonempty history on both branches")
    payload = doc["optimizer"]
    model = api["Tiny"]()
    dense = [(model.get_parameter(p["info"]["name"]), p["info"], p["cells"])
             for p in payload["saved"]]
    sched = _restore(dense, saved["schedule"])
    shards = [[] for _ in range(payload["world"])]
    links = []
    owners = {row["info"]["name"]: row for row in payload["saved"]}
    for item in payload["loaded"]:
        src = model.get_parameter(item["origin"])
        owner = owners.pop(item["origin"])
        mapping = [dict(rank=s["rank"], offset=s["offset"], count=len(s["cells"]))
                   for s in item["shards"]]
        if owner["info"] != item["info"] or mapping != owner["target"]:
            raise ValueError("shard layout or ownership mismatch")
        for shard in item["shards"]:
            part = torch.nn.Parameter(torch.empty(len(shard["cells"])))
            rank, start = shard["rank"], shard["offset"]
            shards[rank].append((part, item["info"], shard["cells"]))
            links.append((src, slice(start, start + len(part)), rank, part))
    if owners or any(not rows for rows in shards):
        raise ValueError("missing saved parameter or empty rank")
    workers = [_restore(rows, saved["schedule"]) for rows in shards]

    def cells(opt, p):
        slots = opt.state[p]
        return torch.stack((p.detach(), slots["exp_avg"], slots["exp_avg_sq"]), dim=1)

    def check_shards():
        if any(worker.state_dict() != sched.state_dict() for worker in workers):
            raise ValueError("rank-local StepLR state mismatch")
        for src, segment, rank, part in links:
            local_opt = workers[rank].optimizer
            if local_opt.state[part]["step"] != sched.optimizer.state[src]["step"]:
                raise ValueError("rank-local AdamW clock mismatch")
            local = cells(local_opt, part)
            full = cells(sched.optimizer, src)[segment]
            if not torch.equal(local.view(torch.int32), full.view(torch.int32)):
                raise ValueError(f"rank {rank} disagrees with dense AdamW")

    base = doc["rng_base"]
    torch.set_rng_state(_rng(base, []))
    order, cursor = saved["order"], saved["cursor"]
    data = torch.arange(1, 5 * len(order) + 1, dtype=torch.float32).reshape(-1, 5) / 32
    errors = Counter()
    check_shards()
    for frame in log:
        ids = order[cursor:cursor + saved["batch"]]
        cursor += len(ids)
        if ids != frame["ids"] or not ids:
            raise ValueError("unexpected sampled IDs")
        if cursor != frame["cursor"]:
            errors["cursor"] += 1
        dropped = _dropout(data[ids], frame, base, errors)

        opt = sched.optimizer
        opt.zero_grad(set_to_none=True)
        loss = model(dropped)
        loss.backward()
        grads = torch.cat([p.grad for p, _, _ in dense])
        if api["words"](loss) != [frame["loss"]] or api["words"](grads) != frame["gradients"]:
            raise ValueError("unexpected CPU loss or gradient")
        if [g["lr"] for g in opt.param_groups] != list(map(_double, frame["rates"])):
            raise ValueError("unexpected applied learning rate")
        for src, segment, _, part in links:
            part.grad = src.grad[segment].clone()
        for actor in [sched, *workers]:
            actor.optimizer.step()
            actor.step()
        check_shards()
        if [int(opt.state[p]["step"]) for p, _, _ in dense] != frame["steps"]:
            raise ValueError("unexpected AdamW clocks")
        state = sched.state_dict()
        if (state["last_epoch"], state["_step_count"]) != (frame["epoch"], frame["calls"]):
            raise ValueError("unexpected StepLR clocks")
        if sched.get_last_lr() != list(map(_double, frame["next_rates"])):
            errors["nextRates"] += 1
        actual = torch.cat([cells(opt, p) for p, _, _ in dense], dim=0)
        expected = torch.tensor(frame["cells"], dtype=torch.uint32)
        diffs = (actual.view(torch.uint32) != expected).sum(dim=0).tolist()
        if diffs[0] or diffs[1]:
            raise ValueError("unexpected weight or first moment")
        if diffs[2]:
            errors["secondMoment"] += diffs[2]
    if cursor != len(order):
        raise ValueError("incomplete epoch")
    return dict(steps=len(log), samples=cursor - saved["cursor"], ranks=len(workers),
                localSteps=len(log) * len(workers), cellUpdates=len(log) * len(actual), errors=dict(errors))


def run(project: Path, records: dict[str, dict]) -> dict:
    expected = {
        "after-decay": {}, "short-suffix": {}, "renumber-groups": {}, "wider-world": {},
        "missed-final-decay": {"nextRates": 1}, "rounded-cursor": {"cursor": 1},
        "split-second-moment": {"secondMoment": 1},
        "reused-generator": {"rngOut": 1, "rngIn": 1, "maskFromRecordedState": 1},
    }
    if records.keys() != expected.keys():
        raise ValueError("unexpected continuation cases")
    # Only the trusted fixture model and bit conversion helper are reused.
    api = runpy.run_path(str(project / "scripts" / "optimizer_capture.py"))
    with torch.random.fork_rng(devices=[]):
        result = {tag: _replay(api, records[tag]) for tag in expected}
    for tag, metrics in result.items():
        if metrics["errors"] != expected[tag]:
            raise ValueError(f"{tag}: unexpected CPU differences {metrics['errors']}")
    return result
