"""Read packed CCTP words in big-endian order, preserving the full 32-byte nonce."""

from copy import deepcopy
import re


_ROUTE = "source destination destinationChainId sender receiver burnToken mintToken feeRecipient"
_ROWS = {
    "burns": "message order depositor beneficiary amount maxFee minimum caller debit destroyed",
    "receipts": ("message block caller source sender nonce finality body beneficiary token net fee "
                 "credit collected issued before after"),
    "retries": "message reason logs credit collected issued before after",
    "journal": "order nonce beneficiary net chainId token",
}
_WIDTHS = {
    "message": 384, "body": 236, "nonce": 32, "sender": 20, "receiver": 20, "burnToken": 20,
    "mintToken": 20, "feeRecipient": 20, "depositor": 20, "beneficiary": 20, "caller": 20, "token": 20,
}
_REASONS = {"Nonce already used": "nonceUsed", "success": "success", "other revert": "otherRevert"}


def _row(row, names):
    if row.keys() != set(names.split()):
        raise ValueError("unknown or missing CCTP fields")
    out = {}
    for k in names.split():
        v = row[k]
        if k in _WIDTHS:
            if not (isinstance(v, str) and re.fullmatch(r"0x[0-9a-fA-F]+", v)
                    and len(v) == 2 + 2 * _WIDTHS[k]):
                raise ValueError(f"invalid CCTP {k} word")
            v = int.from_bytes(bytes.fromhex(v[2:]), "big")
        elif k == "reason":
            v = _REASONS[v]
        elif type(v) is not int or v < 0:
            raise ValueError(f"invalid CCTP {k} number")
        out[k] = v
    return out


def project(doc):
    if doc.keys() != {"version", "route", *_ROWS} or type(doc["version"]) is not int or doc["version"] != 1:
        raise ValueError("expected CCTP v1 accounting record")
    return dict(route=_row(doc["route"], _ROUTE),
                **{key: [_row(v, names) for v in doc[key]] for key, names in _ROWS.items()})


def reconstruct(value):
    t = deepcopy(value)
    for retry in t["retries"]:
        retry["reason"] = (retry["reason"],)
    return t
