"""Render the integer table from Projection.lean without losing EVM identifier width."""

import re

from .runtime import require


def journal_gap(ledger):
    """Keep the child checker’s specific excess or missing posting, including its branch."""
    frame, items = ledger["frame"], ledger["discrepancy"]
    require(type(frame) is int and 0 <= frame < 2**32 and type(items) is dict and
            items.keys() == {"extra", "missing"} and any(items.values()), "missing posting witness")
    for row in items.values():
        if row is None:
            continue
        require(type(row) is dict and set(row) ==
                {"chainId", "token", "blockHash", "txHash", "logIndex", "orderId", "delta"},
                "unexpected posting witness")
        for key in ("chainId", "logIndex", "orderId", "delta"):
            n = row[key]
            require(type(n) is int and n.bit_length() <= 256 and (key == "delta" or n >= 0),
                    "invalid posting witness amount or index")
        for key, width in (("blockHash", 64), ("txHash", 64), ("token", 40)):
            v = row[key]
            require(type(v) is str and re.fullmatch(r"0x[0-9a-f]+", v) and len(v) == width + 2,
                    "invalid posting witness identity")
    left, right = items["extra"], items["missing"]
    crossed = left is not None and right is not None and left["orderId"] != right["orderId"] and all(
        left[k] == right[k] for k in left if k != "orderId")
    return dict(frame=frame, sameTransferDifferentOrder=crossed, **items)

TESTS = ("mintProfile", "tokenPrecision", "sharedHeaders", "sharedBalances", "sharedReceipts",
         "destinationChain", "mintToken", "invoiceRegistry", "receiptKeys",
         "historicalMints", "currentTransfers", "transactionPositions", "activePostings")
HEADER = ("sourceDomain", "destinationDomain", "sourceChainId", "chainId", "token",
          "sourceSuccessors", "destinationSuccessors", "decimals", "merchantChainId",
          "merchantToken", "merchantDecimals", "confirmations", "burned", "fees", "minted",
          "merchantNet", "awaitingDepthOrBranch", "orders", "views", "transfers")
ENTRY = ("orderId", "nonce", "chainId", "token", "blockHash", "transactionHash", "logIndex",
         "blockNumber", "transactionIndex", "beneficiary", "net", "sourceTransactionHash", "gross",
         "maxFee", "fee", "minimumFinality", "finality", "registeredBeneficiary", "registeredDue",
         "depth", "netOnOrderAndKey", "netOnKey", "netOnOrder", "samePosition", "eligible", "bridgeDepthMet")
VIEW = ("headNumber", "headHash", "events", "confirmed", "rows", "netChange", "posted")
TRANSFER = ("chainId", "token", "blockHash", "transactionHash", "logIndex", "blockNumber",
            "transactionIndex", "sender", "recipient", "units")
RECEIPT = ("view", "orderId", "chainId", "blockHash", "transactionHash", "transactionIndex",
           "bridgeStatus", "merchantStatus", "bridgeLogs", "merchantLogs", "firstDifferentLog",
           "sameMetadata", "sameReceipt")
ADDRESSES = {"token", "merchantToken", "beneficiary", "registeredBeneficiary", "sender", "recipient"}
WORDS = {"blockHash", "transactionHash", "sourceTransactionHash", "headHash", "nonce"}


def format_row(keys, vals):
    item = dict(zip(keys, vals, strict=True))
    for key, value in item.items():
        if key in ADDRESSES | WORDS:
            width = 40 if key in ADDRESSES else 64
            require(0 <= value < 16**width, "out-of-range EVM word")
            item[key] = f"0x{value:0{width}x}"
        elif key in {"eligible", "samePosition", "bridgeDepthMet", "sameMetadata", "sameReceipt"}:
            require(value in (0, 1), "invalid marker")
            item[key] = bool(value)
    return item


def describe(observations):
    flags, (confirmed, closed, depth), rows, missing, shared = observations
    checks = dict(zip(TESTS, flags, strict=True))
    header = format_row(HEADER, rows[0])
    n = 1 + header["orders"]
    m = n + header["views"]
    require(len(rows) == m + header["transfers"], "unexpected accounting table size")
    entries = [format_row(ENTRY, x) for x in rows[1:n]]
    views = [format_row(VIEW, x) for x in rows[n:m]]
    transfers = [format_row(TRANSFER, x) for x in rows[m:]]
    details = dict(checks=checks, failed=[k for k, value in checks.items() if not value],
                   unmatchedOrders=missing, allConfirmed=confirmed, merchantClosed=closed, bridgeDepthMet=depth,
                   window=header, entries=entries, snapshots=views, merchantTransfers=transfers)
    details["sharedReceipts"] = [format_row(RECEIPT, r) for r in shared]
    require(all(r["sameReceipt"] for r in details["sharedReceipts"]) == checks["sharedReceipts"],
            "inconsistent shared receipt comparison")
    if not all(flags):
        summary = "The local checks passed separately. Joint evidence disagrees on " + ", ".join(details["failed"]) + "."
        return "refuted", summary, details, None
    if not confirmed:
        summary = "The book reconciles. At least one mint is absent from the latest branch or lacks confirmations."
        return "pending", summary, details, None
    if not depth:
        summary = "The book reconciles, but the merchant tip lacks the bridge's required successor blocks."
        return "pending", summary, details, None
    require(closed and not missing, "inconsistent merchant closure")
    summary = (f"{len(entries)} CCTP mints matched their exact confirmed transfers and merchant postings "
               f"for {header['merchantNet']} atomic units.")
    credits = [dict(sourceDomain=header["sourceDomain"], nonce=e["nonce"], chainId=e["chainId"],
                    transactionHash=e["transactionHash"], logIndex=e["logIndex"]) for e in entries]
    return "accepted", summary, details, credits
