from copy import deepcopy
from http.client import InvalidURL
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

from factory.acceptance.trees import read_document
from factory.projects import HERE, Failure
from integrations.rpc.__main__ import prepare, read_export
from integrations.rpc.capture import collect
from integrations.rpc.provider import Endpoint, Pending, Replay, guard


class Rpc(unittest.TestCase):
    def setUp(self):
        self.example = HERE / "integrations" / "credit" / "sample"
        self.a, self.b = read_export(self.example)
        self.spec = json.loads(prepare(self.example)["transactions.json"])
        self.deployment = read_document(self.example / "bridge/deployment.json")
        self.policy = read_document(self.example / "merchant/policy.json")

    def collect(self, providers=None, bulk=False):
        return collect(self.spec, self.deployment, self.policy, providers or (Replay(self.a), Replay(self.b)), bulk)

    def archive(self, view):
        with TemporaryDirectory() as tmp:
            folder = Path(tmp)
            (folder / "bridge").mkdir()
            (folder / "merchant").mkdir()
            for name, data in (("bridge/source.json", self.a), ("bridge/destination.json", self.b),
                               ("merchant/views.json", view)):
                (folder / name).write_text(json.dumps(data), encoding="utf-8")
            return read_export(folder)

    def test_exact_rpc_replay(self):
        self.assertEqual(self.collect(), (self.a, self.b, None))
        self.assertEqual(self.collect(bulk=True), (self.a, self.b, None))
        del self.spec["sourceAnchor"], self.spec["destinationTip"]
        self.spec["destination"].reverse()
        self.assertEqual(self.collect(), (self.a, self.b, None))

    def test_block_hash_selector_is_strict(self):
        seen = []

        def provider(data):
            rpc = Replay(data)

            def checked(method, *args):
                if method == "eth_call":
                    self.assertEqual(set(args[1]), {"blockHash", "requireCanonical"})
                    self.assertIs(args[1]["requireCanonical"], True)
                    self.assertIn(args[1]["blockHash"], rpc.by_hash)
                    seen.append(args)
                return rpc(method, *args)

            return checked

        actual = collect(self.spec, self.deployment, self.policy, (provider(self.a), provider(self.b)),
                         bulk=True, canonical=True)
        self.assertEqual(actual, (self.a, self.b, None))
        self.assertEqual(len(seen), 2 + len(self.b["balances"]))
        call, at = seen[-1]
        for selector in ({"blockHash": at["blockHash"]}, {**at, "requireCanonical": 1},
                         {**at, "requireCanonical": False}, {**at, "blockNumber": "0x1"}):
            with self.assertRaises(Failure):
                guard("eth_call", (call, selector))
        self.assertIsNone(Replay(self.b)("eth_call", call, {**at, "blockHash": "0x" + "ff" * 32}))

    def test_hash_only_does_not_retry_using_a_height(self):
        rpc = Replay(self.a)
        reads = []

        def unsupported(method, *args):
            if method == "eth_call":
                reads.append(args[1])
                raise Failure("no block hash support")
            return rpc(method, *args)

        with self.assertRaisesRegex(Failure, "block hash"):
            collect(self.spec, self.deployment, self.policy, (unsupported, Replay(self.b)), canonical=True)
        self.assertEqual(reads, [{"blockHash": self.a["anchor"]["hash"], "requireCanonical": True}])

    def test_full_merchant_window(self):
        # Keep the direct calls selected. The ledger also needs an unrelated receipt.
        block = self.b["blocks"][2]
        tx = "0x" + "dd" * 32
        block["transactions"].append(tx)
        r = dict(transactionHash=tx, transactionIndex="0x0", blockHash=block["hash"],
                 blockNumber=block["number"], logs=[], status="0x1")
        self.b["receipts"].append(r)
        for bulk in (False, True):
            _, direct, whole = self.collect(bulk=bulk)
            self.assertNotIn(r, direct["receipts"])
            self.assertEqual(whole["receipts"], self.b["receipts"])
            self.assertNotIn("transactions", whole)
        self.b["receipts"].pop()
        with self.assertRaises(Pending):
            self.collect()

    def test_recorded_merchant_window(self):
        # An independent full view may order responses differently, omit
        # transaction bodies and include only opening and closing balances.
        block = self.b["blocks"][-1]
        tx = "0x" + "ab" * 32
        block["transactions"].append(tx)
        extra = dict(transactionHash=tx, transactionIndex="0x0", blockHash=block["hash"],
                     blockNumber=block["number"], logs=[], status="0x1")
        full = deepcopy(self.b)
        del full["transactions"]
        full["receipts"].append(extra)
        full["receipts"].reverse()
        ends = {full["anchor"]["hash"], block["hash"]}
        full["balances"] = [r for r in reversed(full["balances"]) if r["blockHash"] in ends]
        saved = self.archive(full)
        for bulk in (False, True):
            a, b, merchant = self.collect(tuple(map(Replay, saved)), bulk)
            self.assertEqual((a, b), (self.a, self.b))
            self.assertEqual(merchant["receipts"], [*self.b["receipts"], extra])
        full["transactions"] = self.b["transactions"]
        with self.assertRaisesRegex(Pending, "transaction"):
            self.archive(full)
        del full["transactions"]
        extra["transactionHash"] = "0x" + "cd" * 32
        with self.assertRaisesRegex(Failure, "outside merchant branch"):
            self.archive(full)

    def test_conflicting_recorded_views(self):
        bad = "0x" + "de" * 32
        for path, value, message in (
            (("chainId",), "0x1", "chain ID"),
            (("anchor", "hash"), bad, "same blocks"),
            (("blocks", 1, "parentHash"), bad, "same blocks"),
            (("decimals", "blockHash"), bad, "anchor"),
            (("decimals", "result"), bad, "historical token"),
            (("balances", 1, "blockHash"), bad, "branch"),
            (("balances", 2, "result"), bad, "historical token"),
            (("balances", -1, "result"), bad, "historical token"),
            (("transactions", 0, "input"), bad, "transaction"),
            (("receipts", 0, "status"), "0x0", "receipt"),
            (("receipts", 0, "logs", -1, "data"), bad, "receipt"),
            (("receipts", 0, "logs"), self.b["receipts"][0]["logs"][:1], "receipt"),
        ):
            with self.subTest(path=path):
                full = deepcopy(self.b)
                target = full
                for key in path[:-1]:
                    target = target[key]
                target[path[-1]] = value
                with self.assertRaisesRegex(Failure, message):
                    self.archive(full)

    def test_missing_recorded_observations(self):
        for key in ("receipts", "transactions", "balances"):
            with self.subTest(key=key):
                full = deepcopy(self.b)
                full[key].pop()
                with self.assertRaises(Pending):
                    self.archive(full)
        full = deepcopy(self.b)
        self.b["receipts"].pop()
        with self.assertRaises(Pending):
            self.archive(full)

    def test_recorded_call_location(self):
        # Even a single-file recording cannot move reads between two blocks.
        for branch in (self.a, self.b):
            saved = deepcopy(branch)
            saved["decimals"]["blockHash"] = branch["blocks"][0]["hash"]
            with self.assertRaisesRegex(Failure, "anchor"):
                Replay(saved)
        for key, value in (("blockNumber", "0xffff"), ("blockHash", self.b["anchor"]["hash"]),
                           ("token", "0x" + "ff" * 20)):
            with self.subTest(key=key):
                saved = deepcopy(self.b)
                saved["balances"][-1][key] = value
                with self.assertRaisesRegex(Failure, "balance read"):
                    Replay(saved)

    def test_null_historical_observation(self):
        for row in (self.a["decimals"], self.b["decimals"], self.b["balances"][0]):
            old = row["result"]
            row["result"] = None
            with self.assertRaisesRegex(Pending, "historical"):
                self.collect()
            row["result"] = old

    def test_endpoint_switch_between_reads(self):
        rpc = Replay(self.b)
        chains = iter([self.b["chainId"], "0x1"])

        def changed(method, *args):
            return next(chains) if method == "eth_chainId" else rpc(method, *args)

        with self.assertRaisesRegex(Failure, "endpoint changed chain"):
            self.collect((Replay(self.a), changed))

    def test_reorg_between_reads(self):
        rpc = Replay(self.a)
        reads = 0

        def changed(method, *args):
            nonlocal reads
            current = rpc(method, *args)
            if method == "eth_getBlockByNumber" and args[0] == self.a["anchor"]["number"]:
                reads += 1
                if reads > 1:
                    return {**current, "hash": "0x" + "ee" * 32}
            return current
        with self.assertRaisesRegex(Failure, "chain changed"):
            self.collect((changed, Replay(self.b)))

    def test_bad_evidence(self):
        self.b["receipts"][0]["transactionIndex"] = "0x1"
        with self.assertRaisesRegex(Failure, "slot"):
            self.collect()
        self.b["receipts"].pop(0)
        with self.assertRaises(Pending):
            self.collect()
        self.b["chainId"] = "0x1"
        with self.assertRaisesRegex(Failure, "chain ID"):
            self.collect()
        self.spec["source"].append(self.spec["source"][0])
        with self.assertRaisesRegex(Failure, "distinct"):
            self.collect()

    def test_anchor_and_depth(self):
        last = self.spec["destinationTip"]
        self.spec["destinationTip"] -= 1
        with self.assertRaises(Pending):
            self.collect()
        self.spec["destinationTip"] = last
        self.policy["anchorHash"] = "0x" + "ab" * 32
        with self.assertRaisesRegex(Failure, "anchor"):
            self.collect()

    def test_exact_merchant_confirmations(self):
        # The last mint is in block 11, at tip 13 it has two successors
        # and three merchant confirmations, including the mint block itself.
        self.policy["confirmations"] = 3
        self.assertEqual(self.collect(), (self.a, self.b, None))
        self.policy["confirmations"] = 4
        with self.assertRaises(Pending):
            self.collect()
        del self.spec["destinationTip"]
        self.policy["confirmations"] = 3
        self.deployment["destinationDepth"] = 1
        self.assertEqual(self.collect(), (self.a, self.b, None))
        self.policy["confirmations"] = 0
        with self.assertRaises(Failure):
            self.collect()

    def test_read_scope(self):
        for method in ("eth_sendTransaction", "eth_sendRawTransaction", "personal_sign", "eth_sign"):
            with self.assertRaises(Failure):
                guard(method, [])
        with self.assertRaises(Failure):
            guard("eth_call", [{"to": self.policy["token"], "data": "0xdeadbeef"}, "latest"])
        for url in ("http://example.com/a", "https://user:key@host", "file:///tmp/x", "https://host/#abc"):
            with patch.dict("os.environ", LF_SOURCE_RPC=url), self.assertRaises(Failure):
                Endpoint("source")

    @patch.dict("os.environ", LF_SOURCE_RPC="https://example.invalid/secret-token")
    def test_bad_provider_is_redacted(self):
        for body in (b'{"id":2,"result":null,"jsonrpc":"2.0"}', b'{"id":true,"result":1,"jsonrpc":"2.0"}',
                     b'{"id":1,"result":1,"result":2,"jsonrpc":"2.0"}',
                     b'{"id":1,"error":"secret-token","jsonrpc":"2.0"}'):
            rpc = Endpoint("source")
            rpc.connection = Mock()
            response = rpc.connection.return_value.getresponse.return_value
            response.status = 200
            response.read.return_value = body
            with self.assertRaises(Failure) as raised:
                rpc("eth_chainId")
            self.assertNotIn("secret-token", str(raised.exception))
            rpc.connection.return_value.close.assert_called_once()

    def test_bad_endpoint_is_redacted(self):
        for url in ("https://secret-token bogus.invalid/path", "https://x.invalid/secret-token\n",
                    "https://x.invalid:secret-token/"):
            with patch.dict("os.environ", LF_SOURCE_RPC=url), self.assertRaises(Failure) as raised:
                Endpoint("source")
            self.assertNotIn("secret-token", str(raised.exception))
        with patch.dict("os.environ", LF_SOURCE_RPC="https://example.invalid/?key=secret-token"):
            for stage in ("open", "close"):
                rpc = Endpoint("source")
                rpc.connection = Mock()
                failure = InvalidURL("secret-token")
                if stage == "open":
                    rpc.connection.side_effect = failure
                else:
                    rpc.connection.return_value.close.side_effect = failure
                with self.assertRaises(Failure) as raised:
                    rpc("eth_chainId")
                self.assertNotIn("secret-token", str(raised.exception))
