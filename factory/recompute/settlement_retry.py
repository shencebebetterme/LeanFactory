"""Reconcile the two captured SQLite journals by full transaction and bill.

Assume complete serial observations and trusted quotes. Hidden writes and real transfers are external.
"""

from .common import Record, require


def _bill(request):
    q, order = request["quote"], request["order"]
    mandate = q["mandate"]
    require(order == request["accepted"] and order["requestId"] == mandate["requestId"] and
            all(order["terms"][k] == mandate[k] for k in ("asset", "network", "payTo")) and
            request["operationRef"] == q["operationRef"] and order["terms"]["amount"] == q["atomic"] and
            request["payment"]["amount"] == q["cents"], "settlement quote binding")
    return dict(key=request["extension"]["info"]["id"], requestId=mandate["requestId"],
                operationRef=q["operationRef"], network=mandate["network"], asset=mandate["asset"],
                payTo=mandate["payTo"], atomic=int(q["atomic"]), cents=q["cents"])


def _balance(snapshot, bills, limit):
    holds = snapshot["holds"]
    charges, receipts = snapshot["charges"], snapshot["acknowledgements"]
    paid = [c["bill"] for c in charges]
    require(all(b in bills for b in holds), "reservation lacks quoted bill")
    require(all(b in holds for b in paid), "debit lacks matching reservation")
    require(all(c in charges for c in receipts), "receipt lacks matching transaction")
    require([c["tx"] for c in charges] == list(range(len(charges), 0, -1)), "debit sequence")
    reserved = sum(b["cents"] for b in holds)
    require(reserved == snapshot["usage"]["spent"] <= limit, "reserved cents")
    # A bill may appear in multiple transactions. Match receipts on the transaction ID too.
    pending = [c for c in charges if c not in receipts]
    return dict(reservedCents=reserved, debitedCents=sum(b["cents"] for b in paid),
                receiptedCents=sum(c["bill"]["cents"] for c in receipts),
                unconfirmedCents=sum(c["bill"]["cents"] for c in pending),
                unconfirmedTransactions=[c["tx"] for c in pending],
                unchargedCents=sum(b["cents"] for b in holds if b not in paid))


def evaluate(records: list[Record]) -> dict:
    totals, failures = {}, {}
    for record in records:
        limit = record.raw["policy"]["budgetCents"]
        require(limit == 100 and record.raw["usage"]["spent"] == 0, "settlement opening balance")
        bills = [_bill(request) for request in record.raw["requests"]]
        history = [_balance(f["observed"], bills, limit) for f in record.view["frames"]]
        totals[record.index] = history
        for j, v in enumerate(history):
            require(v["debitedCents"] == v["receiptedCents"] + v["unconfirmedCents"], "receipt accounting")
            if v["debitedCents"] + v["unchargedCents"] != v["reservedCents"]:
                failures.setdefault(record.index, []).append(j)
        require(record.status == int(record.index in failures), "settlement verdict")
    require(failures == {3: [6, 7, 8]}, "unbalanced settlement cuts")
    good, _, fault = (r.view["frames"] for r in records)
    cut = failures[3][0]
    require(good[:cut] == fault[:cut] and
            [(f["request"], f["exitCode"]) for f in good] ==
            [(f["request"], f["exitCode"]) for f in fault], "retry schedules")
    extra, first, other = fault[cut]["observed"]["charges"]
    require(good[cut]["observed"]["charges"] == [first, other] and
            first["bill"] == extra["bill"] and first["tx"] != extra["tx"], "duplicate debit identity")
    final = totals[3][-1]
    require(fault[-1]["observed"]["charges"] == [extra, first, other] and
            final["unconfirmedTransactions"] == [first["tx"]], "unconfirmed transaction identity")
    retry_debit, pending = totals[1][-1]["debitedCents"], totals[2][-1]["unchargedCents"]
    require(final["reservedCents"] == final["receiptedCents"] == retry_debit == 74 and
            final["debitedCents"] == 103 > limit and pending == 45, "settlement cents")
    return dict(firstUnbalancedCut=cut, duplicateTransactions=[first["tx"], extra["tx"]],
                duplicateCents=first["bill"]["cents"], budgetCents=limit, finalFault=final,
                finalRetryDebitCents=retry_debit, pendingHoldCents=pending)
