"""Acquire selected direct calls and complete merchant receipt windows."""
from __future__ import annotations

from dataclasses import dataclass

from factory.acceptance.protocol import natural, require
from .provider import BALANCE, DECIMALS, Pending, quantity, word


def present(value, message):
    if value is None:
        raise Pending(message)
    return value


def header(rpc, number):
    block = present(rpc("eth_getBlockByNumber", hex(number), False), f"waiting for block {number}")
    require(quantity(block["number"]) == number and type(block["transactions"]) is list
            and len(block["transactions"]) <= 4096, "unexpected RPC block")
    word(block["hash"])
    word(block["parentHash"])
    for tx in block["transactions"]:
        word(tx)
    return block


def located(item, tx, block, index, field):
    present(item, "transaction or receipt unavailable")
    require(word(item[field]) == tx and word(item["blockHash"]) == word(block["hash"])
            and quantity(item["blockNumber"]) == quantity(block["number"])
            and quantity(item["transactionIndex"]) == index, "transaction not in the selected canonical slot")


def selection(doc):
    required = {"schema", "source", "destination"}
    require(type(doc) is dict and required <= doc.keys() <= required | {"sourceAnchor", "sourceTip", "destinationTip"}
            and type(doc["schema"]) is int and doc["schema"] == 1, "invalid transaction selection")
    for side in ("source", "destination"):
        hashes = doc[side]
        require(type(hashes) is list and 0 < len(hashes) <= 16 and
                len({word(t) for t in hashes}) == len(hashes), "select 1 to 16 distinct transactions per side")
    if "sourceAnchor" in doc:
        source = doc["sourceAnchor"]
        require(type(source) is dict and source.keys() == {"height", "hash"}, "invalid source anchor")
        natural(source["height"])
        word(source["hash"])
    for key in ("sourceTip", "destinationTip"):
        if key in doc:
            natural(doc[key])
    return doc


@dataclass(frozen=True)
class Branch:
    name: str
    chain: int
    token: str
    calls: list[str]
    depth: int
    accounts: list[str]
    anchor: dict | None
    tip: int | None = None


def branches(doc, deployment, policy):
    selection(doc)
    route = deployment["route"]
    sid = natural(deployment["sourceChainId"], minimum=1)
    tid = natural(route["destinationChainId"], minimum=1)
    require(sid != tid and tid == natural(policy["chainId"]) and policy["kind"] == "mint"
            and word(policy["token"], 20) == word(route["mintToken"], 20), "deployment and policy differ")
    accounts = [word(o["deposit"], 20) for o in policy["orders"]]
    require(0 < len(accounts) <= 16 and len(accounts) == len(set(accounts)), "expected 1 to 16 deposit addresses")
    anchor = {"height": natural(policy["anchorHeight"]), "hash": word(policy["anchorHash"])}
    # Bridge depth counts successors. The merchant also counts the mint block.
    successors = max(natural(policy["confirmations"], 16, minimum=1) - 1,
                     natural(deployment["destinationDepth"], 16, minimum=1))
    return (Branch("source", sid, word(route["burnToken"], 20), list(map(word, doc["source"])),
                   natural(deployment["sourceDepth"], 16, minimum=1), [], doc.get("sourceAnchor"),
                   doc.get("sourceTip")),
            Branch("destination", tid, word(route["mintToken"], 20), list(map(word, doc["destination"])),
                   successors, accounts, anchor, doc.get("destinationTip")))


