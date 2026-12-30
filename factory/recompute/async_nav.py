"""Revalue the custodian position, accrue each batch and independently price late claims."""

from copy import deepcopy
from .common import Record, require


def _exact(paid, amount, num, den):
    return paid * den <= amount * num < (paid + 1) * den


def _move(token, source, destination, amount):
    return dict(token=token, source=source, destination=destination, amount=amount)


def _entitlement(order, basis, buy, venue, cutoff, epoch, strike, previous, marked):
    nav, supply = basis
    asset, share = venue["asset"], venue["vault"]
    num, den = supply + 10**12, nav + 1
    if not buy:
        num, den, asset, share = den, num, share, asset
    client = order["controller"]
    quantity = order["quantity"]
    receipt, book = order["claim"], order["booking"]
    require(previous < order["requestedAt"] < marked and order["epoch"] == epoch and quantity > 0,
            "order outside its window")
    require(client > 0 and client not in venue.values() and order["owner"] == order["sender"] == client,
            "unexpected controller")
    require(order["escrow"] == _move(asset, client, venue["silo"], quantity), "escrow flow")
    require(order["locked"] == dict(pending=quantity, claimable=0) and
            order["ready"] == dict(pending=0, claimable=quantity) and
            order["done"] == dict(pending=0, claimable=0), "pending or claimable mismatch")
    require(receipt["atBlock"] > cutoff and receipt["spent"] == quantity and
            receipt["controller"] == receipt["sender"] == receipt["receiver"] == client, "claim attribution")
    paid = receipt["paid"]
    require(paid > 0 and _exact(paid, quantity, num, den), "claim differs from frozen floor")
    require(receipt["transfer"] == _move(share, venue["vault"], client, paid)
            and paid == order["quote"] == book["paid"] and book["beneficiary"] == client,
            "payment or journal attribution")
    expected = dict(epoch=epoch, settledAt=strike, nav=nav, supply=supply, beneficiary=client, paid=paid)
    return paid, expected


