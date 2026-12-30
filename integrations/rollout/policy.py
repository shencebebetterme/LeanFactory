"""Decode the release owner’s plan and compare it to two independent recordings."""
from __future__ import annotations

from hashlib import sha256
import json
import re
from struct import pack


def require(condition, message):
    if not condition:
        raise ValueError(message)


def _pairs(entries):
    obj = dict(entries)
    require(len(entries) == len(obj), "duplicate JSON key")
    return obj


def _invalid(_):
    raise ValueError("expected integers in the evidence")


def decode(raw):
    obj = json.loads(raw.decode("utf-8"), object_pairs_hook=_pairs, parse_float=_invalid,
                     parse_constant=_invalid)
    require(type(obj) is dict, "expected a JSON object")
    return obj


def encode(value):
    return (json.dumps(value, sort_keys=True, ensure_ascii=True, indent=2, allow_nan=False) + "\n").encode()


def digest(raw):
    return sha256(raw).hexdigest()


def identity(plan, release):
    # Match the full Safetensors scan, independently of TP degree or request.
    raw = b"weight-sync-layer-v1\0BF16\0" + pack("<QQ", plan["rows"], plan["cols"])
    for part in ("gate", "up"):
        words = release[part]
        raw += sha256(pack(f"<{len(words)}H", *words)).digest()
    return dict(model=plan["model"], layer=plan["layer"], version=release["version"], weightsSHA256=digest(raw))


def _fields(obj, *keys):
    require(type(obj) is dict and obj.keys() == set(keys), "unexpected fields, expected " + ", ".join(keys))


def _nat(x, lo=0, hi=2**31 - 1):
    require(type(x) is int and lo <= x <= hi, f"expected an integer in [{lo}, {hi}]")


def _list(xs, lo, hi):
    require(type(xs) is list and lo <= len(xs) <= hi, f"expected a list of length {lo}..{hi}")


CALL_KEYS = ("request", "version", "adapter", "tokens", "past")


def check_plan(plan):
    """Reject impossible orders before any proof generation."""
    _fields(plan, "schema", "model", "layer", "world", "rows", "cols", "vocabSize", "page",
            "approved", "requests")
    require(plan["schema"] == "rollout-release-v1", "expected rollout-release-v1")
    require(type(plan["model"]) is str and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._/@-]{0,127}", plan["model"]),
            "expected an ASCII model identifier")
    _nat(plan["layer"], 0, 0)
    for key, upper in (("world", 16), ("rows", 512), ("cols", 128), ("vocabSize", 512), ("page", 128)):
        _nat(plan[key], 1, upper)
    rows, cols, world, page = (plan[k] for k in ("rows", "cols", "world", "page"))
    require(rows % world == 0 and rows // world <= 64 and rows * cols <= 512,
            "unsupported projection shape or TP degree")
    approved, requests = plan["approved"], plan["requests"]
    _list(approved, 2, 32)
    _list(requests, 3, 64)
    versions = []
    for release in approved:
        _fields(release, "version", "gate", "up")
        _nat(release["version"])
        versions.append(release["version"])
        for name in ("gate", "up"):
            _list(release[name], rows * cols, rows * cols)
            for word in release[name]:
                _nat(word, 0, 65535)
    require(versions == sorted(set(versions)), "approved versions must strictly increase")
    seen = []
    budget = len(approved) * rows * cols * 2
    for call in requests:
        _fields(call, *CALL_KEYS)
        for key in ("request", "version", "adapter"):
            _nat(call[key])
        _list(call["tokens"], 1, 128)
        budget += len(call["tokens"])
        _nat(call["past"], 0, len(call["tokens"]) - 1)
        for token in call["tokens"]:
            _nat(token, 0, plan["vocabSize"] - 1)
        if not seen or seen[-1] != call["version"]:
            seen.append(call["version"])
            require(call["past"] == 0, "first call of each publication must be cold")
    require(budget <= 4096 and seen == versions, "request schedule must cover the ordered release window")
    cold, warm = requests[-2:]
    require(cold["request"] != warm["request"] and cold["version"] == warm["version"] and
            cold["adapter"] == warm["adapter"] and cold["past"] == 0 and warm["past"] >= page and
            cold["tokens"][:page] == warm["tokens"][:page], "expected a cold/warm final request pair")


def plan_literal(plan):
    """Encode only vetted naturals and closed lists. No input text becomes Lean syntax."""
    def record(*fields):
        return "⟨" + ", ".join(map(str, fields)) + "⟩"

    def records(items, keys):
        return "[" + ",\n    ".join(record(*(item[k] for k in keys)) for item in items) + "]"

    check_plan(plan)
    return record(list(plan["model"].encode("ascii")),
                  *(plan[k] for k in ("layer", "world", "rows", "cols", "vocabSize", "page")),
                  records(plan["approved"], ("version", "gate", "up")), records(plan["requests"], CALL_KEYS))


