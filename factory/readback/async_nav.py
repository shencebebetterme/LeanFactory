"""Read the full custody window including the accounting journal and EVM addresses."""

import re


_ROWS = {
    "Trace": "venue:Venue opening:Cursor rounds:*Round cutoff closing:Balances",
    "Venue": "@asset @vault @sleeve @safe @silo @valuer",
    "Cursor": "atBlock balances:Balances depositEpoch redeemEpoch position:Position",
    "Position": "units issued backing",
    "Balances": "cash supply assets heldCash heldShares siloCash siloShares",
    "Round": "mark:Mark subscriptions:Batch redemptions:Batch post:Balances",
    "Mark": ("atBlock cash supply units issued backing preview proposedAt settledAt "
             "@valuer @settler proposed applied movement:Transfer"),
    "Batch": ("epoch settlement navAfter supplyAfter assets shares "
              "cashFlow:Transfer shareFlow:Transfer orders:*Order"),
    "Order": ("requestedAt @owner @controller @sender epoch quantity escrow:Transfer "
              "locked:Status ready:Status quote claim:Claim done:Status booking:Booking"),
    "Transfer": "@token @source @destination amount",
    "Status": "pending claimable",
    "Claim": "atBlock @sender @controller @receiver spent paid transfer:Transfer",
    "Booking": "epoch settledAt nav supply @beneficiary paid",
}


def _record(name, data):
    if type(data) is not dict:
        raise ValueError("expected a NAV record")
    row = {}
    for field in _ROWS[name].split():
        label, _, kind = field.partition(":")
        key = label.removeprefix("@")
        v = data.get(key)
        if kind.startswith("*"):
            if type(v) is not list:
                raise ValueError("expected NAV list")
            v = [_record(kind[1:], item) for item in v]
        elif kind:
            v = _record(kind, v)
        elif label.startswith("@"):
            if type(v) is not str or not re.fullmatch("0x[0-9a-f]{40}", v):
                raise ValueError("invalid NAV address")
            v = int(v, 16)
        elif type(v) is not int or not 0 <= v < 2**256:
            raise ValueError("invalid NAV quantity")
        row[key] = v
    if data.keys() != row.keys():
        raise ValueError("unexpected NAV fields")
    return row


def project(doc):
    return _record("Trace", doc)


def reconstruct(value):
    return value
