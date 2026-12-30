"""A deliberately small subset of EVM JSON-RPC with a file replay transport."""
from __future__ import annotations

from contextlib import closing
from http.client import HTTPConnection, HTTPException, HTTPSConnection
import itertools
import json
import os
import re
from urllib.parse import urlsplit

from factory.projects import Failure, equal_json, parse_json
from factory.acceptance.protocol import require


class Pending(Exception):
    """A requested observation has not arrived yet."""


LIMIT = 8 << 20
DECIMALS = "0x313ce567"
BALANCE = "0x70a08231"
READS = {"eth_chainId", "eth_getBlockByNumber", "eth_getTransactionByHash",
         "eth_getTransactionReceipt", "eth_getBlockReceipts", "eth_call"}


def quantity(x):
    require(isinstance(x, str) and re.fullmatch(r"0x(?:0|[1-9A-Fa-f][0-9a-fA-F]{0,63})", x),
            "non-canonical JSON-RPC quantity")
    return int(x, 16)


def word(x, n=32):
    require(isinstance(x, str) and re.fullmatch("0x[a-fA-F0-9]{" + str(n * 2) + "}", x),
            f"expected a {n}-byte hexadecimal string")
    return x.lower()


def historical_result(row):
    if row.get("result") is None:
        raise Pending("missing historical token read")
    return word(row["result"])


def guard(method, args):
    require(method in READS, "unsupported RPC method")
    if method == "eth_call":
        require(len(args) == 2 and type(args[0]) is dict and args[0].keys() == {"to", "data"} and
                re.fullmatch("0x[a-f0-9]{40}", args[0]["to"]) and
                (args[0]["data"] == DECIMALS or re.fullmatch(BALANCE + "0{24}[a-f0-9]{40}", args[0]["data"])),
                "expected a historical ERC-20 read")
        if type(args[1]) is dict:
            require(args[1].keys() == {"blockHash", "requireCanonical"} and args[1]["requireCanonical"] is True,
                    "expected an explicit canonical block")
            word(args[1]["blockHash"])
        else:
            quantity(args[1])


class Endpoint:
    """Take the URL only from operator-supplied environment variables. Never follow redirects."""
    def __init__(self, side):
        self.side = side
        name = "LF_" + side.upper() + "_RPC"
        raw = os.environ.get(name, "")
        require(not re.search(r"[\x00-\x20\x7f]", raw), f"malformed endpoint in {name}")
        try:
            endpoint = urlsplit(raw)
            self.host, self.port = endpoint.hostname, endpoint.port
        except ValueError:
            raise Failure(f"malformed endpoint in {name}") from None
        local = self.host in {"localhost", "127.0.0.1", "::1"}
        require(self.host and not endpoint.fragment and endpoint.username is None and
                (endpoint.scheme == "https" or local and endpoint.scheme == "http"),
                f"set {name} to HTTPS or loopback HTTP without userinfo")
        self.connection = HTTPSConnection if endpoint.scheme == "https" else HTTPConnection
        self.path = endpoint.path or "/"
        if endpoint.query:
            self.path += "?" + endpoint.query
        self.counter = itertools.count(1)

    def __call__(self, method, *args):
        guard(method, args)
        n = next(self.counter)
        body = json.dumps(dict(jsonrpc="2.0", id=n, method=method, params=args)).encode()
        try:
            with closing(self.connection(self.host, self.port, timeout=30)) as conn:
                conn.request("POST", self.path, body,
                             {"Content-Type": "application/json", "Accept": "application/json"})
                response = conn.getresponse()
                require(response.status == 200, "RPC HTTP response was not successful")
                data = response.read(LIMIT + 1)
            require(len(data) <= LIMIT, "RPC reply too large")
            doc = parse_json(data.decode("utf-8"), method)
            require(type(doc) is dict and doc.get("jsonrpc") == "2.0" and type(doc.get("id")) is int
                    and doc["id"] == n and "result" in doc and "error" not in doc, "bad RPC reply")
            return doc["result"]
        except (Failure, HTTPException, OSError, ValueError, OverflowError, RecursionError):
            # The URL and provider error bodies can contain credentials.
            raise Failure(f"{self.side} {method} failed or produced an invalid response") from None


