"""Rebuild both journals and the separate inputs governing each retry."""

from copy import deepcopy


EXTRAS = ("SettlementReplay.limits", "SettlementReplay.prior", "SettlementReplay.requests")


def project(doc: dict) -> dict:
    if doc["mode"] != "settlement":
        raise ValueError("unexpected settlement mode")
    value = deepcopy(doc)
    del value["mode"]
    for request in value["requests"]:
        for key in ("order", "accepted"):
            if request[key]["terms"].pop("extra") != {}:
                raise ValueError("expected empty x402 extra")
    return value


def _fields(record, names):
    return {key: record[key] for key in names.split()}


def reconstruct(value: dict) -> list:
    def bill(b):
        return _fields(b, "key requestId operationRef network asset payTo atomic cents")

    def charges(rows):
        return [dict(tx=row["tx"], bill=bill(row["bill"])) for row in rows]

    def snapshot(s):
        return dict(usage=_fields(s["usage"], "spent uses"), holds=[bill(b) for b in s["holds"]],
                    charges=charges(s["charges"]), acknowledgements=charges(s["acknowledgements"]))

    return [dict(request=f["request"], exitCode=f["exitCode"], observed=snapshot(f["observed"]))
            for f in value["frames"]]


def extra_values(value: dict) -> list:
    def merchant(m):
        return _fields(m, "id name website")

    def order(o):
        t = o["terms"]
        terms = _fields(t, "scheme network asset payTo maxTimeoutSeconds")
        terms["amount"] = int(t["amount"])
        return dict(requestId=o["requestId"], resource=o["resource"], terms=terms)

    def submission(r):
        info = r["extension"]["info"]
        echo = ("info", info["required"], ("some", info["id"]))
        q = r["quote"]
        m = q["mandate"]
        mandate = dict(_fields(m, "requestId resource network asset payTo"), cap=int(m["cap"]))
        quote = dict(_fields(q, "merchantId instrument checkoutHash cents method operationRef"),
                     mandate=mandate, atomic=int(q["atomic"]))
        p = r["payment"]
        payment = dict(_fields(p, "currency amount instrument openCheckoutHash"), payee=merchant(p["payee"]))
        purchase = dict(quote=quote, payment=payment, order=order(r["order"]), accepted=order(r["accepted"]),
                        method=r["method"], operationRef=r["operationRef"])
        if r["verify"] not in ("valid", "denied", "httpError", "timeout", "malformed"):
            raise ValueError("unsupported verification outcome")
        # Only preflight verification is observed. Both unused reply slots default to timeout.
        script = dict(verify=(r["verify"],), first=("timeout",), second=("timeout",))
        return dict(echo=echo, purchase=purchase, script=script)

    p = value["policy"]
    limits = _fields(p, "currency minimum maximum budgetCents maxUses reference")
    limits["allowedPayees"] = [merchant(m) for m in p["allowedPayees"]]
    limits["allowedInstruments"] = list(p["allowedInstruments"])
    return [limits, _fields(value["usage"], "spent uses"), [submission(r) for r in value["requests"]]]
