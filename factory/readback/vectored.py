"""Keep the independent file image, offered writes and complete post-read buffers."""

from binascii import unhexlify
from copy import deepcopy


def project(doc: dict) -> dict:
    if doc["schema"] != "vectored-v1":
        raise ValueError("unexpected vectored I/O schema")

    def call(c):
        return dict(offset=c["offset"], count=c["count"],
                    buffers=[list(unhexlify(b)) for b in c["buffers"]])

    # Preserve the two-byte header as recorded, even when a write split it.
    return dict(payload=list(unhexlify(doc["payload"])), file=list(unhexlify(doc["file"])),
                writes=[call(c) for c in doc["writes"]], reads=[call(c) for c in doc["reads"]])


def reconstruct(value: dict) -> dict:
    # The projected fields already match Trace and Call, both using lists of naturals.
    return deepcopy(value)
