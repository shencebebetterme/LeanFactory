"""Rebuild the HF physical K/V lane rows from writes and whole-block copies.

Replay five recorded executions. Use a cold run of the same prompt to localize
stale K/V rows and compare the actual forward matrices against both releases.
Trust instrumentation, serial event order and quantized uncached references.
"""
from .common import Record, require, same


def _bf16(numerator, shift):
    # The model uses integers in [1, 64] scaled by exact negative powers of two.
    # Encode their leading one and at most six remaining bits without floats.
    top = numerator.bit_length() - 1
    return ((127 + top - shift) << 7) + (numerator << (7 - top)) - 128


def _projection_words(releases):
    first, second = releases
    require([first["version"], second["version"]] == [7, 8], "KV release pair")
    changes = {}
    for key, start in (("gate", 1), ("up", 33)):
        before, after = first[key], second[key]
        # The ramp starts at n/64. Each successive SGD step halves [4,1].
        for steps, words in ((1, before), (2, after)):
            expected = [_bf16(start + i, 6 + steps if i == 17 else 6) for i in range(32)]
            require(words == expected, "KV installed projection")
        changes[key] = [i for i, (x, y) in enumerate(zip(before, after, strict=True)) if x != y]
        # These positive normal BF16 words halve exactly by decreasing the exponent.
        require(len(before) == 32 and changes[key] == [17] and before[17] - after[17] == 128,
                "KV gate/up release delta")
    return changes


