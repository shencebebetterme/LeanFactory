"""Read-only localhost bridge for the stock HTTP collector and each identified Anvil IPC peer."""

from collections import Counter
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
from secrets import token_hex
from threading import Thread

from factory.projects import Failure
from integrations.rpc.provider import guard, quantity, word

from .install import require


class Reader:
    def __init__(self, node, token, *, drop=False, pause=None):
        self.node, self.token = node, token
        self.drop, self.pause = drop, pause
        self.errors = []
        self.calls, self.hashes, self.batches = Counter(), Counter(), []
        self.injected = False

    def read(self, request):
        require(request.keys() == {"jsonrpc", "id", "method", "params"} and request["jsonrpc"] == "2.0"
                and type(request["id"]) is int and type(request["params"]) is list, "bad envelope")
        method, params = request["method"], request["params"]
        guard(method, params)
        if method == "eth_call":
            require(params[0]["to"] == self.token and type(params[1]) is dict,
                    "only canonical block-hash reads of the local token")
            block = params[1]["blockHash"]
            self.hashes[block] += 1
            if self.pause and self.pause[0] == block:
                # Only the controlling thread can replace a branch. The reader
                # pauses before forwarding this exact block hash to Anvil.
                _, ready, resume = self.pause
                ready.set()
                require(resume.wait(15), "timeout waiting for branch replacement")
        elif method == "eth_chainId":
            require(params == [], "unexpected chain ID query")
        elif method == "eth_getBlockByNumber":
            require(len(params) == 2 and params[1] is False, "expected block hash list")
            quantity(params[0])
        elif method == "eth_getBlockReceipts":
            require(len(params) == 1, "one height required")
            quantity(params[0])
        else:
            require(method in {"eth_getTransactionReceipt", "eth_getTransactionByHash"}
                    and len(params) == 1, "one hash required")
            word(params[0])

        self.calls[method] += 1
        reply = self.node.request(method, params)
        reply["id"] = request["id"]
        if "error" in reply:
            self.errors.append(dict(method=method, code=reply["error"]["code"]))
        if method == "eth_getBlockReceipts" and isinstance(reply.get("result"), list):
            rows = reply["result"]
            self.batches.append({"height": quantity(params[0]), "receipts": len(rows),
                                 "logs": sum(len(r["logs"]) for r in rows)})
            if self.drop and not self.injected:
                # Drop only a background approval, keeping both payment receipts intact.
                del rows[0]
                self.injected = True
        return reply

    def readings(self):
        return dict(requests=dict(self.calls), canonicalBlocks=dict(self.hashes),
                    bulk=self.batches, errors=self.errors)


@contextmanager
def serving(reader):
    path = "/" + token_hex(24)

    class Handler(BaseHTTPRequestHandler):
        def setup(self):
            self.request.settimeout(5)
            super().setup()

        def do_POST(self):
            try:
                n = int(self.headers["Content-Length"])
                require(self.path == path and 0 < n < 1024, "unexpected request")
                reply = reader.read(json.loads(self.rfile.read(n)))
            except (AttributeError, Failure, KeyError, OSError, TypeError, ValueError, RecursionError):
                self.send_error(400)
                return
            data = json.dumps(reply, separators=(",", ":")).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def log_message(self, *args):
            pass

    with HTTPServer(("127.0.0.1", 0), Handler) as server:
        thread = Thread(target=server.serve_forever, args=(.05,), daemon=True)
        thread.start()
        try:
            yield f"http://127.0.0.1:{server.server_port}{path}"
        finally:
            server.shutdown()
            thread.join()
