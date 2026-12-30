"""Project raw NVFP4 and SFB images in their recorded physical byte order."""

from string import hexdigits


def _field(raw, size):
    if (type(raw) is not str or len(raw) != size * 2
            or not all(c in hexdigits and not c.isupper() for c in raw)):
        raise ValueError("unexpected tensor-layout buffer size or encoding")
    return list(bytes.fromhex(raw))


def project(doc: dict) -> dict:
    if doc["format"] != "nvfp4-sfb-v1":
        raise ValueError("expected an NVFP4 SFB layout recording")
    b, n, k = doc["batches"], doc["rows"], doc["k"]
    if any(type(x) is not int or x <= 0 for x in (b, n, k)) or k % 16:
        raise ValueError("invalid NVFP4 dimensions")
    size = b * ((n + 127) // 128) * ((k + 63) // 64) * 512
    live = b * n * (k // 16)
    return dict(shape=dict(batches=b, rows=n, groups=k // 16),
                source=_field(doc["source"], live),
                packed=_field(doc["packed"], size),
                owners=_field(doc["owners"], size * 2),
                offsets=_field(doc["offsets"], size * 2),
                qdata=_field(doc["qdata"], live * 8))


def reconstruct(value: dict) -> dict:
    fields = ("source", "packed", "owners", "offsets", "qdata")
    return dict(shape=value["shape"].copy(),
                **{k: int.from_bytes(value[k], "little") for k in fields})