class Replay:
    """Present a saved branch through the same RPC calls without opening a socket."""
    def __init__(self, data, *, defer_missing=False):
        self.chain = data["chainId"]
        anchor, scale = data["anchor"], data["decimals"]
        self.headers = {quantity(b["number"]): b for b in [anchor, *data["blocks"]]}
        self.by_hash = {word(b["hash"]): n for n, b in self.headers.items()}
        require(len(self.headers) == len(self.by_hash), "reused block hash in one branch")
        self.missing = False

        def index(rows, key):
            require(type(rows) is list, "expected an array of recorded responses")
            found = {}
            for row in rows:
                if row is None:
                    self.missing = True
                    continue
                require(type(row) is dict and key in row, "malformed recorded transaction or receipt")
                tx = word(row[key])
                require(tx not in found, "duplicate recorded response")
                found[tx] = row
            return found

        self.txs = index(data["transactions"], "hash")
        self.receipts = index(data["receipts"], "transactionHash")
        # A height-only eth_call replay must never relabel a read from a different fork.
        token = word(scale["token"], 20)
        require(word(scale["blockHash"]) == word(anchor["hash"]), "decimals read outside recorded anchor")
        self.words = {(token, DECIMALS, quantity(anchor["number"])): historical_result(scale)}
        for value in data["balances"]:
            height = quantity(value["blockNumber"])
            require(height in self.headers and word(value["blockHash"]) == word(self.headers[height]["hash"]),
                    "balance read outside recorded branch")
            require(word(value["token"], 20) == token, "balance read for a different token")
            selector = BALANCE + "0"*24 + word(value["account"], 20)[2:]
            self.words[token, selector, height] = historical_result(value)
        require(len(self.headers) == 1 + len(data["blocks"]) and len(self.words) == 1 + len(data["balances"]),
                "duplicate recorded response")
        if self.missing and not defer_missing:
            self.check_slots()
            raise Pending("missing recorded transaction or receipt")

    def check_slots(self):
        """A null elsewhere must not hide a contradictory surviving slot."""
        for table in (self.txs, self.receipts):
            for tx, row in table.items():
                block = self.headers.get(quantity(row["blockNumber"]))
                pos = quantity(row["transactionIndex"])
                require(block is not None and word(row["blockHash"]) == word(block["hash"])
                        and pos < len(block["transactions"]) and word(block["transactions"][pos]) == tx,
                        "recorded transaction or receipt outside its block slot")

    def check_merchant(self, data):
        """Check the shared observations before filling in unrelated receipts."""
        full = Replay({"transactions": [], **data}, defer_missing=True)
        require(quantity(self.chain) == quantity(full.chain), "recorded merchant chain ID differs")
        expected = {word(tx) for b in data["blocks"] for tx in b["transactions"]}

        def compare(label, direct, observed):
            require(direct.keys() <= expected and observed.keys() <= expected,
                    f"recorded {label} outside merchant branch")
            for tx in direct.keys() & observed.keys():
                require(equal_json(direct[tx], observed[tx]), f"conflicting recorded {label}")

        compare("receipt", self.receipts, full.receipts)
        if "transactions" in data:
            compare("transaction", self.txs, full.txs)
        # Merchant exports may omit intermediate balances. The endpoints
        # must be present, and every supplied read must match the bridge.
        require(full.words.items() <= self.words.items(), "conflicting historical token reads")
        if self.missing or full.missing or self.txs.keys() != self.receipts.keys() or (
                full.receipts.keys() != expected or "transactions" in data and full.txs.keys() != expected):
            self.check_slots()
            full.check_slots()
            raise Pending("incomplete recorded destination or merchant transaction or receipt")
        ends = {min(self.headers), max(self.headers)}
        if any(k[2] in ends and k not in full.words for k in self.words):
            raise Pending("missing opening or closing merchant balance")

    def __call__(self, method, *args):
        guard(method, args)
        if method == "eth_chainId":
            return self.chain
        if method == "eth_getBlockByNumber":
            return self.headers.get(quantity(args[0]))
        if method == "eth_getTransactionByHash":
            return self.txs.get(word(args[0]))
        if method == "eth_getTransactionReceipt":
            return self.receipts.get(word(args[0]))
        if method == "eth_getBlockReceipts":
            return [self.receipts.get(word(h)) for h in self.headers[quantity(args[0])]["transactions"]]
        block = self.by_hash.get(word(args[1]["blockHash"])) if type(args[1]) is dict else quantity(args[1])
        return self.words.get((args[0]["to"], args[0]["data"], block))
