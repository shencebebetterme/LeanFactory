"""Check the public wallet fixture independently of the Lean implementation."""
import json
import unittest

from factory.projects import HERE
from factory.settlement import batch, observations, variants


class Settlement(unittest.TestCase):
    def setUp(self):
        self.trace = json.loads((HERE / "examples/delivery-wallet.json").read_text())

    def test_call_and_payee(self):
        tx = batch(self.trace)
        self.assertEqual(int(tx["chainId"], 16), 10)
        self.assertEqual(tx["from"], "0x" + "dd" * 20)
        call = tx["calls"][1]
        self.assertEqual(call["to"], "0x" + "33" * 20)
        self.assertEqual(int(call["value"], 16), 0)
        data = bytes.fromhex(call["data"][2:])
        self.assertEqual(data[:4].hex(), "71c793ec")
        self.assertEqual(len(data), 132)
        words = [int.from_bytes(data[i:i + 32], "big") for i in range(4, 132, 32)]
        self.assertEqual(words, [42, int("bb" * 20, 16), 1000, int("cc" * 20, 16)])
        self.assertNotEqual(words[-1], int(tx["from"], 16))

    def test_call_uniqueness_and_receipt(self):
        rows = observations()
        self.assertEqual(len(rows), 17)
        self.assertEqual(sum(r["match"] is not None for r in rows.values()), 4)
        journal = self.trace["evidence"]["journal"]
        self.assertEqual([j["callIndices"] for j in journal], [[0, 1], [2]])
        for name, position, index in (("delivery", 0, 1), ("different-receipt", 1, 2)):
            self.assertEqual(rows[name]["match"],
                             {"call": index, "hash": journal[position]["receipt"]["transactionHash"]})
        for name in ("same-receipt-twice", "different-receipts-twice", "sender", "chain", "target"):
            self.assertTrue(rows[name]["confirmed"] and rows[name]["accepted"])
            self.assertIsNone(rows[name]["match"])
        for name in ("wrong-recipient", "pending"):
            self.assertEqual(rows[name]["candidates"], [1])
            self.assertIsNone(rows[name]["match"])

    def test_every_calldata_byte_changes_once(self):
        def payload(t):
            return bytes.fromhex(batch(t)["calls"][1]["data"][2:])

        base = payload(self.trace)
        changed = []
        for key, trace, _, confirmed, accepted, hits, index in variants(self.trace):
            if not key.startswith("byte-"):
                continue
            self.assertTrue(confirmed and accepted)
            self.assertEqual((hits, index), ([], None))
            diff = [j for j, (x, y) in enumerate(zip(base, payload(trace), strict=True)) if x != y]
            self.assertEqual(len(diff), 1)
            changed.extend(diff)
            if key == "byte-35":
                self.assertEqual(int.from_bytes(payload(trace)[4:36], "big"), 43)
        self.assertEqual(changed, list(range(132)))
