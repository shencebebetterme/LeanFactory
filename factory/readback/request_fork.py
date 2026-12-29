"""Read both queue branches, including supplied source assignments and the restored snapshot."""


def project(doc: dict) -> dict:
    # Fixed widths recover leading zeros. Keep return bytes in their wire
    # order, including the little-endian amount in a withdrawal response.
    width = {"withdrawal": 76, "consolidation": 116}[doc["kind"]]

    def word(raw):
        if len(raw) != 2 + 2 * width:
            raise ValueError("wrong request width")
        return int(raw, 16)

    def snapshot(s):
        live = [dict(entry=word(r["entry"]), source=list(r["source"])) for r in s["live"]]
        return dict(tip=s["tip"], head=s["head"], tail=s["tail"], live=live)

    def frame(f):
        raw = bytes.fromhex(f["returns"].removeprefix("0x"))
        sources = [list(source) for source in f["sources"]]
        if len(raw) != width * len(sources):
            raise ValueError("expected a source for each returned request")
        returns = [int.from_bytes(raw[i:i + width], "big") for i in range(0, len(raw), width)]
        return dict(parent=f["parent"], events=[word(e) for e in f["events"]],
                    returns=returns, sources=sources, after=snapshot(f["after"]))

    return dict(kind=doc["kind"], common=[frame(f) for f in doc["common"]],
                abandoned=[frame(f) for f in doc["abandoned"]], restored=snapshot(doc["restored"]),
                replacement=[frame(f) for f in doc["replacement"]])


def reconstruct(value: dict) -> dict:
    kind = {"withdrawal": ("withdrawal",), "consolidation": ("consolidation",)}[value["kind"]]

    def row(body, source):
        block, ordinal, slot = source
        return dict(request=dict(block=block, ordinal=ordinal, body=body), slot=slot)

    def snapshot(s):
        live = [row(r["entry"], r["source"]) for r in s["live"]]
        return dict(tip=s["tip"], head=s["head"], tail=s["tail"], live=live)

    def frame(f):
        sent = [row(b, src) for b, src in zip(f["returns"], f["sources"], strict=True)]
        return dict(parent=f["parent"], events=list(f["events"]), sent=sent, after=snapshot(f["after"]))

    return dict(kind=kind, common=[frame(f) for f in value["common"]],
                abandoned=[frame(f) for f in value["abandoned"]], restored=snapshot(value["restored"]),
                replacement=[frame(f) for f in value["replacement"]])
