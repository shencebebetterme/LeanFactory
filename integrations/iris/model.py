"""Strict acquisition checks before the independent CCTP and ledger proofs."""
from __future__ import annotations

from dataclasses import dataclass, field
import re
import struct

from factory.acceptance.protocol import natural, require
from integrations.credit.runtime import decode

MAIN = "iris-api.circle.com"
TEST = "iris-api-sandbox.circle.com"
LOCAL = "synthetic-local"
HOSTS = (MAIN, TEST)
# Circle domains and EVM chain IDs are distinct numbering schemes. The
# registry is deliberately finite. See the two Circle tables in README.md.
CHAINS = {
    0: (1, 11155111), 1: (43114, 43113), 2: (10, 11155420), 3: (42161, 421614),
    6: (8453, 84532), 7: (137, 80002), 10: (130, 1301), 11: (59144, 59141),
    12: (81224, 812242), 13: (146, None), 14: (480, 4801), 15: (143, 10143),
    16: (1329, 1328), 18: (50, 51), 19: (999, 998), 21: (57073, 763373),
    22: (98866, 98867), 26: (5042, 5042002), 28: (3343, 33431), 29: (1776, 1439),
    30: (2818, 2910), 31: (1672, 688689), 32: (25, 338), 33: (9745, 9746), 37: (196, 1952),
}
# Arbitrum-stack destination expiry uses an L1 height. The paired direct
# RPC verifier expects block.number to agree with the exported RPC height.
L1_EXPIRY = {3, 22, 28}
QUERY = re.compile(r"/v2/messages/(0|[1-9][0-9]{0,9})\?transactionHash=(0x[0-9a-fA-F]{64})")
REGISTRATION = {"version", "route", "sourceChainId", "sourceTransmitter", "destinationTransmitter",
                "sourceMinter", "sourceDepth", "destinationDepth"}
ROUTE = {"source", "destination", "destinationChainId", "sender", "receiver", "burnToken",
         "mintToken", "feeRecipient"}
ORDER = {"order", "transactionHash", "depositor", "maxFee", "beneficiary", "net", "chainId", "token"}
ITEM = {"status", "message", "eventNonce", "attestation", "decodedMessage", "cctpVersion",
        "delayReason", "forwardState", "forwardTxHash", "destinationMintTxHash"}
MESSAGE = struct.Struct(">III32s32s32s32sIII32s32s32s32s32s32s32s")


def octets(value, width=None):
    require(type(value) is str and (width is None or len(value) == 2 + 2*width) and
            re.fullmatch(r"0x(?:[a-fA-F0-9]{2})*", value), "invalid hexadecimal bytes")
    return bytes.fromhex(value[2:])


def fixed(value, size=32):
    raw = octets(value, size)
    require(any(raw), "zero address or hash")
    return raw


def decimal(value):
    require(type(value) is str and re.fullmatch("0|[1-9][0-9]{0,77}", value), "invalid decimal amount")
    return natural(int(value))


def nonce(value):
    return int.from_bytes(fixed(value), "big") if type(value) is str and value.startswith("0x") else decimal(value)


