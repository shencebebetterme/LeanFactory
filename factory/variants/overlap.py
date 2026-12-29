"""Counterfactual host orders over intact Gloo group recordings."""

from copy import deepcopy
from graphlib import CycleError, TopologicalSorter
import json
from pathlib import Path


def _status(doc):
    """Order host instruction boundaries and collective completions in one DAG.

    A post's entry must precede completion. A blocking instruction cannot
    leave before completion, even for the first attempt at a timed wait.
    The model holds recorded payloads and timeout budgets fixed.
    """
    graph = TopologicalSorter()
    for rank, stream in enumerate(doc["streams"]):
        required = [(g, i) for g, group in enumerate(doc["groups"]) if rank in group["group"]
                    for i in range(len(group["ranks"][0]["events"]))]
        posts = [(g, i) for op, g, i, *_ in stream if op in ("sync", "submit")]
        # Stable sorting lets groups interleave while preserving each group's FIFO.
        if sorted(posts, key=lambda key: key[0]) != required:
            return 1
        histories = {}
        for index, (op, g, i, *_) in enumerate(stream):
            before, after = (rank, index), (rank, index + 1)
            done = ("done", g, i)
            histories.setdefault(done, []).append(op)
            graph.add(after, before)
            if op in ("sync", "submit"):
                graph.add(done, before)
            if op != "submit":
                graph.add(after, done)
        if any(h not in (["sync"], ["submit", "wait"], ["submit", "timeout", "retry"])
               for h in histories.values()):
            return 1
    try:
        graph.prepare()
    except CycleError:
        return 1
    return 0


def cases(root: Path):
    def capture(stem):
        return json.loads((root / "examples" / (stem + ".json")).read_bytes())

    base = capture("overlap")
    alt = capture("overlap-alt")

    # The first two instructions on every rank are the two blocking gathers.
    ring = deepcopy(base)
    for rank, stream in enumerate(ring["streams"]):
        stream[:2] = sorted(stream[:2], key=lambda step: step[1] != rank)
    opened = deepcopy(ring)
    stream = opened["streams"][0]
    first, second = stream[:2]
    stream[:2] = [["submit", *first[1:]], second, ["wait", *first[1:]]]

    # A distinct group with the same members and wider captured buffers.
    twins = deepcopy(base)
    extra = len(twins["groups"])
    twins["groups"].append(deepcopy(alt["groups"][0]))
    for rank in twins["groups"][extra]["group"]:
        stream = twins["streams"][rank]
        stream.insert(0, ["sync", extra, 0])
        stream.append(["sync", extra, 1])
    crossed = deepcopy(twins)
    stream = crossed["streams"][0]
    stream[0], stream[1] = stream[1], stream[0]

    reverse = deepcopy(alt)
    for stream in reverse["streams"]:
        keys = sorted((g, i) for op, g, i in stream if op in ("sync", "submit"))
        stream[:] = [["submit", *k] for k in keys] + [["wait", *k] for k in reversed(keys)]
    duplicate = deepcopy(reverse)
    stream = duplicate["streams"][0]
    stream[-1] = stream[-2].copy()
    inverted = deepcopy(reverse)
    stream = inverted["streams"][0]
    stream[0], stream[1] = stream[1], stream[0]

    relay = deepcopy(capture("overlap-cycle"))
    stream = relay["streams"][2]
    stream[3], stream[4] = stream[4], stream[3]

    for tag, reason, doc in (
        ("deferred-gather", "Rank 0 defers its first gather wait and breaks the ring.", opened),
        ("same-members", "Both ranks enter the wider group before the original group.", twins),
        ("reverse-waits", "Each rank posts both rounds in order and waits in reverse.", reverse),
        ("early-relay", "Rank 2 posts both reductions before waiting, so even a hard wait can pass.", relay),
        ("gather-ring", "Each first gather needs a peer blocked in another gather.", ring),
        ("crossed-groups", "Two ranks enter the same two blocking groups in opposite orders.", crossed),
        ("duplicate-wait", "Rank 0 waits twice for one reduction and never waits for its gather.", duplicate),
        ("inverted-posts", "Rank 0 posts a reduction before the gather in the same group.", inverted),
    ):
        yield tag, _status(doc), reason, doc
