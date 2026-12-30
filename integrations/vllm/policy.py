"""Independent checks on a vLLM V1 single-group scheduler log and release order."""
from __future__ import annotations

from hashlib import sha256
import re

from factory.acceptance.protocol import digest, natural, require

VERSION = "0.21.0+cpu"
SLOT = ("request", "version", "tokens", "past")
RECEIPT = ("rank", "layer", "gateSha256", "upSha256")
ARRAYS = ("hit", "allocated", "table", "runningFree", "runningRefs", "releasedFree", "releasedRefs")
CALL = ("request", "tokens", "salt", "keys", "reset", "cleared", "past", "scheduled", *ARRAYS,
        "removed", "stored", "storedTokens", "parent", "indexed")


def fields(row, *keys):
    require(type(row) is dict and row.keys() == set(keys), "expected fields " + ", ".join(keys))


def array(xs, minimum=0, maximum=128):
    require(type(xs) is list and minimum <= len(xs) <= maximum, f"expected {minimum}..{maximum} entries")
    return xs


def ids(xs, minimum=0, maximum=128):
    for x in array(xs, minimum, maximum):
        natural(x, 31)


def profile(doc):
    name = doc["model"]
    require(type(name) is str and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._/@-]{0,127}", name),
            "invalid serving model label")
    digest(doc["manifestSHA256"])
    require(natural(doc["blockSize"], 8) in (4, 8, 16, 32, 64, 128), "unsupported full-attention block size")
    require(2 <= natural(doc["numBlocks"], 8) <= 128, "require 2..128 blocks including null block 0")


def plan(doc):
    fields(doc, "schema", "model", "manifestSHA256", "blockSize", "numBlocks", "requests")
    require(doc["schema"] == "vllm-prefix-order-v1", "expected vllm-prefix-order-v1")
    profile(doc)
    bs = doc["blockSize"]
    requests, releases = set(), {}
    for r in array(doc["requests"], 4, 64):
        fields(r, *SLOT)
        req, version, past = (natural(r[k], 31) for k in ("request", "version", "past"))
        ids(r["tokens"], 1, 256)
        n = len(r["tokens"])
        require(past < n and past % bs == 0 and n <= bs * (doc["numBlocks"] - 1),
                "expected a full-block prefix and room for at least one fresh token")
        require(req not in requests, "duplicate request ID")
        requests.add(req)
        require(not releases or version >= max(releases), "expected ordered release groups")
        if version not in releases:
            require(past == 0, "each release starts with a cold request")
            releases[version] = False
        releases[version] |= past > 0
    require(2 <= len(releases) <= 16 and all(releases.values()),
            "require 2..16 publications, each with a cold call and a prefix hit")
    return doc


# vLLM's sha256_cbor profile uses canonical CBOR over just these types.
# Re-encode locally so schedule keys are also checked without torch or cbor2.
def _head(major, n):
    if n < 24:
        return bytes([major * 32 + n])
    size = 1 if n < 256 else 2 if n < 65536 else 4
    return bytes([major * 32 + {1: 24, 2: 25, 4: 26}[size]]) + n.to_bytes(size, "big")


def _cbor(x):
    if x is None:
        return b"\xf6"
    if type(x) is int:
        return _head(0, x)
    if type(x) is bytes:
        return _head(2, len(x)) + x
    if type(x) is str:
        return _head(3, len(x)) + x.encode("ascii")
    return _head(4, len(x)) + b"".join(_cbor(v) for v in x)


def hashes(bs, tokens, salt):
    prev = sha256(_cbor("0")).digest()  # init_none_hash with PYTHONHASHSEED=0
    result = []
    for pos in range(0, len(tokens) - bs + 1, bs):
        extra = [salt] if pos == 0 and salt else None
        prev = sha256(_cbor((prev, tokens[pos:pos + bs], extra))).digest()
        result.append(prev.hex())
    return result