def acquire(rpc, spec, bulk=False, canonical=False):
    chain = rpc("eth_chainId")
    require(quantity(chain) == spec.chain, f"{spec.name} chain ID differs from policy")
    selected, heights = set(spec.calls), {}
    for tx in spec.calls:
        r = present(rpc("eth_getTransactionReceipt", tx), f"waiting for {spec.name} receipt {tx}")
        require(word(r["transactionHash"]) == tx, "receipt does not match requested hash")
        heights[tx] = quantity(present(r["blockNumber"], "unmined receipt")), word(r["blockHash"])
    numbers = [n for n, _ in heights.values()]
    start = spec.anchor["height"] if spec.anchor else min(numbers) - 1
    stop = max(numbers) + spec.depth if spec.tip is None else spec.tip
    require(0 <= start < min(numbers) and stop >= max(numbers), "calls outside the requested window")
    if stop < max(numbers) + spec.depth:
        raise Pending(f"{spec.name} cut has insufficient successors")
    require(stop - start <= (32 if spec.accounts else 64), "requested block window too wide")
    anchor = header(rpc, start)
    if spec.anchor:
        require(word(anchor["hash"]) == word(spec.anchor["hash"]), f"{spec.name} anchor is no longer canonical")
    blocks, balances, transactions, receipts, all_receipts = [], [], [], [], []
    slots = set()
    previous = anchor
    for number in range(start + 1, stop + 1):
        b = header(rpc, number)
        require(word(b["parentHash"]) == word(previous["hash"]), "disconnected block window")
        blocks.append(b)
        previous = b
        hashes = list(map(word, b["transactions"]))
        require(len(hashes) == len(set(hashes)) and slots.isdisjoint(hashes), "repeated transaction hash")
        slots.update(hashes)
        require(len(slots) <= (2048 if spec.accounts else 4096), "too many transactions in the window")
        group = None
        if bulk and spec.accounts and hashes:
            group = present(rpc("eth_getBlockReceipts", b["number"]), "waiting for block receipts")
            require(type(group) is list and len(group) == len(hashes), "block receipt count mismatch")
        for i, tx in enumerate(hashes):
            if not spec.accounts and tx not in selected:
                continue
            r = rpc("eth_getTransactionReceipt", tx) if group is None else group[i]
            located(r, tx, b, i, "transactionHash")
            all_receipts.append(r)
            if tx in selected:
                require(heights[tx] == (number, word(b["hash"])), "transaction re-included during capture")
                t = rpc("eth_getTransactionByHash", tx)
                located(t, tx, b, i, "hash")
                transactions.append(t)
                receipts.append(r)
    require(selected <= slots, "selected transaction absent from the block headers")

    def read(selector, h):
        params = {"to": spec.token, "data": selector}
        at = {"blockHash": h["hash"], "requireCanonical": True} if canonical else h["number"]
        return word(present(rpc("eth_call", params, at), "missing historical token read"))

    decimals = dict(token=spec.token, blockHash=anchor["hash"], result=read(DECIMALS, anchor))
    for b in [anchor, *blocks]:
        for account in spec.accounts:
            balances.append(dict(blockNumber=b["number"], blockHash=b["hash"], token=spec.token,
                                 account=account, result=read(BALANCE + "0"*24 + account[2:], b)))
    direct = dict(chainId=chain, anchor=anchor, blocks=blocks, transactions=transactions,
                  receipts=receipts, balances=balances, decimals=decimals)
    full = None
    if spec.accounts and len(all_receipts) > len(receipts):
        full = {**direct, "receipts": all_receipts}
        del full["transactions"]
    return direct, full


def confirm(rpc, branch):
    for old in [branch["anchor"], *branch["blocks"]]:
        now = header(rpc, quantity(old["number"]))
        require(all(now[k] == old[k] for k in ("hash", "parentHash", "transactions")),
                "chain changed during capture, retry with a stable anchor")
    for old in branch["receipts"]:
        now = present(rpc("eth_getTransactionReceipt", old["transactionHash"]), "receipt no longer canonical")
        require(all(now[k] == old[k] for k in ("blockHash", "blockNumber", "transactionIndex",
                                                "transactionHash", "logs", "status")),
                "selected receipt changed during capture")
    require(quantity(rpc("eth_chainId")) == quantity(branch["chainId"]), "endpoint changed chain")


def collect(selection_doc, deployment, policy, providers, bulk=False, canonical=False):
    src, dst = branches(selection_doc, deployment, policy)
    left, _ = acquire(providers[0], src, canonical=canonical)
    right, history = acquire(providers[1], dst, bulk, canonical)
    # Re-read both branches after the last token observation.
    confirm(providers[0], left)
    confirm(providers[1], right)
    return left, right, history
