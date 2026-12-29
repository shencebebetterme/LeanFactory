"""The format tag and the fixed deliver selector are host checks."""

from copy import deepcopy


def project(doc: dict) -> dict:
    if doc["format"] != "interleaved-v1":
        raise ValueError("unexpected order format")
    value = deepcopy(doc)
    del value["format"]
    for row in value["rows"]:
        if row["event"] == "fill":
            call = row["call"]
            # deliver(uint256,address,uint256,address,uint256,address)
            data = call.pop("data")
            if len(data) != 10 + 6 * 64 or not data.startswith("0x3c6bda31"):
                raise ValueError("invalid delivery selector or length")
            payload = bytes.fromhex(data[10:])
            if payload.hex() != data[10:]:
                raise ValueError("noncanonical delivery words")
            call["arguments"] = [str(int.from_bytes(payload[i:i + 32], "big"))
                                 for i in range(0, len(payload), 32)]
    return value


def reconstruct(value: dict) -> dict:
    def domain(d):
        return dict(chain=int(d["chainId"]), pool=int(d["escrow"], 16))

    def site(s):
        return dict(chain=int(s["chainId"]), call=int(s["call"]), logIndex=int(s["logIndex"]))

    def entry(e):
        o = e["order"]
        order = dict(id=int(o["id"]), maker=int(o["maker"], 16), beneficiary=int(o["beneficiary"], 16),
                     units=int(o["units"]), minimum=int(o["minimum"]), cap=int(o["cap"]),
                     fromTime=int(o["fromTime"]), untilTime=int(o["untilTime"]))
        return dict(source=domain(e["source"]), order=order,
                    recipient=int(e["recipient"], 16), opening=int(e["opening"]))

    def action(r):
        match r["event"]:
            case "fill":
                c = r["call"]
                # The call declares its own domain independently of the row key.
                chain, pool, *args = map(int, c["arguments"])
                attempt = dict(chain=int(c["chainId"]), target=int(c["to"], 16),
                               caller=int(c["from"], 16), arguments=args,
                               timestamp=int(c["timestamp"]), balance=int(c["balance"]),
                               allowance=int(c["allowance"]))
                return ("fill", dict(chain=chain, pool=pool), attempt)
            case "pay":
                return ("pay", site(r["claim"]), int(r["remaining"]))
            case "refund":
                return ("refund", int(r["remaining"]))
            case _:
                raise ValueError("unknown order event")

    def row(r):
        t = r["transfer"]
        move = dict(chain=int(t["chainId"]), token=int(t["token"], 16), sender=int(t["from"], 16),
                    recipient=int(t["to"], 16), amount=int(t["amount"]))
        key = dict(source=domain(r["source"]), id=int(r["orderId"]))
        return dict(key=key, site=site(r["site"]), emitter=int(r["emitter"], 16),
                    transfer=move, action=action(r))

    return dict(orders=[entry(e) for e in value["orders"]], rows=[row(r) for r in value["rows"]])