def _window(record):
    t, raw = record.view, record.raw
    venue = t["venue"]
    require(len(set(venue.values())) == 6 and min(venue.values()) > 0, "venue addresses")
    token, vault, safe, silo = (venue[k] for k in ("asset", "vault", "safe", "silo"))
    start = t["opening"]
    state = start["balances"]
    require(not any(state[k] for k in ("siloCash", "siloShares", "heldCash", "heldShares")), "open reserve")
    pos = start["position"]
    require(pos["units"] <= pos["issued"], "opening sleeve quantity")
    backing = pos["backing"]
    first = pos["units"] * (backing + 1) // (pos["issued"] + 1)
    require(state["assets"] == first + state["cash"], "opening portfolio value")
    previous, dep, red = start["atBlock"], start["depositEpoch"], start["redeemEpoch"]
    require(dep % 2 == 1 and red > 0 and red % 2 == 0, "initial epoch parity")
    seen, requests, claims = set(), set(), set()
    journal, prices, marked = [], {}, []
    received = issued = out = burned = delta = 0
    for raw_round, r in zip(raw["rounds"], t["rounds"], strict=True):
        m = r["mark"]
        require(previous < m["atBlock"] < m["proposedAt"] < m["settledAt"] <= t["cutoff"],
                "NAV strike chronology")
        require(m["settler"] == safe and m["valuer"] == venue["valuer"], "strike authority")
        require(m["cash"] == state["cash"] and m["supply"] == state["supply"], "opening balance")
        flow = m["movement"]
        require(flow["token"] == token and pos["units"] == m["units"] and pos["issued"] == m["issued"],
                "sleeve position changed")
        if flow["destination"] == venue["sleeve"]:
            require(flow["source"] not in venue.values() and flow["source"] > 0, "unexpected sleeve gain")
            backing += flow["amount"]
        else:
            require(flow["source"] == venue["sleeve"] and flow["destination"] == 0, "unexpected sleeve loss")
            backing -= flow["amount"]
        require(backing == m["backing"] and _exact(m["preview"], pos["units"], backing + 1,
                                                   pos["issued"] + 1), "sleeve redemption value")
        nav = m["cash"] + m["preview"]
        require(nav == m["applied"] == m["proposed"], "NAV proposal or application")
        marked.append(nav)
        delta += nav - state["assets"]
        after = dict(state, assets=nav)
        for buy, key, epoch in ((True, "subscriptions", dep), (False, "redemptions", red)):
            b = r[key]
            require(b["epoch"] == b["settlement"] == epoch and b["orders"], "batch epoch")
            basis = (after["assets"], after["supply"])
            prices[buy, epoch] = (m["settledAt"], *basis)
            paid = quantity = 0
            for raw_order, order in zip(raw_round[key]["orders"], b["orders"], strict=True):
                identity = (buy, int(raw_order["controller"], 16))
                require(identity[1] == order["controller"] and identity not in seen and
                        order["requestedAt"] not in requests and order["claim"]["atBlock"] not in claims,
                        "duplicate request or receipt")
                seen.add(identity)
                requests.add(order["requestedAt"])
                claims.add(order["claim"]["atBlock"])
                payment, expected = _entitlement(order, basis, buy, venue, t["cutoff"], epoch,
                                                 m["settledAt"], previous, m["atBlock"])
                paid += payment
                quantity += raw_order["quantity"]
                journal.append((buy, order, expected))
            a, s = basis[0] + 1, basis[1] + 10**12
            reserve = quantity * s // a if buy else quantity * a // s
            require(0 <= reserve - paid < len(b["orders"]), "residual exceeds rounding bound")
            if buy:
                received += quantity
                issued += paid
                assets, shares = quantity, reserve
                cash_flow, share_flow = _move(token, silo, safe, assets), _move(vault, 0, vault, shares)
                after["heldShares"] += shares
            else:
                out += paid
                burned += quantity
                assets, shares = reserve, quantity
                cash_flow, share_flow = _move(token, safe, vault, assets), _move(vault, silo, 0, shares)
                after["heldCash"] += assets
            require((b["assets"], b["shares"], b["cashFlow"], b["shareFlow"]) ==
                    (assets, shares, cash_flow, share_flow), "batch quantity or transfer")
            after["cash"] += assets if buy else -assets
            after["assets"] += assets if buy else -assets
            after["supply"] += shares if buy else -shares
            require(after["assets"] == b["navAfter"] and after["supply"] == b["supplyAfter"], "post-strike NAV")
        require(after == r["post"], "custody close")
        previous, state, dep, red = m["settledAt"], after, dep + 2, red + 2
    require(t["rounds"] and previous == t["cutoff"], "final settlement")
    final = dict(state, heldCash=state["heldCash"] - out, heldShares=state["heldShares"] - issued)
    require(final == t["closing"], "claimed custody or supply")
    end = pos["units"] * (backing + 1) // (pos["issued"] + 1)
    require(delta == end - first and final["assets"] == final["cash"] + end, "portfolio revaluation")
    wrong = []
    for buy, order, expected in journal:
        book = order["booking"]
        if expected == book:
            continue
        latest = max(epoch for side, epoch in prices if side == buy)
        at, nav, supply = prices[buy, latest]
        require(book == dict(expected, epoch=latest, settledAt=at, nav=nav, supply=supply),
                "unexpected alternative strike")
        n, d = supply + 10**12, nav + 1
        repriced = order["quantity"] * (n if buy else d) // (d if buy else n)
        require(repriced != expected["paid"], "stale mark did not change quote")
        wrong.append(dict(request=order["requestedAt"], expected=expected["epoch"], booked=latest,
                          paid=book["paid"], repriced=repriced))
    require(record.status == int(bool(wrong)), "journal decision")
    return dict(nav=marked, openingValue=first, closingValue=end, revaluation=delta,
                cashIn=received, sharesIn=burned,
                cashPaid=out, sharesPaid=issued, cashDust=final["heldCash"],
                shareDust=final["heldShares"], stale=wrong)


def _unpriced(t):
    value = deepcopy(t)
    for r in value["rounds"]:
        for key in ("subscriptions", "redemptions"):
            for o in r[key]["orders"]:
                for k in ("epoch", "settledAt", "nav", "supply"):
                    del o["booking"][k]
    return value


def evaluate(records: list[Record]) -> dict:
    good, alternate, bad = [_window(r) for r in records]
    require(_unpriced(records[0].view) == _unpriced(records[2].view), "changed custody or payments")
    require(good["revaluation"] == 41200046 and alternate["revaluation"] == -2880048, "valuation scenarios")
    require(good["cashPaid"] == 33923844 and good["cashDust"] == good["shareDust"] == 1, "cash and rounding")
    require([r["request"] for r in bad["stale"]] == [37, 38, 39, 40], "late-claim misbooking")
    return dict(good=good, alternate=alternate, bad=bad)