def plan(registration, orders, host):
    """Validate all orders, hashes and both chain identities before a GET."""
    r = registration
    require(type(r) is dict and REGISTRATION <= r.keys() <= REGISTRATION | {"destinationMinter"}
            and natural(r["version"]) == 1, "expected a version 1 registration without links")
    a = r["route"]
    require(type(a) is dict and a.keys() == ROUTE, "invalid route")
    src, dst = natural(a["source"], 32), natural(a["destination"], 32)
    sc = natural(r["sourceChainId"], minimum=1)
    dc = natural(a["destinationChainId"], minimum=1)
    require(src != dst and sc != dc, "identical source and destination")
    if host == LOCAL:
        require((src, dst, sc, dc) == (0, 6, 31336, 31337), "unexpected local fixture route")
    else:
        require(host in HOSTS, "unrecognized Circle environment")
        index = HOSTS.index(host)
        require(src in CHAINS and dst in CHAINS and dst not in L1_EXPIRY and
                CHAINS[src][index] == sc and CHAINS[dst][index] == dc,
                "domain, chain or environment mismatch, or unsupported destination height")
    for name in ("sourceDepth", "destinationDepth"):
        require(natural(r[name], 16, minimum=1) < 64, "unattainable confirmation policy")
    source = [r["sourceTransmitter"], r["sourceMinter"], a["sender"], a["burnToken"]]
    destination = [r["destinationTransmitter"], a["receiver"], a["mintToken"]]
    if "destinationMinter" in r:
        destination.append(r["destinationMinter"])
    for group in (source, destination):
        require(len({fixed(x, 20) for x in group}) == len(group), "duplicate contract on one chain")
    treasury = fixed(a["feeRecipient"], 20)
    require(type(orders) is list and 1 <= len(orders) <= 16, "expected 1 to 16 merchant orders")
    by_tx, seen = {}, set()
    for o in orders:
        require(type(o) is dict and o.keys() == ORDER, "invalid merchant order fields")
        identity = natural(o["order"], 64, minimum=1)
        tx = fixed(o["transactionHash"])
        require(identity not in seen and tx not in by_tx, "duplicate order or source transaction")
        fixed(o["depositor"], 20)
        natural(o["maxFee"])
        natural(o["net"], minimum=1)
        require(fixed(o["beneficiary"], 20) != treasury and natural(o["chainId"]) == dc and
                fixed(o["token"], 20) == fixed(a["mintToken"], 20), "merchant route mismatch")
        seen.add(identity)
        by_tx[tx] = o
    return Archive(host, a, by_tx)


def wire_fields(raw):
    parts = (int.from_bytes(x, "big") if isinstance(x, bytes) else x for x in MESSAGE.unpack(raw))
    (v, src, dst, event, sender, recipient, caller, minimum, executed, body_v,
     token, beneficiary, gross, depositor, cap, fee, expiry) = parts
    require(v == body_v == 1 and event > 0 and caller < 2**160,
            "unsupported V2 message layout, caller or nonce")
    require(minimum in (1000, 2000) and executed in (1000, 2000) and executed >= minimum,
            "invalid finality thresholds")
    require(fee <= cap < gross, "fee exceeds policy")
    header = dict(version=v, sourceDomain=src, destinationDomain=dst, nonce=event, sender=sender,
                  recipient=recipient, destinationCaller=caller, minFinalityThreshold=minimum,
                  finalityThresholdExecuted=executed, messageBody=raw[148:])
    body = dict(version=body_v, burnToken=token, mintRecipient=beneficiary, amount=gross,
                messageSender=depositor, maxFee=cap, feeExecuted=fee, expirationBlock=expiry, hookData=b"")
    return header, body


def check_view(record, expected):
    if record is None:
        return
    require(type(record) is dict and record.keys() <= expected.keys(), "unexpected decoded fields")
    for name, value in record.items():
        if value is None:
            continue
        if name in ("sender", "recipient", "destinationCaller", "burnToken", "mintRecipient", "messageSender"):
            address = octets(value)
            require(len(address) in (20, 32) and not any(address[:-20]), "invalid address width")
            actual = int.from_bytes(address, "big")
        elif name == "nonce":
            actual = nonce(value)
        elif name == "messageBody":
            actual = octets(value, 228)
        elif name == "hookData":
            actual = b"" if value == "" else octets(value, 0)
        elif name == "version" and type(value) is int:
            actual = value
        else:
            actual = decimal(value)
        require(actual == expected[name], "decoded and raw message disagree")


