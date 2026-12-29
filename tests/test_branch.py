"""Cross-check Anvil wallet confirmations, independently read windows and a stale response."""
import json
import unittest

from factory.branch import FORKS, LABELS, RANGE, WALLET, assemble, derived, shortened, stale, window
from factory.certificates import sha
from factory.projects import Failure, HERE, TOOLCHAIN, read_json, read_lock


class Branch(unittest.TestCase):
    def test_provenance(self):
        record = read_json(HERE / "evidence/branch.json")
        self.assertEqual(record["toolchain"], TOOLCHAIN)
        self.assertEqual(record["proofSourceSHA256"], sha((HERE / "examples/Branch.lean").read_bytes()))
        pins = {p.name: p.revision for p in read_lock() if p.name in (WALLET.project, RANGE.project)}
        self.assertEqual(record["revisions"], pins)
        self.assertEqual(record["audit"]["modules"], 2)
        self.assertEqual(record["audit"]["certificates"], 11)
        self.assertGreater(record["audit"]["theorems"], 10)
        profiles = read_json(HERE / "evidence/profiles.json")["profiles"]
        first = next(row for row in profiles if row["label"] == "wallet-delivery")
        projects = read_json(HERE / "evidence/recapture.json")["projects"]
        fresh = next(row["compared"] for row in projects if row["name"] == WALLET.project)
        records = record["inputs"]
        self.assertEqual(set(records), set(LABELS))
        self.assertEqual({r["source"] for label, r in records.items() if label not in ("Short", "Stale")}, set(WALLET.files))
        for label, row in records.items():
            self.assertEqual(row["issuer"], WALLET.project if label.endswith("Wallet") else RANGE.project)
            self.assertEqual(row["exit"], 1 if label in ("WrongWallet", "Stale") else 0)
            if label not in ("Short", "Stale"):
                self.assertEqual(row["inputSHA256"], fresh[row["source"]])
        pair = first["pair"]
        for (tag, name), saved in zip(FORKS, (first, pair, pair["fault"]), strict=True):
            row = records[tag + "Wallet"]
            self.assertEqual(row["source"], f"examples/delivery/{name}.json")
            self.assertEqual(row["proofSHA256"], saved["proofSHA256"])
            self.assertEqual(row["observation"], saved["observation"])
            self.assertEqual(row["exit"], saved["verified"])
            for suffix, branch, head in (("Before", "removed", "oldHead"), ("After", "adopted", "newHead")):
                scan = records[tag + suffix]
                self.assertEqual(scan["source"], f"examples/windows/{name}-{branch}.json")
                self.assertEqual(scan["observation"], window(saved["observation"][head] - 2))
        self.assertEqual(records["Short"]["source"], "derived/short.json")
        self.assertEqual(records["Short"]["observation"], window(5))
        self.assertEqual(records["Short"]["dataBytes"], [1, 32, 32])
        self.assertNotIn(records["Short"]["inputSHA256"], fresh.values())
        self.assertEqual(records["Stale"]["source"], "derived/stale.json")
        self.assertEqual(records["Stale"]["observation"], window(5, cached=True))
        self.assertNotIn(records["Stale"]["inputSHA256"], fresh.values())
        self.assertEqual(records["WrongWallet"]["observation"]["expected"], {"item": "9", "units": "3"})
        self.assertEqual(records["WrongWallet"]["observation"]["actual"], {"item": "8", "units": "3"})

    def test_replace_only_observed(self):
        before = b'{"blocks":[1],"observed":[3,4]}'
        after = b'{"blocks":[2],"observed":[5,6],"chainId":55}'
        raw = stale(before, after)
        self.assertEqual(json.loads(raw), {"blocks": [2], "observed": [3, 4], "chainId": 55})
        self.assertEqual(raw, stale(before, raw))
        with self.assertRaisesRegex(Failure, "duplicate member"):
            stale(before, b'{"observed":[],"observed":[4]}')

    def test_strip_one_word_in_both_methods(self):
        word = "0x" + ("0" * 63) + "4"

        def fixture(size):
            log = {"data": size, "slot": 0}
            blocks = [{}, {"receipts": [{"logs": [log, {"data": word}]}]}]
            return {"blocks": blocks, "observed": [log, {"data": word}]}

        after = json.dumps(fixture(word)).encode()
        short = shortened(after)
        self.assertEqual(json.loads(short), fixture("0x04"))
        self.assertEqual(short, derived("Short", b"", after))
        with self.assertRaisesRegex(Failure, "32-byte"):
            shortened(short)
        with self.assertRaisesRegex(Failure, "matching receipt"):
            shortened(after.replace(b'"slot": 0', b'"slot": 1', 1))
        with self.assertRaisesRegex(Failure, "unknown derived case"):
            derived("Same", b"", after)

    def test_certificate_imports_and_identity(self):
        proofs = {label: (b"import Wallet.DeliveryProof\n" if label.endswith("Wallet") else
                          b"import Reorg.Receipts\n") for label in LABELS}
        self.assertEqual(assemble(proofs).count(b"namespace "), 11)
        with self.assertRaisesRegex(Failure, "extra branch proofs"):
            assemble(dict(proofs, extra=b""))
        with self.assertRaisesRegex(Failure, "unexpected imports"):
            assemble(dict(proofs, Stale=proofs["SameWallet"]))
        del proofs["PriceAfter"]
        with self.assertRaisesRegex(Failure, "incomplete"):
            assemble(proofs)
