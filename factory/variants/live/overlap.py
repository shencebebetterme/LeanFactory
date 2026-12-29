"""Replay shared payloads once in safe groups. Only offline enumeration sees host orders.

gloo_rank_outputs counts matched per-rank events covered by a variant. These
counts overlap across variants. strict_orders ignores local protocol errors
and treats even the first timed wait as blocking, without predicting timeouts.
"""

from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from itertools import permutations
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory


_FAILURE = {
    "deferred-gather": None, "same-members": None, "reverse-waits": None, "early-relay": None,
    "gather-ring": "strict_orders", "crossed-groups": "strict_orders",
    "duplicate-wait": "handles", "inverted-posts": "fifo",
}


def _worker(rank, folder, plans):
    # No variant host program, waits, or operation choices reach the workers.
    import torch
    import torch.distributed as dist

    torch.set_num_threads(1)
    timeout = timedelta(seconds=20)
    dist.init_process_group("gloo", init_method=(folder / "store").as_uri(),
                            rank=rank, world_size=3, timeout=timeout)
    rows = []
    try:
        for members, inputs in plans:
            group = dist.new_group(members, backend="gloo", timeout=timeout)
            if rank not in members:
                rows.append(None)
                continue
            if dist.get_process_group_ranks(group) != members or members[dist.get_rank(group)] != rank:
                raise RuntimeError("unexpected Gloo rank mapping")
            gather, reduce = inputs[members.index(rank)]
            x = torch.tensor(gather, dtype=torch.int32)
            parts = [torch.empty_like(x) for _ in members]
            dist.all_gather(parts, x, group=group)
            y = torch.tensor(reduce, dtype=torch.int64)
            dist.all_reduce(y, op=dist.ReduceOp.SUM, group=group)
            rows.append(dict(rank=rank, events=[
                dict(op="all_gather", dtype="int32", input=x.tolist(), output=torch.cat(parts).tolist()),
                dict(op="all_reduce", dtype="int64", input=reduce, output=y.tolist()),
            ]))
    finally:
        dist.destroy_process_group()
    (folder / str(rank)).write_text(json.dumps(rows))


def _key(group):
    return json.dumps(group, sort_keys=True, allow_nan=False)


def _replay(project):
    # The two trusted fixtures contain the complete distinct payload set.
    groups = [group for stem in ("overlap", "overlap-alt")
              for group in json.loads((project / "examples" / (stem + ".json")).read_bytes())["groups"]]
    if len(groups) != 6 or len({_key(g) for g in groups}) != 6:
        raise ValueError("expected six distinct Gloo payloads")
    plans = []
    for group in groups:
        members = group["group"]
        inputs = [[event["input"] for event in row["events"]] for row in group["ranks"]]
        if (members not in ([0, 1], [1, 2], [0, 2]) or any(type(r) is not int for r in members)
                or len(inputs) != 2
                or any(len(pair) != 2 for pair in inputs)
                or len({len(x) for pair in inputs for x in pair}) != 1
                or any(not isinstance(x, list) or not x for pair in inputs for x in pair)
                or any(type(n) is not int or not -(2**31) <= n < 2**31
                       for pair in inputs for x in pair for n in x)):
            raise ValueError("unsafe Gloo input shapes or participants")
        plans.append((members, inputs))

    def launch(rank):
        command = [sys.executable, "-I", "-B", str(Path(__file__).resolve()), str(rank), str(folder)]
        proc = subprocess.run(command, input=json.dumps(plans), text=True, capture_output=True,
                              timeout=90, env=dict(os.environ, GLOO_SOCKET_IFNAME="lo"))
        if proc.returncode:
            raise RuntimeError(f"Gloo rank {rank} failed: {proc.stderr[-1000:]}")
        return json.loads((folder / str(rank)).read_bytes())

    with TemporaryDirectory() as tmp, ThreadPoolExecutor(max_workers=3) as pool:
        folder = Path(tmp).resolve()
        outputs = list(pool.map(launch, range(3)))
    measured = {}
    for i, (members, _) in enumerate(plans):
        rows = [outputs[r][i] for r in members]
        actual = dict(version=1, group=members, ranks=rows)
        if _key(actual) != _key(groups[i]):
            raise ValueError(f"Gloo replay differs from trusted group {i}")
        measured[_key(actual)] = sum(len(row["events"]) for row in rows)
    return measured


def _offline(doc):
    """Count strict completion orders independently of FIFO and handle validity."""
    streams, groups = doc["streams"], doc["groups"]
    if len(streams) != 3 or len(groups) not in (3, 4):
        raise ValueError("expected three ranks and six or eight calls")
    calls = [(g, i) for g in range(len(groups)) for i in range(2)]
    transitions = {("new", "sync"): "done", ("new", "submit"): "open",
                   ("open", "wait"): "done", ("open", "timeout"): "pending",
                   ("pending", "retry"): "done"}
    handles = fifo = True
    for rank, stream in enumerate(streams):
        posts = {g: [] for g, group in enumerate(groups) if rank in group["group"]}
        state = {k: "new" for k in calls if k[0] in posts}
        for op, g, i, *extra in stream:
            if type(g) is not int or type(i) is not int or (g, i) not in state:
                raise ValueError("invalid participant or call")
            if op == "timeout":
                if len(extra) != 1 or type(extra[0]) is not int or extra[0] <= 0:
                    raise ValueError("invalid timeout")
            elif extra or op not in ("sync", "submit", "wait", "retry"):
                raise ValueError("invalid host operation")
            state[g, i] = transitions.get((state[g, i], op), "invalid")
            if op in ("sync", "submit"):
                posts[g].append(i)
        handles &= all(s == "done" for s in state.values())
        fifo &= all(rounds == [0, 1] for rounds in posts.values())

    def feasible(order):
        # Every post must be reachable before its completion. Treat each first
        # wait, including a recorded timeout, as a hard gate on later posts.
        position = {k: i for i, k in enumerate(order)}
        for stream in streams:
            gate = -1
            for op, g, i, *_ in stream:
                t = position[g, i]
                if op in ("sync", "submit") and t <= gate:
                    return False
                if op != "submit":
                    gate = max(gate, t)
        return True

    count = sum(map(feasible, permutations(calls)))
    return dict(strict_orders=count, handles=handles, fifo=fifo, accepted=handles and fifo and count > 0)


def run(project: Path, records: dict[str, dict]) -> dict:
    if records.keys() != _FAILURE.keys():
        raise ValueError("expected eight overlap variants")
    measured = _replay(project)
    report = {}
    for tag, failure in _FAILURE.items():
        doc = records[tag]
        keys = [_key(g) for g in doc["groups"]]
        if doc["format"] != "gloo-overlap-v1" or not set(keys) <= measured.keys():
            raise ValueError(f"{tag} contains an unverified group or format")
        stats = _offline(doc)
        failed = [field for field in ("strict_orders", "handles", "fifo") if not stats[field]]
        if failed != ([failure] if failure else []):
            raise ValueError(f"{tag} unexpectedly failed {failed}")
        report[tag] = dict(gloo_rank_outputs=sum(measured[k] for k in keys), **stats)
    return report


if __name__ == "__main__":
    _worker(int(sys.argv[1]), Path(sys.argv[2]), json.load(sys.stdin))
