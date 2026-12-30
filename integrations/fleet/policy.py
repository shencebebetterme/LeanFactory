"""Compare independently planned requests, streamed weight bytes and mounted layer identities."""
from __future__ import annotations

import re

from factory.acceptance.protocol import digest, natural, numeral, require

SLOT = ("request", "version", "adapter", "past", "total", "tokens")
LAYER = ("layer", "width", "intermediate", "dtype", "gateSha256", "upSha256", "digest")
SHARD = ("rank", "gateSha256", "upSha256")


def plan(doc):
    require(type(doc) is dict and doc.keys() == {"schema", "model", "manifestSHA256", "requests"}
            and doc["schema"] == "rollout-fleet-v2", "expected a rollout-fleet-v2 order with token identities")
    require(type(doc["model"]) is str and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._/@-]{0,127}", doc["model"]),
            "invalid model name")
    digest(doc["manifestSHA256"])
    calls = doc["requests"]
    require(type(calls) is list and 1 <= len(calls) <= 64, "expected 1 to 64 planned launches")
    for item in calls:
        require(type(item) is dict and item.keys() == set(SLOT), "invalid request fields")
        for key in SLOT[:-1]:
            natural(item[key], 31)
        require(item["past"] < item["total"] <= 256, "invalid planned token count")
        require(type(item["tokens"]) is list and len(item["tokens"]) == item["total"],
                "expected the complete token sequence including reused tokens")
        for token in item["tokens"]:
            natural(token, 31)
    return doc


def literal(doc):
    plan(doc)
    rows = ",\n   ".join("⟨" + ", ".join(str(r[k]) for k in SLOT) + "⟩" for r in doc["requests"])
    return f'⟨{numeral(doc["model"])}, {int(doc["manifestSHA256"], 16)},\n  [{rows}]⟩'


def events(audit):
    for step in audit["steps"]:
        e = step["event"]
        if e["op"] == "run":
            yield {key: e[key] for key in SLOT if key != "total"} | {"total": len(e["tokens"])}


def mismatch(approved, manifest, handoff, audit, bindings):
    if approved["manifestSHA256"] != handoff["manifestSha256"]:
        return {"kind": "manifest", "expected": approved["manifestSHA256"], "actual": handoff["manifestSha256"]}
    calls = list(events(audit))
    planned = approved["requests"]
    for i, pair in enumerate(zip(planned, calls)):
        if pair[0] != pair[1]:
            return {"kind": "request", "index": i, "expected": pair[0], "actual": pair[1]}
    if len(planned) != len(calls):
        return {"kind": "callCount", "expected": len(planned), "actual": len(calls)}
    versions = [m["version"] for m in bindings["mounts"]]
    if versions != handoff["versions"]:
        return {"kind": "mountedVersions", "expected": handoff["versions"], "actual": versions}
    actual = [(m["version"], l) for m in bindings["mounts"] for l in m["layers"]]
    if len(actual) != len(handoff["coverage"]):
        return {"kind": "layers", "expected": len(handoff["coverage"]), "actual": len(actual)}
    for row, (version, layer) in zip(handoff["coverage"], actual, strict=True):
        context = {"version": version, "layer": layer["layer"]}
        for key in ("version", *LAYER):
            value = version if key == "version" else layer[key]
            if row[key] != value:
                return {"kind": "mountedLayer", **context, "field": key, "expected": row[key], "actual": value}
        if len(layer["shards"]) != handoff["world"]:
            return {"kind": "world", **context, "expected": handoff["world"], "actual": len(layer["shards"])}
        for sent, seen in zip(row["shards"], layer["shards"], strict=True):
            for key in SHARD:
                if sent[key] != seen[key]:
                    return {"kind": "mountedShard", **context, "rank": sent["rank"], "field": key,
                            "expected": sent[key], "actual": seen[key]}
    releases = {u["version"]: u for u in manifest["releases"]}
    start = 0
    for call in calls:
        u = releases.get(call["version"])
        stop = start + call["total"] - call["past"]
        if not (u and u["start"] <= start < stop <= u["stop"]):
            return {"kind": "publicationCut", **call, "start": start, "stop": stop,
                    "expected": [u["start"], u["stop"]] if u else None}
        start = stop
    if manifest["numTokens"] != start:
        return {"kind": "computedTokens", "expected": manifest["numTokens"], "actual": start}
    return None


def decide(approved, manifest, handoff, audit, bindings, monitor):
    if not handoff["accepted"]:
        return {"kind": "handoff", "position": handoff["first"], "ranks": handoff["rankIssues"],
                "staleAcks": handoff["staleAcks"], "schedule": handoff["schedule"]}
    if not monitor["accepted"]:
        return {"kind": "physical" if not monitor["physical"]["accepted"] else "forward",
                "physical": monitor["physical"], "bindings": monitor["binding"]}
    return mismatch(approved, manifest, handoff, audit, bindings)
