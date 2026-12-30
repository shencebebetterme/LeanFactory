"""Build the complete destination words from the independent source and relay data.

The window is closed, events and the selected route are assumed authentic.
The off-chain service fills four slots. Only the receipt carries expiry.
"""

from .common import Record, require


def _be(n, size=32):
    return n.to_bytes(size, "big")


def _source(a, b):
    require(b["debit"] == b["destroyed"] == b["amount"] > b["maxFee"], "burn debit and cap")
    require(b["minimum"] in (1000, 2000) and b["beneficiary"] != a["feeRecipient"], "burn policy")
    wire = b"".join((
        _be(1, 4), _be(a["source"], 4), _be(a["destination"], 4), bytes(32),
        _be(a["sender"]), _be(a["receiver"]), _be(b["caller"]), _be(b["minimum"], 4), bytes(4),
        _be(1, 4), _be(a["burnToken"]), _be(b["beneficiary"]), _be(b["amount"]),
        _be(b["depositor"]), _be(b["maxFee"]), bytes(64), _be(b["order"], 8)))
    require(wire == _be(b["message"], 384), "source message reconstruction")
    return wire


def _receipt(route, source, wire, received, r):
    fee = r["fee"]
    require(fee <= source["maxFee"], "executed fee exceeds authorized cap")
    require(r["finality"] in (1000, 2000) and r["finality"] >= source["minimum"], "finality")
    require(source["caller"] in (0, r["caller"]) and r["caller"] > 0, "destination caller")
    require(r["source"] == route["source"] and r["sender"] == route["sender"], "source route")
    expiry = int.from_bytes(received[344:376], "big")
    require(expiry == 0 or r["block"] < expiry, "receipt has expired")
    delivered = b"".join((wire[:12], _be(r["nonce"]), wire[44:144], _be(r["finality"], 4),
                          wire[148:312], _be(fee), _be(expiry), wire[376:]))
    require(delivered == received == _be(r["message"], 384), "complete delivered bytes")
    require(delivered[148:] == _be(r["body"], 236), "MessageReceived body")
    require(r["token"] == route["mintToken"] and r["beneficiary"] == source["beneficiary"], "mint route")
    require(r["net"] == r["credit"] == source["amount"] - fee and r["collected"] == fee
            and r["issued"] == source["destroyed"], "destination balance and supply changes")
    require((r["before"], r["after"]) == (0, 1), "nonce not consumed exactly once")
    return dict(order=source["order"], nonce=r["nonce"], beneficiary=source["beneficiary"],
                net=source["amount"] - fee, chainId=route["destinationChainId"], token=route["mintToken"])


def _window(record):
    t = record.view
    route = t["route"]
    require(route["source"] != route["destination"], "domain separation")
    sources = {b["order"]: (b, _source(route, b)) for b in t["burns"]}
    require(len(sources) == len(t["burns"]) > 0, "order uniqueness")
    by_nonce, by_order = {}, {}
    for raw, r in zip(record.raw["receipts"], t["receipts"], strict=True):
        message = bytes.fromhex(raw["message"][2:])
        key = int.from_bytes(message[-8:], "big")
        require(key in sources and key not in by_order, "unique order hook")
        require(r["nonce"] != 0 and r["nonce"] not in by_nonce, "unique destination nonce")
        by_order[key] = _receipt(route, *sources[key], message, r)
        by_nonce[r["nonce"]] = r
    require(sources.keys() == by_order.keys(), "missing delivery")
    for x in t["retries"]:
        nonce = int.from_bytes(_be(x["message"], 384)[12:44], "big")
        require(nonce in by_nonce and x["message"] == by_nonce[nonce]["message"], "replay original")
        require(x["reason"] == "nonceUsed" and (x["before"], x["after"]) == (1, 1) and
                x["logs"] == x["issued"] == x["credit"] == x["collected"] == 0, "replay changed state")
    wrong = []
    done = set()
    for p in t["journal"]:
        key = p["order"]
        require(key in by_order and key not in done and p["nonce"] in by_nonce, "unrecognized posting")
        done.add(key)
        if p != by_order[key]:
            other = int.from_bytes(_be(by_nonce[p["nonce"]]["message"], 384)[-8:], "big")
            require(other != key and p == dict(by_order[other], order=key), "unexpected posting fields")
            wrong.append(dict(journalOrder=key, receivedHook=other))
    require(done == sources.keys() and record.status == int(bool(wrong)), "posting verdict")
    burned = sum(b["debit"] for b in t["burns"])
    posted = sum(p["net"] for p in t["journal"])
    fees = sum(r["collected"] for r in t["receipts"])
    require(burned == posted + fees, "total imbalance")
    return dict(burned=burned, posted=posted, fees=fees, arrival=list(by_order),
                misassigned=wrong, nonces=len(by_nonce), low64=sorted({n % (1 << 64) for n in by_nonce}),
                replayReverts=len(t["retries"]))


def evaluate(records: list[Record]) -> dict:
    good, alternate, bad = [_window(r) for r in records]
    require(all(records[0].view[k] == records[2].view[k] for k in ("route", "burns", "receipts", "retries")),
            "EVM inputs differ between journal joins")
    require(good["burned"] == 2000027 and good["posted"] == bad["posted"] == 2000000
            and good["fees"] == 27 and alternate["fees"] == 40, "CCTP net and fee totals")
    require(good["arrival"] == [4102, 4101] and good["nonces"] == 2 and good["low64"] == [17]
            and good["replayReverts"] == 2, "expected reverse delivery and two nonce replays")
    require(bad["misassigned"] == [dict(journalOrder=4101, receivedHook=4102),
                                   dict(journalOrder=4102, receivedHook=4101)], "positional join")
    return dict(good=good, alternate=alternate, bad=bad)
