"""Render the integer table from Projection.lean without losing EVM identifier width."""

from .runtime import require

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
