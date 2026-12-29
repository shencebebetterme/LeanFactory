"""Guard the distinction between delivery and the value to be delivered."""
import json
import unittest

from factory.exchange import NAMES, perturb
from factory.projects import Failure, HERE, TOOLCHAIN, read_lock


class Exchanges(unittest.TestCase):
    def test_offsets_and_isolation(self):
        trace = {"ranks": [
            {"rank": 0, "events": [{}, {"input": [8, 9], "send": [1, 1]}]},
            {"rank": 1, "events": [{}, {"output": [9], "recv": [1, 0]}]},
        ]}
        for both in (True, False):
            result, delta = perturb(trace, consistent=both)
            self.assertEqual(delta, dict(sender=0, receiver=1, inputIndex=1, outputIndex=0,
                                         before=9, after=10))
            self.assertEqual(result["ranks"][0]["events"][1]["input"], [8, 10 if both else 9])
            self.assertEqual(result["ranks"][1]["events"][1]["output"], [10])
        self.assertEqual(trace["ranks"][1]["events"][1]["output"], [9])
        trace["ranks"][1]["events"][1]["output"] = [12]
        with self.assertRaisesRegex(Failure, "original wire"):
            perturb(trace, consistent=True)

    def test_checked_verdicts(self):
        report = json.loads((HERE / "evidence/exchange.json").read_bytes())
        self.assertEqual(report["toolchain"], TOOLCHAIN)
        self.assertEqual(report["revisions"], {p.name: p.revision for p in read_lock() if p.name in NAMES})
        self.assertGreater(report["audit"]["theorems"], 0)
        self.assertEqual(report["change"], dict(sender=1, receiver=0, inputIndex=0, outputIndex=3,
                                                before=-6, after=-5))
        cases = report["cases"]
        self.assertEqual(cases["observed"]["moe"]["combined"], [-16, 18, -11, -18])
        self.assertEqual({k: (v["collectives"]["valid"], v["moe"]["valid"]) for k, v in cases.items()},
                         dict(observed=(True, True), receiverOnly=(False, False), bothEnds=(True, False),
                              equalValues=(True, True), swappedIDs=(True, False)))
        self.assertEqual(report["audit"]["certificates"], 2 * len(cases))
        endpoints = [cases[k] for k in ("observed", "receiverOnly", "bothEnds")]
        self.assertEqual(len({row["modelSHA256"] for row in endpoints}), 1)
        self.assertEqual(len({row["transportSHA256"] for row in endpoints}), 3)
        a, b = cases["equalValues"], cases["swappedIDs"]
        self.assertEqual(a["transportSHA256"], b["transportSHA256"])
        self.assertEqual(a["proofSHA256"]["wire"], b["proofSHA256"]["wire"])
        self.assertNotEqual(a["modelSHA256"], b["modelSHA256"])
        self.assertNotEqual(a["proofSHA256"]["expert"], b["proofSHA256"]["expert"])
        self.assertEqual(a["moe"]["combined"], [-6, 8, 12, 10])
        self.assertEqual(b["moe"]["error"], "inverse")

    def test_remined_transaction(self):
        report = json.loads((HERE / "evidence/reorg.json").read_bytes())
        self.assertRegex(report["transaction"], r"^0x[a-f0-9]{64}$")
        self.assertEqual(report["observations"], [
            dict(walletConfirmed=True, canDeliver=True, blockNumber=block, canonicalLog=kept)
            for block, kept in [("0x3", False), ("0x4", True)]])
