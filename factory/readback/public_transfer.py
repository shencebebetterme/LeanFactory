"""Read opaque public fragments in recorded order, including every zero byte."""

from binascii import unhexlify


def project(doc: dict) -> dict:
    if doc["format"] != "public-transfer-v1":
        raise ValueError("unexpected public transfer format")

    def row(item):
        data = list(unhexlify(item["hex"]))
        return dict(label=dict(level=item["level"], testId=item["testId"]),
                    data=dict(width=len(data), bytes=data))

    return dict(source=[row(r) for r in doc["source"]],
                stream=[[dict(row(p), offset=p["offset"]) for p in parts] for parts in doc["stream"]])


def reconstruct(value: dict) -> dict:
    def row(item):
        data = item["data"]
        raw = bytes(data["bytes"])
        if data["width"] != len(raw):
            raise ValueError("public blob width mismatch")
        # Width is independent of the highest nonzero byte in the little-endian word.
        blob = dict(width=len(raw), word=int.from_bytes(raw, "little"), bound=("@decide",))
        return dict(label=item["label"].copy(), data=blob)

    return dict(source=[row(r) for r in value["source"]],
                stream=[[dict(row(p), offset=p["offset"]) for p in parts] for parts in value["stream"]])