def validate(doc):
    fields(doc, "schema", "engine", "model", "manifestSHA256", "blockSize", "numBlocks",
           "initialFree", "windows")
    require(doc["schema"] == "vllm-prefix-schedule-v1" and doc["engine"] == VERSION,
            "expected the pinned vLLM scheduler profile")
    profile(doc)
    ids(doc["initialFree"])
    count = stamps = 0
    for frame in array(doc["windows"], 0, 16):
        fields(frame, "version", "shards", "calls")
        natural(frame["version"], 31)
        for r in array(frame["shards"], 0, 2048):
            fields(r, *RECEIPT)
            natural(r["rank"], 31)
            natural(r["layer"], 31)
            digest(r["gateSha256"])
            digest(r["upSha256"])
            stamps += 1
        for c in array(frame["calls"], 0, 64):
            count += 1
            fields(c, *CALL)
            for k in ("request", "past", "scheduled"):
                natural(c[k], 31)
            require(type(c["reset"]) is bool and type(c["cleared"]) is bool, "expected Boolean reset evidence")
            salt = c["salt"]
            require(salt is None or type(salt) is str and re.fullmatch(r"[A-Za-z0-9._-]{1,128}", salt),
                    "expected a public ASCII salt label or null")
            ids(c["tokens"], 1, 256)
            ids(c["storedTokens"], 0, 256)
            for k in ARRAYS:
                ids(c[k])
            for k in ("removed", "stored", "keys", "indexed"):
                for v in array(c[k]):
                    if k != "indexed" or v is not None:
                        digest(v)
            if c["parent"] is not None:
                digest(c["parent"])
            require(c["keys"] == hashes(doc["blockSize"], c["tokens"], salt),
                    "block hash disagrees with the recorded prompt, salt or seed")
    require(count <= 64 and stamps <= 2048, "schedule exceeds 64 calls or 2048 shard receipts")
    return doc


