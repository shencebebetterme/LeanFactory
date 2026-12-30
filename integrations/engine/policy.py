"""Strict, torch-free decoding and independent checks of completed CPU generations."""
from __future__ import annotations

import re
import struct

from factory.acceptance.protocol import digest, natural, require, sha
from integrations.vllm.policy import RECEIPT, array, fields, ids


def scores(raw, width):
    """Interpret exact finite little-endian BF16 bits. Equal scores choose the first ID."""
    require(type(raw) is str and len(raw) == 4*width and re.fullmatch("[0-9a-f]+", raw),
            "expected a complete BF16 logits row")
    body = bytes.fromhex(raw)
    values = []
    for word, in struct.iter_unpack("<H", body):
        magnitude = word & 0x7fff
        require(magnitude < 0x7f80, "non-finite logits")
        values.append(-magnitude if word & 0x8000 else magnitude)
    return dict(scores=sha(body), top=values.index(max(values)))


def phase(p, width):
    fields(p, "ids", "positions", "length", "table", "slots", "shards", "before", "after", "bf16le")
    for key in ("ids", "positions", "table", "slots"):
        ids(p[key], 1, 64)
    natural(p["length"], 31)
    for key in ("before", "after"):
        for stamp in array(p[key], 0, 32):
            digest(stamp)
    for r in array(p["shards"], 0, 32):
        fields(r, *RECEIPT)
        for key in ("rank", "layer"):
            natural(r[key], 31)
        digest(r["gateSha256"])
        digest(r["upSha256"])
    return dict(p, **scores(p["bf16le"], width))


def decode(doc, order, pin, live):
    fields(doc, "schema", "model", "orderSHA256", "vocabulary", "prefixCaching", "runs")
    require(doc["schema"] == "vllm-generation-v1" and doc["prefixCaching"] is live and
            doc["model"] == order["model"] and doc["orderSHA256"] == pin, "wrong engine, model or order")
    width = natural(doc["vocabulary"], 17)
    require(2 <= width <= 65536 and all(max(c["tokens"]) < width for c in order["requests"]),
            "invalid vocabulary")
    rows = []
    for r in array(doc["runs"], 4, 4):
        fields(r, "request", "prompt", "version", "cached", "schedule", "output", "table",
               "finished", "reason", "capped", "prefill", "decode", "final")
        for key in ("request", "version", "cached"):
            natural(r[key], 31)
        for key in ("prompt", "schedule", "table", "output"):
            ids(r[key], 0, 64)
        for stamp in array(r["final"], 0, 32):
            digest(stamp)
        require(type(r["finished"]) is bool and type(r["capped"]) is bool
                and r["reason"] in ("length", "stop", "abort", "error", None), "unexpected completion status")
        rows.append(dict(r, prefill=phase(r["prefill"], width), decode=phase(r["decode"], width)))
    return rows


def deltas(pairs):
    def changed(x, y):
        return sum(x[i:i+4] != y[i:i+4] for i in range(0, len(x), 4))

    result = []
    for live, cold in pairs:
        rows = max(len(live["final"]), len(cold["final"]))
        result.append(dict(request=live["request"], version=live["version"], cached=live["cached"],
                           scheduled=live["schedule"], table=live["table"], output=live["output"],
                           reference=cold["output"],
                           changedLayers=[i for i in range(rows) if live["final"][i:i+1] != cold["final"][i:i+1]],
                           changedLogits=[changed(live[k]["bf16le"], cold[k]["bf16le"]) for k in ("prefill", "decode")]))
    return result


def mismatches(window, call, live, cold):
    v, shards, req = window["version"], window["shards"], call["request"]
    prompt = call["tokens"]
    n = len(prompt)
    if not 33 <= n <= 62:
        yield "length"
    for source, r, rid, past in (("live", live, req, call["past"]), ("cold", cold, req % 2, 0)):
        table, final = r["table"], r["final"]
        wanted = dict(request=rid, version=v, prompt=prompt, cached=past, schedule=[n-past, 1],
                      finished=True, capped=True, reason="length",
                      output=[r["prefill"]["top"], r["decode"]["top"]])
        for key, value in wanted.items():
            if r[key] != value:
                yield f"{source}.{key}"
        if (len(table) != 2 or len(set(table)) != 2 or not all(0 < b < 12 for b in table) or
                source == "live" and table != call["table"]):
            yield f"{source}.table"
            return
        if len(final) != len(shards):
            yield f"{source}.final"
        for step, tokens, start, length in (("prefill", prompt[past:], past, n),
                                             ("decode", [r["prefill"]["top"]], n, n+1)):
            positions = list(range(start, length))
            slots = [32*table[i//32] + i % 32 for i in positions]
            wanted = dict(ids=tokens, positions=positions, length=length, table=table, slots=slots, shards=shards,
                          before=final if start else [], after=final)
            for key, value in wanted.items():
                if r[step][key] != value:
                    yield f"{source}.{step}.{key}"
    if live["final"] != cold["final"]:
        yield "reference.kv"
    for step in "prefill", "decode":
        if live[step]["scores"] != cold[step]["scores"]:
            yield f"reference.{step}.scores"
    if live["output"] != cold["output"]:
        yield "reference.output"


def diagnose(audit, pairs, links):
    """Only reached after the release and V1 pool pass their independent checks."""
    windows = audit["windows"]
    if (audit["blockSize"] != 32 or audit["numBlocks"] != 12 or len(windows) != 2
            or windows[0]["shards"] == windows[1]["shards"]):
        return dict(kind="profile")
    calls = [(w, c) for w in windows for c in w["calls"]]
    if [c["request"] for _, c in calls] != [0, 1, 2, 3] or any(
            len(w["shards"]) < 2 or any(s["rank"] != 0 for s in w["shards"]) or
            [c["past"] for c in w["calls"]] != [0, 32] or w["calls"][0]["tokens"] == w["calls"][1]["tokens"]
            for w in windows):
        return dict(kind="profile")
    for (w, c), (live, cold) in zip(calls, pairs, strict=True):
        problem = next(mismatches(w, c, live, cold), None)
        if problem:
            return dict(kind="generation", request=c["request"], version=w["version"], field=problem)
    for hit in links:
        src, dst = (pairs[hit[k]][0] for k in ("writer", "request"))
        if src["final"] != dst["prefill"]["before"]:
            return dict(kind="payload", writer=src["request"], request=dst["request"])
    return None