def complete(item, route, order):
    require(item["status"] == "complete" and natural(item["cctpVersion"]) == 2, "unsupported message status")
    require(item.get("delayReason") in (None, "insufficient_fee", "amount_above_max",
                                        "insufficient_allowance_available")
            and item.get("forwardState") in (None, "COMPLETE"), "unexpected delay or forwarding state")
    signature = octets(item["attestation"])
    require(65 <= len(signature) <= 1040 and len(signature) % 65 == 0 and any(signature),
            "invalid attestation shape")
    raw = octets(item["message"], MESSAGE.size)
    h, b = wire_fields(raw)
    require(h["sourceDomain"] == route["source"] and h["destinationDomain"] == route["destination"]
            and h["sender"] == int(route["sender"],16) and h["recipient"] == int(route["receiver"],16)
            and b["burnToken"] == int(route["burnToken"],16), "raw message differs from registered route")
    require(b["mintRecipient"] == int(order["beneficiary"],16) and
            b["messageSender"] == int(order["depositor"],16) and b["maxFee"] == order["maxFee"]
            and b["amount"] - b["feeExecuted"] == order["net"], "message differs from merchant order")
    require(nonce(item["eventNonce"]) == h["nonce"], "event nonce differs from native message")
    decoded = item.get("decodedMessage")
    if decoded is not None:
        require(type(decoded) is dict, "unexpected decoded message")
        check_view({k: v for k, v in decoded.items() if k != "decodedMessageBody"}, h)
        check_view(decoded.get("decodedMessageBody"), b)
    mints = {fixed(item[k]) for k in ("forwardTxHash", "destinationMintTxHash") if item.get(k) is not None}
    require(len(mints) <= 1, "conflicting destination hints")
    return h["nonce"], raw[:144] + raw[148:344], mints


@dataclass
class Archive:
    origin: str
    route: dict
    orders: dict
    latest: dict = field(default_factory=dict)
    terms: dict = field(default_factory=dict)
    nonces: dict = field(default_factory=dict)
    mints: dict = field(default_factory=dict)
    mint_sources: dict = field(default_factory=dict)
    requests: list = field(default_factory=list)
    bodies: dict = field(default_factory=dict)
    size: int = 0

    def path(self, tx):
        require(tx in self.orders, "unknown source transaction")
        return f'/v2/messages/{self.route["source"]}?transactionHash=0x{tx.hex()}'

    def add(self, path, status, body):
        match = QUERY.fullmatch(path) if type(path) is str else None
        require(match and int(match[1]) == self.route["source"], "unexpected query path or source domain")
        tx = fixed(match[2])
        require(tx in self.orders, "unregistered source transaction")
        require(len(self.requests) < 64 and self.size + len(body) <= 4 << 20, "response budget exceeded")
        require(type(status) is int and status in (200, 404), "unexpected HTTP status")
        doc = decode(body)
        require(type(doc) is dict, "expected a JSON response")
        item = None
        if status == 404:
            require(not doc.get("messages"), "unexpected 404 message")
        else:
            require(doc.keys() <= {"messages", "sourceTxHash"} and type(doc["messages"]) is list
                    and len(doc["messages"]) <= 1, "expected at most one direct burn")
            if doc["messages"]:
                item = doc["messages"][0]
                require(type(item) is dict and item.keys() <= ITEM, "unknown message fields")
        if "sourceTxHash" in doc:
            require(fixed(doc["sourceTxHash"]) == tx, "response is for a different source transaction")
        self.latest[tx] = False
        if item is not None:
            if item["status"] in ("pending", "pending_confirmations"):
                require(item.get("message") in (None, "0x") and item.get("attestation") in (None, "0x", "PENDING")
                        and ("cctpVersion" not in item or natural(item["cctpVersion"]) == 2),
                        "contradictory pending observation")
            else:
                require("sourceTxHash" in doc, "missing source transaction hash")
                event, immutable, hashes = complete(item, self.route, self.orders[tx])
                require(self.nonces.setdefault(event, tx) == tx, "reused nonce across source transactions")
                require(self.terms.setdefault(tx, immutable) == immutable, "inconsistent re-attestation")
                for h in hashes:
                    require(self.mints.setdefault(tx, h) == h, "changed destination transaction")
                    require(self.mint_sources.setdefault(h, tx) == tx,
                            "two source transactions name one direct destination mint")
                self.latest[tx] = True
        name = f"{len(self.requests)+1:03d}.json"
        self.requests.append(dict(method="GET", path=path, httpStatus=status, file=name))
        self.bodies[name] = body
        self.size += len(body)
