"""Keep complete merchant receipt bytes for the shared calls, even in sparse mode."""

import re

from .runtime import decode, require


def result(obj):
    # The native importer has already checked the JSON-RPC envelopes.
    return obj["result"] if type(obj) is dict and "jsonrpc" in obj else obj


def number(value):
    require(type(value) is str and re.fullmatch(r"0x[0-9A-Fa-f]{1,64}", value),
            "invalid receipt word")
    return int(value, 16)


def address(value):
    require(type(value) is str and len(value) == 42, "invalid address in a shared call")
    return number(value)


def blob(value):
    require(type(value) is str and len(value) <= 262146 and re.fullmatch(r"0x(?:[0-9a-fA-F]{2})*", value),
            "invalid receipt or transaction data")
    return (len(value) - 2) // 2, int(value[2:] or "0", 16)


class Present:
    def __init__(self, data):
        self.data = data


def optional(record, key, parse):
    return Present(parse(record[key])) if key in record else None


def event(chain, log):
    key = (chain, *(number(log[k]) for k in ("blockNumber", "blockHash", "transactionHash",
                                             "transactionIndex", "logIndex")))
    return key, log.get("removed", False), (address(log["address"]), list(map(number, log["topics"])),
                                              blob(log["data"]))


def literal(value):
    """No string payload, hex spelling or provider name is inserted into Lean."""
    if type(value) is bool:
        return "true" if value else "false"
    if type(value) is int and 0 <= value and value.bit_length() <= 131072 * 8:
        return hex(value)
    if type(value) is tuple:
        return "⟨" + ", ".join(map(literal, value)) + "⟩"
    if type(value) is list:
        return "[" + ", ".join(map(literal, value)) + "]"
    if value is None:
        return "none"
    if type(value) is Present:
        return "some " + literal(value.data)
    raise ValueError("unexpected shared receipt term")


def full_receipts(work):
    """Read the merchant observations from the same private bytes as the child.

    Use the bridge's proposed receipt keys for a small proof. Lean rederives
    mandatory coverage from the headers themselves and checks every projection.
    """
    credits = decode((work / "bridge-out/credits.json").read_bytes())
    keys = {(x["chainId"], number(x["blockHash"]), number(x["transactionHash"]))
            for x in (row["key"] for row in credits)}
    data = decode((work / "merchant/views.json").read_bytes())
    views = data["views"] if "views" in data else [data]
    records = []
    for view, fields in enumerate(views):
        chain = number(result(fields["chainId"]))
        txs = {number(t["hash"]): t for t in map(result, fields.get("transactions", []))}
        for r in map(result, fields["receipts"]):
            block, h = number(r["blockHash"]), number(r["transactionHash"])
            if (chain, block, h) not in keys:
                continue
            t = txs.get(h, {})
            records.append((view, chain, number(r["blockNumber"]), block, h, number(r["transactionIndex"]),
                            optional(r, "from", address), optional(r, "to", address), number(r["status"]),
                            [event(chain, item) for item in r["logs"]],
                            optional(t, "from", address), optional(t, "to", address),
                            optional(t, "value", number), optional(t, "input", blob)))
    text = literal(records)
    require(len(text) <= 16 << 20, "shared receipt evidence too large")
    return "\ndef sharedReceipts : Images := " + text + "\n"
