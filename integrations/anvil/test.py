"""Fast data and isolation tests. The two full CLI modes also replay the Lean checks."""

import csv
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from factory.acceptance.trees import read_document
from factory.projects import Failure
from integrations.rpc.__main__ import prepare, read_export
from integrations.rpc.capture import collect
from integrations.rpc.provider import DECIMALS, Replay

from .install import command
from .local import DESTINATION, OWNER, RELAY, SOURCE, clean_env
from .reader import Reader
from .review import FIXTURE, SAMPLE


class RecordingTests(unittest.TestCase):
    def setUp(self):
        self.deployment = read_document(SAMPLE / "bridge/deployment.json")
        self.policy = read_document(SAMPLE / "merchant/policy.json")
        self.selection = read_document(FIXTURE / "transactions.json")
        self.source, self.dest = read_export(SAMPLE)

    def capture(self, dst):
        return collect(self.selection, self.deployment, self.policy,
                       (Replay(self.source), dst), bulk=True, canonical=True)

    def test_native_roundtrip(self):
        left, right, full = self.capture(Replay(self.dest))
        self.assertEqual(left, read_document(SAMPLE / "bridge/source.json"))
        self.assertEqual(right, read_document(SAMPLE / "bridge/destination.json"))
        self.assertEqual(full, read_document(SAMPLE / "merchant/views.json"))
        self.assertEqual([len(h["transactions"]) for h in left["blocks"]], [2, 0, 0])
        self.assertEqual([len(h["transactions"]) for h in full["blocks"]], [4, 1, 0])
        self.assertEqual([len(r["logs"]) for r in full["receipts"]], [1, 4, 1, 6, 1])
        self.assertEqual([r["transactionHash"] for r in right["receipts"]],
                         self.selection["destination"][::-1])

    def test_all_read_modes(self):
        credit = Path(__file__).resolve().parent.parent / "credit"
        for case in (credit / "sample", credit / "sample-iris", SAMPLE):
            raw = read_export(case)
            deployment = read_document(case / "bridge/deployment.json")
            policy = read_document(case / "merchant/policy.json")
            selection = json.loads(prepare(case)["transactions.json"])
            baseline = collect(selection, deployment, policy, tuple(map(Replay, raw)))
            for bulk, canonical in ((True, False), (False, True), (True, True)):
                with self.subTest(case=case.name, bulk=bulk, canonical=canonical):
                    observed = collect(selection, deployment, policy, tuple(map(Replay, raw)),
                                       bulk=bulk, canonical=canonical)
                    self.assertEqual(observed, baseline)

    def test_unsigned_local_fixture(self):
        for seen, chain, actor, receiver in (
            (self.source, SOURCE, OWNER[SOURCE], self.deployment["route"]["sender"]),
            (self.dest, DESTINATION, RELAY, self.deployment["destinationTransmitter"]),
        ):
            self.assertEqual(seen["chainId"], hex(chain))
            self.assertEqual(len(seen["transactions"]), 2)
            for tx in seen["transactions"]:
                self.assertEqual((tx["from"], tx["to"], tx["chainId"]), (actor, receiver, hex(chain)))
                self.assertEqual((tx["value"], tx["r"], tx["s"]), ("0x0", "0x0", "0x0"))

    def test_same_amount_wrong_order(self):
        def rows(path):
            with path.open(newline="") as f:
                return list(csv.DictReader(f))

        exact = rows(SAMPLE / "merchant/journal.csv")
        wrong = rows(FIXTURE / "amount-only.csv")
        self.assertEqual([r.pop("order_id") for r in exact], ["4102", "4101"])
        self.assertEqual([r.pop("order_id") for r in wrong], ["4101", "4102"])
        self.assertEqual(exact, wrong)
        self.assertEqual([r["delta"] for r in wrong], ["1.000000", "1.000000"])

    def test_bulk_receipt_order(self):
        send = Replay(self.dest)

        def reorder(method, *args):
            data = send(method, *args)
            return data[::-1] if method == "eth_getBlockReceipts" else data

        with self.assertRaisesRegex(Failure, "not in the selected canonical slot"):
            self.capture(reorder)

    def test_mislabeled_historical_call(self):
        self.dest["balances"][0]["blockHash"] = self.dest["blocks"][0]["hash"]
        with self.assertRaisesRegex(Failure, "outside recorded branch"):
            self.capture(Replay(self.dest))

    def test_only_scoped_token_reads(self):
        token = self.deployment["route"]["mintToken"]
        query = dict(to=token, data=DECIMALS)
        slot = dict(blockHash=self.dest["anchor"]["hash"], requireCanonical=True)
        # No chain object is supplied. Each case must fail before touching IPC.
        reader = Reader(None, token)
        for method, args in [
            ("eth_sendTransaction", [{}]), ("eth_call", [query, "0x14"]),
            ("eth_call", [query, dict(slot, requireCanonical=False)]),
            ("eth_call", [dict(query, to="0x" + "00" * 20), slot]),
            ("eth_call", [dict(query, data="0x18160ddd"), slot]),
            ("eth_getBlockReceipts", ["latest"]), ("eth_getBlockByNumber", ["0x15", True]),
        ]:
            with self.subTest(method=method, args=args), self.assertRaises((Failure, ValueError)):
                reader.read(dict(jsonrpc="2.0", id=1, method=method, params=args))
        self.assertFalse(reader.calls)

    def test_no_inherited_provider(self):
        env = clean_env(Path("/tmp"))
        self.assertEqual(set(env), {"HOME", "PATH", "TMPDIR", "RAYON_NUM_THREADS", "TOKIO_WORKER_THREADS",
                                    "GIT_CONFIG_NOSYSTEM"})
        self.assertEqual(self.policy["chainId"], DESTINATION)

    def test_wrong_binary(self):
        with TemporaryDirectory() as tmp:
            parent = Path(tmp)
            (parent / "anvil").write_bytes(b"")
            with self.assertRaises(ValueError):
                command(parent, parent, clean_env(parent))


if __name__ == "__main__":
    unittest.main()
