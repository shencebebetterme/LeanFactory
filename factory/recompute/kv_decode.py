"""Compare captured and derived KV events on the recorded integer grid.

Trust request IDs, uncached references and observed calls. This does not run attention.
"""

from .common import Record, require


def _gathers(trace):
    """Follow each actual index vector back to the previous request IDs."""
    previous, errors = [], []
    for frame in trace["frames"]:
        ids = [row["request"] for row in frame["rows"]]
        expected_calls = 1 if previous else 0
        for layer, gather in zip(range(trace["layers"]), frame["gathers"], strict=True):
            for kind in ("key", "value"):
                calls = gather[kind]
                owners = previous
                for indices in calls:
                    owners = [owners[j] for j in indices]
                if len(calls) != expected_calls or (previous and owners != ids):
                    errors.append((layer, kind, len(calls), owners))
        previous = ids
    return errors


def _events(trace):
    """Compare the address list and the actual values read through it separately."""
    timeline = [[] for _ in trace["requests"]]
    for frame in trace["frames"]:
        for row in frame["rows"]:
            timeline[row["request"]].extend((q, row["cache"]) for q in row["queries"])

    logits = changes = greedy = positions = contexts = 0
    masks = []
    for source, events in zip(trace["requests"], timeline, strict=True):
        pad = trace["frames"][0]["width"] - source["prompt"]
        for n, (step, (q, cache)) in enumerate(zip(source["steps"], events, strict=True)):
            require(q["token"] == step["token"] and q["slot"] == pad + n, "KV token or physical slot")
            positions += q["position"] != n
            observed, expected = q["logits"], step["logits"]
            logits += len(observed)
            changes += sum(x != y for x, y in zip(observed, expected, strict=True))
            greedy += observed.index(max(observed)) != expected.index(max(expected))
            for layer, addresses in zip(range(trace["layers"]), q["reads"], strict=True):
                if [j - pad for j in addresses] != list(range(n + 1)):
                    masks.append((layer, n, pad, addresses))
                prefix = [s["kv"][layer] for s in source["steps"][:n + 1]]
                contexts += [cache[j][layer] for j in addresses] != prefix
    return dict(logits=logits, logitChanges=changes, greedy=greedy, positions=positions,
                contexts=contexts, masks=masks)


def evaluate(records: list[Record]) -> dict:
    stats = {r.index: _events(r.raw) for r in records}
    routes = {r.index: bad for r in records if (bad := _gathers(r.view))}

    def nonzero(field):
        return {i: s[field] for i, s in stats.items() if s[field]}

    skipped = [(1, kind, 0, [0, 1]) for kind in ("key", "value")]
    identity = [(1, kind, 1, [0, 1]) for kind in ("key", "value")]
    require(routes == {3: skipped, 7: skipped, 8: identity, 10: [(1, "value", 1, [2, 0, 1])],
                       12: [(0, "key", 2, [1, 0])]}, "KV gather identities")
    masks = nonzero("masks")
    require(set(masks) == {4, 16} and len(masks[4]) == 4 and
            masks[16] == [(1, 5, 1, [0, 2, 3, 4, 5, 6])], "KV support addresses")
    contexts, positions, changes = nonzero("contexts"), nonzero("positions"), nonzero("logitChanges")
    require(contexts == {3: 5, 4: 5, 5: 8, 14: 2}, "KV layer contexts")
    require(positions == {5: 4}, "KV rotary positions")
    require(changes == {3: 40, 4: 22} and not nonzero("greedy"), "KV recorded logits")
    unequal = set(positions) | set(contexts) | set(changes)
    refused = unequal | set(routes) | set(masks)
    require(all(r.status == int(r.index in refused) for r in records), "KV verdicts")
    derived = sum(stats[r.index]["logits"] for r in records if not r.original)
    require(derived == 544 and stats[3]["logits"] == 80, "KV logit counts")
    return dict(staleLogits=stats[3]["logits"], staleChanges=changes[3],
                greedyChanges=sum(s["greedy"] for s in stats.values()), derivedLogits=derived,
                gatherErrorRecords=sorted(routes), maskErrorRecords=sorted(masks),
                unequalEventRecords=sorted(unequal), equalEventsDespiteRefusal=sorted(refused - unequal))
