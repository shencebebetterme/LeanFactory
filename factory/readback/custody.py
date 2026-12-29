"""Compare the original JSON values, including canonical fixed-width ABI bytes."""


def project(doc: dict) -> dict:
    # Mode selects the reader on the host. The typed Record stores everything else.
    if doc.get("mode") != "custody-evm":
        raise ValueError("expected custody-evm")
    return {k: value for k, value in doc.items() if k != "mode"}


def reconstruct(value: dict) -> dict:
    """Recover typed values from canonical decimal amounts and big-endian ABI bytes."""
    def raw(text, size=None):
        data = bytes.fromhex(text.removeprefix("0x"))
        if text != "0x" + data.hex() or (size is not None and len(data) != size):
            raise ValueError("invalid ABI bytes or width")
        return data

    def words(data):
        if len(data) % 32:
            raise ValueError("partial ABI word")
        return [int.from_bytes(data[i:i + 32], "big") for i in range(0, len(data), 32)]

    def log(item):
        return dict(emitter=int.from_bytes(raw(item["address"], 20), "big"),
                    topics=[int.from_bytes(raw(t, 32), "big") for t in item["topics"]],
                    words=words(raw(item["data"])))

    def call(tx):
        data = raw(tx["data"])
        if len(data) < 4:
            raise ValueError("missing selector")
        result = raw(tx["returnData"])
        match len(result):
            case 0:
                output = ("empty",)
            case 4:
                output = ("revert", int.from_bytes(result, "big"))
            case 32:
                output = ("word", int.from_bytes(result, "big"))
            case _:
                raise ValueError("unsupported return width")
        return dict(sender=int.from_bytes(raw(tx["from"], 20), "big"),
                    recipient=int.from_bytes(raw(tx["to"], 20), "big"),
                    selector=int.from_bytes(data[:4], "big"), args=words(data[4:]),
                    output=output, logs=[log(item) for item in tx["logs"]])

    def reading(b):
        row = dict(pending=int(b["pending"]), ready=int(b["ready"]),
                   refund=int(b["refund"]), locked=b["locked"])
        fields = ("maxMint", "ownerAssets", "escrowAssets", "receiverAssets",
                  "escrowShares", "receiverShares", "assetSupply", "shareSupply")
        return dict(row=row, **{key: int(b[key]) for key in fields})

    def action(a):
        op = a["op"]
        fields = {"request": ("amount",), "claim": ("amount",), "cancel": (),
                  "refund": (), "settle": ("filled", "cancelled")}[op]
        return (op, *(int(a[key]) for key in fields))

    steps = [dict(action=action(f["action"]), success=f["success"],
                  call=call(f["call"]), after=reading(f["after"])) for f in value["steps"]]
    return dict(initial=reading(value["initial"]), steps=steps)