def _pool(record):
    layout = record.view["layout"]
    require(same(layout, record.raw["layout"]) and same(record.view["releases"], record.raw["releases"]),
            "KV model readback")
    page, width = layout["page"], layout["channels"]
    rows, cols = layout["projectionRows"], layout["projectionCols"]
    vocab = layout["vocabSize"]
    require((rows, cols, vocab) == (8, 4, 12), "KV model dimensions")
    require((page, width, layout["layers"], layout["first"], layout["count"]) == (4, 4, 2, 2, 6),
            "KV lane dimensions")
    lanes = 2 * layout["layers"]
    stride = lanes * page
    allowed = range(layout["first"], layout["first"] + layout["count"])
    memory, occupied, live = {}, set(), {}
    version = record.view["releases"][0]["version"]
    previous = None
    catalog = {r["version"]: r for r in record.view["releases"]}
    stale, copies, active, frames = [], [], [], []
    parameters, scores, greedy = [], [], []
    words = reads = writes = total_logits = 0

    def owners():
        return {block for table in live.values() for block in table}

    def discard(b):
        for addr in range(b * stride, (b + 1) * stride):
            memory.pop(addr, None)
        occupied.remove(b)

    def blocks(table):
        ids = [b["block"] for b in table]
        require(len(set(ids)) == len(ids) and set(ids) <= set(allowed), "KV block IDs")
        return ids

    for index, (e, decoded) in enumerate(zip(record.raw["events"], record.view["events"], strict=True)):
        op = decoded["op"]
        require(op == e["op"], "KV event kind")
        if op == "free":
            require(e["request"] in live, "KV unknown request")
            freed = live.pop(e["request"])
            for b in set(freed) - owners():
                if b * stride + page - 1 not in memory:
                    discard(b)
        elif op in ("reset", "evict"):
            require(not live, "KV nonempty drain")
            for b in list(occupied):
                discard(b)
        elif op == "load":
            require(not live and e["version"] in catalog and e["version"] > version, "KV reload while live")
            previous, version = version, e["version"]
        elif op == "fork":
            require(e["source"] in live and e["target"] not in live, "KV fork requests")
            parent = live[e["source"]]
            child = blocks(decoded["table"])
            require(parent[:-1] == child[:-1] and parent[-1] != child[-1], "KV fork private tail")
            copy = [[a, b] for a, b in zip(parent, child, strict=True) if a != b]
            require(copy == e["copies"], "KV fork mapping")
            for src, dst in copy:
                require(src in occupied and dst not in occupied, "KV fork allocation")
                occupied.add(dst)
                copies.append([src, dst])
                for row in range(stride):
                    old = src * stride + row
                    if old in memory:
                        _, model, adapter, context, cells = memory[old]
                        memory[dst * stride + row] = (index + 1, model, adapter, context, cells)
            live[e["target"]] = child
        else:
            f = decoded["frame"]
            v, past = f["view"], f["past"]
            require(op == "run" and v["version"] == version, "KV version publication")
            require(all(same(e[key], f[key]) for key in ("gate", "up", "logits", "reference", "fresh",
                                                          "reads", "writes", "past")) and
                    all(same(e[key], v[key]) for key in ("request", "version", "adapter", "tokens", "values")),
                    "KV run readback")
            req = v["request"]
            active.append(version)
            frames.append(e)
            for part in ("gate", "up"):
                matrix = f[part]
                require(len(matrix) == rows and all(len(row) == cols for row in matrix),
                        "KV forward projection shape")
                for i, row in enumerate(matrix):
                    for j, observed in enumerate(row):
                        offset = i * cols + j
                        installed = catalog[version][part][offset]
                        if observed != installed:
                            require(previous is not None and observed == catalog[previous][part][offset],
                                    "KV forward parameters outside both releases")
                            parameters.append(dict(event=index, request=req, projection=part, row=i, col=j,
                                                   version=version, previousVersion=previous,
                                                   installed=installed, observed=observed))
            require(all(0 <= x < vocab for x in v["tokens"]) and
                    len(f["logits"]) == len(e["reference"]) == vocab, "KV vocabulary")
            table = blocks(v["table"])
            n = len(v["tokens"])
            require(0 <= past < n and len(table) == (n + page - 1) // page, "KV frame length")
            if req in live:
                require(live[req] == table[:len(live[req])], "KV request continuation")
            live[req] = table
            expected = [b * stride + j for b in table for j in range(page)][:n]
            require(e["reads"] == expected, "KV read outside assigned block")
            require(e["writes"] == expected[past:], "KV write outside suffix")
            for i, (addr, row) in enumerate(zip(f["writes"], f["fresh"], strict=True), past):
                block, offset = divmod(addr, stride)
                if offset == 0:
                    require(block not in occupied, "KV premature physical reuse")
                    occupied.add(block)
                require(block in occupied and len(row) == lanes * width, "KV lane shape")
                born = index + 1 if not offset else memory[addr - 1][0]
                for k in range(lanes):
                    lane = addr + k * page
                    require(lane not in memory, "KV overwrite")
                    memory[lane] = (born, version, v["adapter"], v["tokens"][:i + 1],
                                    row[k * width:(k + 1) * width])
            for pos, (addr, values) in enumerate(zip(f["reads"], e["values"], strict=True)):
                row = []
                for k in range(lanes):
                    lane = addr + k * page
                    require(lane in memory, "KV uninitialized read")
                    born, model, adapter, context, cells = memory[lane]
                    require(born == v["table"][pos // page]["born"], "KV allocation generation")
                    require(adapter == v["adapter"] and context == v["tokens"][:pos + 1], "KV prefix")
                    if model != version and k == 0:
                        stale.append(dict(event=index, request=req, position=pos, slot=addr, block=addr // stride,
                                          born=born, storedVersion=model, requestedVersion=version))
                    row.extend(cells)
                require(values == row, "KV physical scatter/gather")
                words += len(row)
            actual, cold = f["logits"], e["reference"]
            for token, (got, wanted) in enumerate(zip(actual, cold, strict=True)):
                if got != wanted:
                    scores.append(dict(event=index, request=req, token=token, observed=got,
                                       reference=wanted, delta=got - wanted))
            greedy.append([actual.index(max(actual)), cold.index(max(cold))])
            total_logits += len(actual)
            reads += len(f["reads"])
            writes += len(f["writes"])
    violations = stale + parameters + scores
    require(not live and int(bool(violations)) == record.status, "KV disclosure status")
    require([f["request"] for f in frames] == [10, 11, 12] and copies == [[6, 5]], "KV fork history")
    require(active == [7, 7, 8], "KV forward release sequence")
    require((reads, words, total_logits) == (16, 256, 36), "KV observation counts")
    return dict(reads=reads, writes=writes, gatheredWords=words, logits=total_logits,
                forwardVersions=active, projectionWords=2 * rows * cols * len(active),
                projectionShape=[rows, cols], vocabSize=vocab, copies=copies, stale=stale,
                firstBad=min((v["event"] for v in violations), default=None),
                logitChanges=len(scores), logitDifferences=scores, greedyTokens=greedy,
                greedyChanges=sum(x != y for x, y in greedy), parameterDifferences=parameters), frames


def _compare_prefix(cold, exposed, page, width):
    """Recover every altered K/V coordinate in a replay against its cold peer."""
    require(same(cold[:-1], exposed[:-1]), "KV mismatched history before reload")
    a, b = cold[-1], exposed[-1]
    require(a["past"] == 0 and b["past"] == page and
            all(same(a[k], b[k]) for k in ("request", "version", "adapter", "tokens", "gate", "up")) and
            same(a["logits"], b["reference"]), "KV unmatched cold reference")
    result = []
    for pos, (fresh, reused) in enumerate(zip(a["values"], b["values"], strict=True)):
        for i, (expected, got) in enumerate(zip(fresh, reused, strict=True)):
            if got != expected:
                lane, channel = divmod(i, width)
                result.append(dict(position=pos, layer=lane // 2, side="KV"[lane % 2], channel=channel,
                                   slot=b["reads"][pos] + lane * page, observed=got, cold=expected))
    return result


def evaluate(records: list[Record]) -> dict:
    require([r.index for r in records] == [1, 2, 3, 4, 5] and all(r.original for r in records),
            "KV expected five original recordings")
    require([r.status for r in records] == [0, 0, 1, 1, 1], "KV recording outcomes")
    changes = [_projection_words(r.view["releases"]) for r in records]
    facts, frames = zip(*(_pool(r) for r in records))
    layout = records[0].view["layout"]
    page, width = layout["page"], layout["channels"]
    for r, calls, first, action in zip(records, frames, (1, 8, 1, 8, 1),
                                        ("reset", "evict", None, None, "reset"), strict=True):
        require(same(r.view["layout"], layout), "KV common pool layout")
        require([f["tokens"] for f in calls] ==
                [[first, 2, 3, 4, 5], [first, 2, 3, 4, 5, 6], [first, 2, 3, 4, 7]], "KV probe prompts")
        expected = ["run", "fork", "run", "free", "free"] + ([action] if action else [])
        require([e["op"] for e in r.raw["events"]] == expected + ["load", "run", "free"],
                "KV reload order")
    require([x["writes"] for x in facts] == [11, 11, 7, 7, 11], "KV write counts")
    require([x["firstBad"] for x in facts] == [None, None, 6, 6, 7], "KV failure locations")
    require([len(x["stale"]) for x in facts] == [0, 0, page, page, 0] and
            same(facts[2]["stale"], facts[3]["stale"]), "KV stale prefix")
    require([(p["position"], p["storedVersion"], p["requestedVersion"]) for p in facts[2]["stale"]] ==
            [(i, 7, 8) for i in range(page)], "KV prefix versions")

    # R3 and R4 both expose a v7 page to v8. Compare them against the
    # matching cold calls in R1 and R2. No greedy choice changes.
    require([x["logitChanges"] for x in facts] == [0, 0, 0, layout["vocabSize"], 0] and
            not any(x["greedyChanges"] for x in facts), "KV drift counts")
    drift = facts[3]["logitDifferences"]
    require([(x["event"], x["request"], x["token"]) for x in drift] ==
            [(6, 12, j) for j in range(layout["vocabSize"])], "KV drift coordinates")
    require(frames[0][-1]["reads"] == frames[2][-1]["reads"] and
            not _compare_prefix(frames[0], frames[2], page, width), "KV silent failure observations")
    changed = _compare_prefix(frames[1], frames[3], page, width)
    require([(x["position"], x["layer"], x["side"], x["channel"]) for x in changed] ==
            [(0, 1, lane, j) for lane in "KV" for j in range(width)], "KV drifted prefix coordinates")
    # Also pin the magnitudes on the recording's 1e-5 grid. Preserving
    # every changed coordinate alone could hide an edited score or K/V row.
    logit_l1 = sum(abs(x["delta"]) for x in drift)
    kv_l1 = sum(abs(x["observed"] - x["cold"]) for x in changed)
    require((logit_l1, kv_l1) == (3739, 40212), "KV drift magnitudes")

    # R5 reset successfully. Restore only the one mismatched word, then
    # compare every field against R1 to rule out a second competing change.
    require([len(x["parameterDifferences"]) for x in facts] == [0, 0, 0, 0, 1], "KV forward parameters")
    mismatch, = facts[4]["parameterDifferences"]
    require([mismatch[k] for k in ("event", "request", "projection", "row", "col", "version", "previousVersion")]
            == [7, 12, "up", 4, 1, 8, 7], "KV stale parameter location")
    good, stale = records[0].raw, records[4].raw
    events = stale["events"].copy()
    index, key = mismatch["event"], mismatch["projection"]
    matrix = [row.copy() for row in events[index][key]]
    matrix[mismatch["row"]][mismatch["col"]] = mismatch["installed"]
    events[index] = {**events[index], key: matrix}
    require(same(good, {**stale, "events": events}), "KV additional differences after parameter repair")
    return dict(replays=list(facts), changedProjectionWords=changes, equalLogitsR1R3=facts[0]["logits"],
                equalGatheredWordsR1R3=facts[0]["gatheredWords"], changedGatheredR2R4=changed,
                logitL1R2R4=logit_l1, gatheredL1R2R4=kv_l1,
                maxAbsLogitR2R4=max(abs(x["delta"]) for x in drift),
                singleParameterR1R5=mismatch)
