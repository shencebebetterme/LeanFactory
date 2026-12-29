"""Replay the recorded exchanges on CPU Gloo and compare worker slots to dense PyTorch.

Gloo replays the supplied wire inputs. The independent CPU calculation checks
their routing and counts incorrect slots, feature words, activations and gates.
"""
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

import torch
import torch.distributed as dist
import torch.nn.functional as F


def _tensor(values):
    return torch.tensor(values, dtype=torch.int64, device="cpu")


def _rank(rank, rendezvous):
    dist.init_process_group("gloo", rank=rank, world_size=2, init_method=rendezvous,
                            timeout=timedelta(seconds=15))
    try:
        for tag, events in json.load(sys.stdin).items():
            for i, event in enumerate(events):
                output = torch.empty(sum(event["recv"]), dtype=torch.int64, device="cpu")
                dist.all_to_all_single(output, _tensor(event["input"]), event["recv"], event["send"])
                if output.tolist() != event["output"]:
                    raise ValueError(f"{tag}: Gloo rank {rank}, exchange {i}")
    finally:
        dist.destroy_process_group()


def _gloo(records):
    # Keep native diagnostics out of the caller's stdout. Both peers have a hard timeout.
    with TemporaryDirectory() as tmp:
        def launch(rank):
            events = {t: d["transport"]["ranks"][rank]["events"] for t, d in records.items()}
            cmd = [sys.executable, "-I", "-B", str(Path(__file__).resolve()), str(rank),
                   (Path(tmp) / "store").as_uri()]
            result = subprocess.run(cmd, input=json.dumps(events), capture_output=True, text=True,
                                    timeout=60, env=dict(os.environ, GLOO_SOCKET_IFNAME="lo"))
            if result.returncode:
                raise RuntimeError(f"Gloo rank {rank}: {result.stderr[-1000:]}")

        with ThreadPoolExecutor(max_workers=2) as pool:
            list(pool.map(launch, range(2)))


