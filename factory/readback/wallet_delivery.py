"""Read a schema-checked wallet trace. Hex strings denote unsigned quantities or fixed-width bytes."""


def project(doc: dict) -> dict:
    # The version tag selects the schema but is absent from the Lean trace.
    if doc["profile"] != "wallet-delivery/1":
        raise ValueError("unsupported wallet delivery profile")

    def normalize(x):
        if isinstance(x, dict):
            return {k: normalize(v) for k, v in x.items()}
        if isinstance(x, list):
            return [normalize(v) for v in x]
        if isinstance(x, str) and x.startswith("0x"):
            return int(x, 16)
        return x

    return {key: normalize(value) for key, value in doc.items() if key != "profile"}


def reconstruct(value: dict) -> dict:
    def calls(rows):
        return [dict(item=c["item"], units=c["units"]) for c in rows]

    def state(s):
        return dict(nonce=s["nonce"], total=s["total"], credits=calls(s["credits"]))

    def point(p):
        return dict(height=p["number"], hash=p["hash"], state=state(p["state"]))

    def position(p, key="transactionHash"):
        return dict(height=p["blockNumber"], blockHash=p["blockHash"],
                    index=p["transactionIndex"], txHash=p[key])

    def optional(p):
        return None if p is None else ("some", position(p))

    def event(e):
        return dict(location=position(e), index=e["logIndex"], removed=e["removed"],
                    address=e["address"], topics=list(e["topics"]), data=e["data"])

    def receipt(r):
        return dict(location=position(r), sender=r["from"], target=r["to"],
                    success={0: False, 1: True}[r["status"]], logs=[event(e) for e in r["logs"]])

    def row(pair):
        tx = pair["transaction"]
        return dict(location=position(tx, "hash"), chain=tx["chainId"], sender=tx["from"],
                    target=tx["to"], nonce=tx["nonce"], gas=tx["gas"], gasPrice=tx["gasPrice"],
                    value=tx["value"], input=tx["input"], receipt=receipt(pair["receipt"]))

    def block(b):
        return dict(height=b["number"], hash=b["hash"], parent=b["parentHash"],
                    hashes=list(b["transactions"]), rows=[row(r) for r in b["rows"]], state=state(b["state"]))

    def wait(w):
        reason = {None: None, "repriced": ("some", ("repriced",)), "replaced": ("some", ("replaced",))}
        return dict(requested=w["requested"], oldDepth=w["oldDepth"], cachedDepth=w["cachedDepth"],
                    lookup=optional(w["lookup"]), reason=reason[w["reason"]], resolved=position(w["resolved"]),
                    success={"success": True, "reverted": False}[w["status"]], depth=w["depth"])

    return dict(chain=value["chainId"], sender=value["from"], target=value["to"], minimum=value["minimum"],
                requests=calls(value["requests"]), anchor=point(value["anchor"]),
                removed=[block(b) for b in value["removed"]], rollback=point(value["rollback"]),
                probes=[(None, p["hash"], optional(p["result"])) for p in value["probes"]],
                adopted=[block(b) for b in value["adopted"]], waits=[wait(w) for w in value["waits"]])