def _flatten(matrix):
    return [word for row in matrix for word in row]


def from_frame(f):
    return dict(version=f["version"], gate=_flatten(f["gate"]), up=_flatten(f["up"]))


def installed(weights):
    """Reassemble each physical half from the workers, without reading trainer words."""
    s = weights["shape"]
    n = s["blockRows"]
    releases = []
    for f in weights["frames"]:
        workers = f["workers"]
        require([w["rank"] for w in workers] == list(range(s["world"])), "rank order")
        gate, up = [], []
        for w in workers:
            matrix = w["fused"]
            require(len(matrix) == 2 * n and all(len(row) == s["width"] for row in matrix),
                    "invalid fused parameter")
            gate.extend(_flatten(matrix[:n]))
            up.extend(_flatten(matrix[n:]))
        releases.append(dict(version=f["version"], gate=gate, up=up))
    return dict(projectionRows=s["world"] * n, projectionCols=s["width"], releases=releases)


def _difference(expected, observed, kind, shape):
    for index, actual in enumerate(observed):
        if index >= len(expected):
            return dict(kind=kind, index=index, extraVersion=actual["version"])
        intended = expected[index]
        if actual["version"] != intended["version"]:
            return dict(kind=kind, index=index, expectedVersion=intended["version"],
                        observedVersion=actual["version"])
        for part in ("gate", "up"):
            for offset, (x, y) in enumerate(zip(intended[part], actual[part], strict=True)):
                if x != y:
                    row, col = divmod(offset, shape["width"])
                    rank, local = divmod(row, shape["blockRows"])
                    return dict(kind=kind, index=index, version=actual["version"], projection=part,
                                row=row, col=col, rank=rank,
                                fusedRow=local + (shape["blockRows"] if part == "up" else 0),
                                expected=x, observed=y)
    return None


def assess(plan, weights, cache):
    """Called only after both local certificates accept. Lean rechecks the joint decision."""
    shape, layout = weights["shape"], cache["layout"]
    trained = [from_frame(f) for f in weights["frames"]]
    workers = installed(weights)
    require(trained == workers["releases"], "local weight proof disagrees with reconstructed rows")
    calls = [e for e in cache["events"] if e["op"] == "run"]
    used = []
    for f in calls:
        snapshot = from_frame(f)
        if not used or snapshot != used[-1]:
            used.append(snapshot)
    actual = [{k: f[k] for k in CALL_KEYS} for f in calls]
    details = dict(published=[x["version"] for x in trained], installed=[x["version"] for x in cache["releases"]],
                   consumed=[x["version"] for x in used], calls=[{k: f[k] for k in ("request", "version", "past")}
                                                               for f in calls],
                   ranks=list(range(shape["world"])), observedProjectionWords=sum(
                       len(r["gate"]) + len(r["up"]) for r in calls) * layout["projectionCols"])

    def answer(status, finding):
        return status, {**details, "finding": finding}

    dimensions = dict(world=shape["world"], rows=workers["projectionRows"], cols=workers["projectionCols"],
                      vocabSize=layout["vocabSize"], page=layout["page"])
    for key, value in dimensions.items():
        if plan[key] != value:
            return answer("refuted", dict(kind="profile", field=key, expected=plan[key], observed=value))
    for key, name in (("rows", "projectionRows"), ("cols", "projectionCols")):
        if plan[key] != layout[name]:
            return answer("refuted", dict(kind="cache_profile", field=key, expected=plan[key], observed=layout[name]))

    for expected, observed, kind in ((plan["approved"], trained, "trainer"),
                                      (workers["releases"], cache["releases"], "installation"),
                                      (cache["releases"], used, "consumption")):
        changed = _difference(expected, observed, kind, shape)
        if changed:
            return answer("refuted", changed)
    for i, call in enumerate(actual):
        if i >= len(plan["requests"]):
            return answer("refuted", dict(kind="unplanned_request", index=i, request=call["request"]))
        for key in CALL_KEYS:
            if call[key] != plan["requests"][i][key]:
                return answer("refuted", dict(kind="request", index=i, field=key, request=call["request"]))
    if (len(used) != len(plan["approved"]) or len(actual) != len(plan["requests"])):
        return answer("pending", dict(kind="incomplete", remainingCalls=len(plan["requests"]) - len(actual),
                                      remainingReleases=len(plan["approved"]) - len(used)))
    cold, warm = calls[-2:]
    page = layout["page"]
    if (cold["table"][0] != warm["table"][0] or cold["values"][:page] != warm["values"][:page]):
        return answer("refuted", dict(kind="canary_page", cold=cold["table"][0], warm=warm["table"][0]))
    block, born = warm["table"][0]
    details["canary"] = dict(writer=cold["request"], reader=warm["request"], version=warm["version"],
                             adapter=warm["adapter"], block=block, born=born, tokens=page)
    return answer("accepted", None)