def _measure(tag, doc, original):
    k, m = doc["k"], doc["perRank"]
    ranks = doc["transport"]["ranks"]
    if (doc["transport"]["group"] != [0, 1] or [r["rank"] for r in ranks] != [0, 1]
            or [len(rows) for rows in doc["workers"]] != [m, m]):
        raise ValueError(f"{tag}: expected two ordered ranks")
    chosen = _tensor(doc["scores"]).argsort(dim=1, descending=True, stable=True)[:, :k]
    ids = chosen.flatten()
    jobs = torch.arange(len(ids), device="cpu")
    src, dst = _tensor(doc["sources"]).repeat_interleave(k), ids // m
    counts = torch.bincount(2 * src + dst, minlength=4).reshape(2, 2)
    x = _tensor(doc["features"])
    layers = [row for rows in doc["workers"] for row in rows]
    if ([row["layer"] for row in layers] != doc["experts"] or
            any(len(row["slots"]) != doc["width"] for row in layers)):
        raise ValueError(f"{tag}: local parameters or row width")
    pairs = sorted(((i, s) for i, row in enumerate(layers) for s in row["slots"] if s is not None),
                   key=lambda pair: pair[1]["job"])
    if [i for i, _ in pairs] != ids.tolist() or [s["job"] for _, s in pairs] != jobs.tolist():
        raise ValueError(f"{tag}: wrong token or expert")
    offsets, features, hidden, values = [_tensor([s[key] for _, s in pairs])
                                         for key in ("offset", "features", "hidden", "value")]

    # Compute all token/expert pairs directly, independently of the packed rows.
    dense = torch.stack([F.relu(F.linear(x, _tensor(e["up"]), _tensor(e["bias"]))) @
                         _tensor(e["down"]) + e["shift"] for e in doc["experts"]], dim=1)
    reference = dense.gather(1, chosen)
    gates = _tensor(doc["gates"]).gather(1, chosen)
    weights = _tensor(doc["weights"]).view_as(gates)
    up, bias, down, shift = [_tensor([r["layer"][key] for r in layers])[ids]
                             for key in ("up", "bias", "down", "shift")]
    active = torch.relu(torch.bmm(up, features.unsqueeze(2)).squeeze(2) + bias)
    for h in (active, hidden):
        replies = (h * down).sum(1) + shift
        if not replies.equal(values) or not replies.equal(reference.flatten()):
            raise ValueError(f"{tag}: expert response changed")

    # Stable peer order on the wire is independent of physical padding and slot order.
    packet = torch.column_stack((jobs, ids % m, features))
    reply = torch.column_stack((jobs, values))
    wrong_offsets = 0
    wire = []
    for rank, part in enumerate(ranks):
        count, dispatch, back = part["events"]
        sent = torch.where(src == rank)[0]
        sent = sent[dst[sent].argsort(stable=True)]
        local = torch.where(dst == rank)[0]
        received = local[src[local].argsort(stable=True)]
        send, recv = counts[rank], counts[:, rank]
        if count["input"] != send.tolist() or count["output"] != recv.tolist():
            raise ValueError(f"{tag}: count exchange")
        splits = [([1, 1], [1, 1]), ((send * packet.size(1)).tolist(), (recv * packet.size(1)).tolist()),
                  ((recv * 2).tolist(), (send * 2).tolist())]
        for event, (outgoing, incoming) in zip(part["events"], splits, strict=True):
            if (event["op"], event["dtype"], event["send"], event["recv"]) != (
                    "all_to_all", "int64", outgoing, incoming):
                raise ValueError(f"{tag}: wrong operation, type or split")
        for event, data, outgoing, incoming in ((dispatch, packet, sent, received),
                                                 (back, reply, received, sent)):
            if (data[outgoing].flatten().tolist() != event["input"] or
                    data[incoming].flatten().tolist() != event["output"]):
                raise ValueError(f"{tag}: packet or reply mismatch")
        wire.append(_tensor(back["output"]).view(-1, 2))
        if not offsets[local].sort().values.equal(torch.arange(len(local), device="cpu")):
            raise ValueError(f"{tag}: missing or duplicate receive offset")
        gather = _tensor(dispatch["output"]).view(-1, packet.size(1))[offsets[local]]
        if not gather[:, 2:].equal(features[local]):
            raise ValueError(f"{tag}: gathered features differ")
        wrong_offsets += int((gather[:, 0] != local).sum())

    restored = torch.cat(wire).index_select(0, _tensor(doc["inverse"]))
    combined = (restored[:, 1].view_as(weights) * weights).sum(1)
    if (not restored.equal(reply) or values.tolist() != doc["restored"] or
            not combined.equal((reference * gates).sum(1)) or combined.tolist() != doc["combined"] or
            doc["combined"] != original["combined"] or doc["restored"] != original["restored"]):
        raise ValueError(f"{tag}: restoration or weighted sum changed")
    errors = dict(offsets=wrong_offsets, features=int((features != x[jobs // k]).sum()),
                  hidden=int((hidden != active).sum()), gates=int((weights != gates).sum()))
    return dict(jobs=len(jobs), combined=combined.tolist(), glooCalls=3,
                errors={key: value for key, value in errors.items() if value})


@torch.inference_mode()
def run(project: Path, records: dict[str, dict]) -> dict:
    expected = {"compact-slots": {}, "cross-offsets": {"offsets": 2},
                "reverse-hidden": {}, "erase-hidden": {"hidden": 1},
                "reverse-features": {}, "shift-packet": {"features": 3},
                "balance-gates": {}, "stale-gates": {"gates": 2}}
    if records.keys() != expected.keys():
        raise ValueError("expected all eight worker variants")
    main, alt = [json.loads((project / "examples" / name).read_bytes())
                 for name in ("workers.json", "workers-alt.json")]
    result = {}
    for tag, errors in expected.items():
        original = alt if tag in ("reverse-hidden", "erase-hidden") else main
        result[tag] = _measure(tag, records[tag], original)
        if result[tag]["errors"] != errors:
            raise ValueError(f"{tag}: unexpected discrepancies {result[tag]['errors']}")
    _gloo(records)
    return result


if __name__ == "__main__":
    _rank(int(sys.argv[1]), sys.argv[2])
