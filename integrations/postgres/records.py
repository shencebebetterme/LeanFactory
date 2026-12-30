"""Project independently recorded orders and journals. This module never reads RPC data."""
from __future__ import annotations

from collections import Counter
import csv
from dataclasses import dataclass
from decimal import Decimal
from io import StringIO
import json
import re


MAX = (1 << 63) - 1
SCALE = 6
ZERO = "0x" + "00" * 20
JOURNAL = ("view", "chain_id", "token", "block_hash", "tx_hash", "log_index", "order_id", "delta")
BALANCES = ("view", "order_id", "balance")


class Invalid(Exception):
    """A fixed diagnostic safe to return to the operator."""


def require(condition, message):
    if not condition:
        raise Invalid(message)


def integer(value, label, low=0, high=MAX):
    require(type(value) is int and low <= value <= high, f"invalid integer in {label}")
    return value


def fixed(value, label, length=32, *, nonzero=True):
    require(type(value) is str and len(value) == 2 + length * 2 and re.fullmatch("0x[0-9a-fA-F]+", value)
            and (not nonzero or int(value, 16)), f"invalid hexadecimal value in {label}")
    return value.lower()


def units(value, label):
    """Exact NUMERIC to six-place base units even under a low-precision Decimal context."""
    require(type(value) is Decimal and value.is_finite(), f"expected finite NUMERIC in {label}")
    if not value:
        return 0
    sign, digits, exponent = value.as_tuple()
    shift = exponent + SCALE
    if shift < 0:
        require(-shift < len(digits) and not any(digits[shift:]), f"excess precision in {label}")
        digits = digits[:shift]
        shift = 0
    require(len(digits) + shift <= 19, f"amount overflow in {label}")
    amount = 0
    for digit in digits:
        amount = 10 * amount + digit
    amount *= 10 ** shift
    return integer(-amount if sign else amount, label, -MAX - 1)


def display(value):
    whole, digits = divmod(abs(value), 10 ** SCALE)
    return ("-" if value < 0 else "") + f"{whole}.{digits:0{SCALE}d}"


def distinct(values, label):
    require(len(set(values)) == len(values), f"duplicate {label}")


def text_json(obj):
    return (json.dumps(obj, indent=2, allow_nan=False) + "\n").encode()


def text_csv(header, rows):
    output = StringIO()
    writer = csv.writer(output, lineterminator="\n")
    writer.writerow(header)
    writer.writerows(rows)
    return output.getvalue().encode()


@dataclass(frozen=True)
class Export:
    files: dict[str, bytes]
    source_chain: int
    source_domain: int
    destination_domain: int
    policy: dict
    heads: list[tuple[int, str]]
    postings: int


def policy_record(batch, rows):
    require(len(rows) == integer(batch["order_count"], "order_count", 1, 8), "incomplete order register")
    require(integer(batch["decimals"], "decimals") == SCALE, "direct CCTP credit expects six decimals")
    policy = dict(version=1, kind="mint", chainId=integer(batch["chain_id"], "chain_id", 1),
                  token=fixed(batch["token"], "token", 20),
                  decimals=SCALE, confirmations=integer(batch["confirmations"], "confirmations", 1, 65535),
                  anchorHeight=integer(batch["anchor_height"], "anchor_height"),
                  anchorHash=fixed(batch["anchor_hash"], "anchor_hash"), orders=[])
    for row in rows:
        payer = fixed(row["payer"], "payer", 20, nonzero=False)
        due = units(row["due"], "due")
        cap = units(row["refund_cap"], "refund_cap")
        require(payer == ZERO and cap == 0 and due > 0, "expected direct mint orders with positive net due")
        policy["orders"].append(dict(id=integer(row["order_id"], "order_id", 1), payer=payer,
                                     deposit=fixed(row["deposit"], "deposit", 20),
                                     due=display(due), refundCap=display(cap)))
    distinct([o["id"] for o in policy["orders"]], "order ID")
    distinct([o["deposit"] for o in policy["orders"]], "deposit address")
    return policy


def event_key(row, policy):
    chain = integer(row["chain_id"], "chain_id", 1)
    token = fixed(row["token"], "token", 20)
    require((chain, token) == (policy["chainId"], policy["token"]), "event chain or token differs from batch")
    return (chain, token, fixed(row["block_hash"], "block_hash"),
            fixed(row["tx_hash"], "tx_hash"), integer(row["log_index"], "log_index"))