def run_pool(audit, *, links=None):
    """Replay the serialized full-attention pool. Keep original writers across touches."""
    bs = audit["blockSize"]
    initial = list(range(1, audit["numBlocks"]))
    queue = initial.copy()
    cells, domains = {}, {}
    stats = dict(calls=0, freshTokens=0, reusedTokens=0, hits=0, allocations=0, evictions=0,
                 resets=0, windows=[], firstPool=None, firstReuse=None, firstNamespace=None)
    if audit["initialFree"] != queue:
        stats["firstPool"] = {"kind": "pool", "field": "initialFree"}
    for window in audit["windows"]:
        version = window["version"]
        for c in window["calls"]:
            ordinal = stats["calls"]
            stats["calls"] += 1
            req, prompt, salt = c["request"], c["tokens"], c["salt"]
            if c["reset"]:
                cells.clear()
                domains.clear()
                stats["resets"] += 1
            prev = domains.setdefault(salt, version)
            if prev != version and stats["firstNamespace"] is None:
                stats["firstNamespace"] = dict(kind="namespace", request=req, version=version, prior=prev)
            # vLLM always schedules the last token. Only complete prior blocks can hit.
            hits = []
            for j, key in enumerate(c["keys"][:(len(prompt) - 1) // bs]):
                found = next((e for e in cells.values() if e["key"] == key), None)
                if found is None:
                    break
                hits.append(found["block"])
                if links is not None:
                    links.append(dict(call=ordinal, request=req, version=version, schedulerBlock=found["block"],
                                      index=j, writer=found["writer"], writerVersion=found["version"],
                                      prefixTokens=len(found["prefix"])))
                if (found["version"] != version or found["salt"] != salt or
                        found["prefix"] != prompt[:(j+1)*bs]) and stats["firstReuse"] is None:
                    stats["firstReuse"] = dict(kind="staleHit", call=ordinal, request=req, version=version,
                                               index=j, block=found["block"], writer=found["writer"],
                                               writerVersion=found["version"], prefixTokens=(j+1)*bs)
            after_touch = [b for b in queue if b not in hits]
            count = (len(prompt) + bs - 1) // bs - len(hits)
            allocated = after_touch[:count]
            table = hits + allocated
            removed = [cells.pop(b)["key"] for b in allocated if b in cells]
            stored = c["keys"][len(hits):]
            for i, (block, key) in enumerate(zip(allocated, stored), len(hits)):
                cells[block] = dict(block=block, key=key, writer=req, version=version, salt=salt,
                                    prefix=prompt[:(i+1)*bs])
            queue = after_touch[count:] + table[::-1]
            past = len(hits) * bs
            expected = dict(cleared=c["reset"], hit=hits, allocated=allocated, table=table, past=past,
                            scheduled=len(prompt)-past, runningFree=after_touch[count:],
                            runningRefs=[1]*len(table), releasedFree=queue, releasedRefs=[0]*len(table),
                            removed=removed, stored=stored, storedTokens=prompt[past:past+len(stored)*bs],
                            parent=c["keys"][len(hits)-1] if stored and hits else None,
                            indexed=[cells[b]["key"] if b in cells else None for b in initial])
            for k, value in expected.items():
                if c[k] != value and stats["firstPool"] is None:
                    stats["firstPool"] = dict(kind="pool", call=ordinal, request=req, field=k,
                                              expected=value, actual=c[k])
            if (count != len(allocated) or len(table) != len(set(table))) and stats["firstPool"] is None:
                stats["firstPool"] = dict(kind="pool", call=ordinal, request=req, field="capacity")
            stats["hits"] += len(hits)
            stats["evictions"] += len(removed)
            stats["allocations"] += len(allocated)
            stats["freshTokens"] += c["scheduled"]
            stats["reusedTokens"] += c["past"]
        stats["windows"].append(version)
    return stats


def decide(order, audit, manifest, report, stats):
    if not report["accepted"]:
        return dict(kind="handoff", first=report["first"], schedule=report["schedule"],
                    ranks=report["rankIssues"], staleAcks=report["staleAcks"])
    for key in ("firstPool", "firstReuse", "firstNamespace"):
        if stats[key] is not None:
            return stats[key]
    for k in ("model", "manifestSHA256", "blockSize", "numBlocks"):
        if order[k] != audit[k]:
            return dict(kind="profile", field=k, expected=order[k], actual=audit[k])
    if order["manifestSHA256"] != report["manifestSha256"]:
        return dict(kind="manifest", expected=order["manifestSHA256"], actual=report["manifestSha256"])
    calls = [dict(request=c["request"], version=w["version"], tokens=c["tokens"], past=c["past"])
             for w in audit["windows"] for c in w["calls"]]
    for i, (expected, actual) in enumerate(zip(order["requests"], calls)):
        if expected != actual:
            key = next(k for k in SLOT if expected[k] != actual[k])
            return dict(kind="request", index=i, field=key, expected=expected[key], actual=actual[key])
    if len(calls) != len(order["requests"]):
        return dict(kind="callCount", expected=len(order["requests"]), actual=len(calls))
    if stats["windows"] != report["versions"]:
        return dict(kind="versions", expected=report["versions"], actual=stats["windows"])
    for u, w in zip(manifest["releases"], audit["windows"], strict=True):
        observed = sum(c["scheduled"] for c in w["calls"])
        if observed != u["stop"] - u["start"]:
            return dict(kind="publicationCut", version=u["version"], expected=u["stop"]-u["start"],
                        actual=observed)
        expected = [dict(layer=entry["layer"], **rank)
                    for entry in report["coverage"] if entry["version"] == u["version"]
                    for s in entry["shards"] for rank in [{k: s[k] for k in ("rank", "gateSha256", "upSha256")}]]
        if w["shards"] != expected:
            i = next((i for i, pair in enumerate(zip(expected, w["shards"])) if pair[0] != pair[1]),
                     min(len(expected), len(w["shards"])))
            return dict(kind="receipt", index=i, version=w["version"],
                        expected=expected[i] if i < len(expected) else None,
                        actual=w["shards"][i] if i < len(w["shards"]) else None)
    return None
