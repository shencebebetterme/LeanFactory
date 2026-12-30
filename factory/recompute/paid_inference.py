"""Join the nonce in each mined charge to a signed request, then replay the classifier and SSE."""
from collections import Counter
from copy import deepcopy

from .common import require


def fingerprint(t):
    envelope = deepcopy(t)
    bodies = Counter()
    for attempt in envelope["attempts"]:
        r = attempt["reply"]
        bodies[(r.pop("job"), tuple(r.pop("scores")))] += 1
    return envelope, bodies


def run(record):
    t = record.view
    invoice = t["terms"]
    require(all(invoice.values()) and invoice["payer"] != invoice["merchant"], "invoice")
    raw = record.raw
    for key in ("payer", "merchant", "asset"):
        require(raw["terms"][key] == f'0x{invoice[key]:040x}', "address projection")
    orders = {i["id"]: i for i in raw["intents"]}
    require(orders and all(orders) and len(orders) == len(t["intents"]), "commercial intent")
    authorization, first = {}, {}
    for a in t["attempts"]:
        auth, i = a["auth"], a["request"]["id"]
        require(a["request"] == orders.get(i) and auth["identifier"] == i, "payment identifier")
        require(auth["verified"] is True and auth["terms"] == invoice, "verified terms")
        n = auth["nonce"]
        require(n > 0 and n not in authorization, "authorization nonce")
        authorization[n] = i
        first.setdefault(i, n)
    require(list(first) == list(orders), "retry order")
    debits = {k: [] for k in orders}
    last = 0
    for c in t["charges"]:
        n = c["nonce"]
        require(c["block"] > last and c["terms"] == invoice and n in authorization, "mined charge")
        debits[authorization[n]].append(n)
        last = c["block"]
    require(sum(c["terms"]["amount"] for c in t["charges"]) == t["collected"], "balance delta")
    wrong = [k for k, ns in debits.items() if ns != [first[k]]]
    if not wrong:
        require([c["nonce"] for c in t["charges"]] == list(first.values()), "settlement order")
    require(raw["runs"] == t["jobs"] and [j["request"] for j in t["jobs"]] == t["intents"],
            "persisted result")
    require(len(raw["centers"]) == 3, "classifier shape")
    jobs, previous = {}, 0
    for j in t["runs"]:
        i = j["request"]["id"]
        require(j["job"] > previous and j["nonce"] == first[i], "execution identity")
        require(any(c["block"] == j["block"] and c["nonce"] == j["nonce"] for c in t["charges"]),
                "job receipt")
        previous = j["job"]
        x = j["request"]["features"]
        scores = []
        for c in raw["centers"]:
            require(len(x) == len(c) == 4 and all(0 <= z <= 127 for z in x + c), "feature shape")
            scores.append(sum((2 * a - b) * b for a, b in zip(x, c, strict=True)))
        require(j["output"] == dict(label=scores.index(max(scores)), scores=scores), "centroid scores")
        jobs[i] = j
    done, crossed = set(), []
    for a in t["attempts"]:
        i, r = a["request"]["id"], a["reply"]
        j = jobs[i]
        require(r["block"] == j["block"] and r["label"] == j["output"]["label"], "stream header")
        if r["done"]:
            done.add(i)
            if r["job"] != j["job"] or r["scores"] != j["output"]["scores"]:
                crossed.append(i)
        else:
            require(r["job"] == 0 and r["scores"] == [], "stream interruption")
    require(bool(crossed or wrong) == bool(record.status), "paid inference verdict")
    return dict(authorizations=len(authorization), payments=len(t["charges"]), collected=t["collected"],
                executions=len(jobs), completed=sorted(done), pending=sorted(orders.keys() - done),
                wrongDebits=wrong, crossedBodies=crossed)


def evaluate(records):
    facts = [run(row) for row in records]
    pairs = [[a.index, b.index] for a in records if not a.status
             for b in records if b.status and fingerprint(a.view) == fingerprint(b.view)]
    require(pairs, "matched bodies without matching routing")
    return dict(runs=facts, equalEnvelopeAndBodyMultiset=pairs)