def bridge_record(rows, policy, ids):
    journal, slots, txs, heights = [], [], {}, {}
    for row in rows:
        chain, token, block, tx, index = event_key(row, policy)
        key_chain = integer(row["key_chain_id"], "key_chain_id", 1)
        require(chain == key_chain, "bridge event and posting chains differ")
        number = integer(row["block_number"], "block_number", 1)
        slot = integer(row["tx_index"], "tx_index")
        require(heights.setdefault(number, block) == block, "conflicting bridge block at one height")
        require(txs.setdefault(tx, (block, slot)) == (block, slot), "conflicting bridge transaction slot")
        slots.append((block, index))
        net = units(row["net"], "net")
        require(net > 0, "non-positive bridge net")
        posting = dict(order=integer(row["order_id"], "order_id", 1), nonce=fixed(row["nonce"], "nonce"),
                       beneficiary=fixed(row["beneficiary"], "beneficiary", 20),
                       net=net, chainId=chain, token=token)
        key = dict(chainId=key_chain, blockNumber=number, blockHash=block, transactionHash=tx,
                   transactionIndex=slot, logIndex=index)
        journal.append(dict(posting=posting, key=key))
    distinct(slots, "bridge block log position")
    distinct(list(heights.values()), "bridge block hash across heights")
    distinct(list(txs.values()), "bridge transaction slot")
    distinct([r["posting"]["nonce"] for r in journal], "bridge nonce")
    require(len(rows) == len(ids) and {x["posting"]["order"] for x in journal} == ids,
            "bridge journal must contain one posting per registered order")
    return journal


def cuts_record(batch, rows, policy):
    require(len(rows) == integer(batch["view_count"], "view_count", 1, 8), "incomplete list of cuts")
    heads, counts = [], []
    for view, row in enumerate(rows):
        require(integer(row["view_no"], "view_no") == view, "non-contiguous or repeated view number")
        require(integer(row["chain_id"], "chain_id") == policy["chainId"], "wrong cut chain")
        head = integer(row["head_height"], "head_height", policy["anchorHeight"], policy["anchorHeight"] + 32)
        digest = fixed(row["head_hash"], "head_hash")
        require((head == policy["anchorHeight"]) == (digest == policy["anchorHash"]), "wrong anchor at cut")
        heads.append((head, digest))
        counts.append(integer(row["posting_count"], "posting_count", 0, 32))
    return heads, counts


def merchant_records(tables, policy, ids, counts):
    postings, totals, sequence, events = [], Counter(), [], []
    for row in tables["postings"]:
        view = integer(row["view_no"], "view_no", 0, len(counts) - 1)
        seq = integer(row["entry_no"], "entry_no", 1)
        oid = integer(row["order_id"], "order_id", 1)
        require(oid in ids, "posting refers to an unknown order")
        key = event_key(row, policy)
        # The same event may legitimately be reversed and restored at later cuts.
        sequence.append((view, seq))
        events.append((view, key[2], key[4]))
        totals[view] += 1
        postings.append((view, *key, oid, display(units(row["delta"], "delta"))))
    distinct(sequence, "entry number in one view")
    distinct(events, "block log position in one view")
    require([totals[i] for i in range(len(counts))] == counts, "posting count differs from cut")
    balances = []
    for row in tables["balances"]:
        view = integer(row["view_no"], "view_no", 0, len(counts) - 1)
        oid = integer(row["order_id"], "order_id", 1)
        balances.append((view, oid, display(units(row["balance"], "balance"))))
    expected = {(v, oid) for v in range(len(counts)) for oid in ids}
    require(len(balances) == len(expected) and {(v, oid) for v, oid, _ in balances} == expected,
            "each cut needs exactly one stored balance for every registered order")
    return postings, balances


def project(tables):
    require(len(tables["batches"]) == 1, "expected exactly one batch")
    batch = tables["batches"][0]
    policy = policy_record(batch, tables["orders"])
    source = integer(batch["source_chain_id"], "source_chain_id", 1)
    src = integer(batch["source_domain"], "source_domain", 0, (1 << 32) - 1)
    dst = integer(batch["destination_domain"], "destination_domain", 0, (1 << 32) - 1)
    require(source != policy["chainId"] and src != dst, "source and destination must differ")
    ids = {o["id"] for o in policy["orders"]}
    journal = bridge_record(tables["bridge_journal"], policy, ids)
    heads, counts = cuts_record(batch, tables["cuts"], policy)
    postings, balances = merchant_records(tables, policy, ids, counts)
    files = {
        "bridge/journal.json": text_json(journal),
        "merchant/policy.json": text_json(policy),
        "merchant/journal.csv": text_csv(JOURNAL, postings),
        "merchant/balances.csv": text_csv(BALANCES, balances),
    }
    return Export(files, source, src, dst, policy, heads, len(postings))
