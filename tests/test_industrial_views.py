"""The offline catalog must not combine observations from different replays."""
from unittest import TestCase
from unittest.mock import patch

from factory.industrial_views import industrial_views, payments
from factory.joins import ARCHIVE, FORWARD
from factory.projects import Failure, HERE, read_json


class IndustrialViews(TestCase):
    def test_only_the_discriminating_observations_change(self):
        views = industrial_views()
        self.assertEqual([t["version"] for t in views["sync"]], [7, 7, 7, 7, 8])
        self.assertEqual([t["word"] for t in views["sync"][:-1]], [None] * 4)
        stale = views["sync"][-1]["word"]
        self.assertEqual((stale["expected"], stale["received"]), (15944, 16072))
        old, fixed, pushed = views["lake"]
        self.assertEqual(old, fixed)
        self.assertEqual(old["amounts"], pushed["amounts"])
        self.assertEqual(pushed["returned"], [2])
        a, b, c, d = views["payments"]
        self.assertEqual((a["order"], b["order"]), (c["order"], d["order"]))
        self.assertEqual((a["expected"], b["expected"]), (d["paidBy"], c["paidBy"]))
        self.assertTrue(all(p["amount"] == 1000000 for p in views["payments"]))

    def check_mismatch(self, file, edit, message):
        def read(path):
            value = read_json(path)
            if path == HERE / "evidence" / (file + ".json"):
                edit(value)
            return value

        with patch("factory.industrial_views.read_json", side_effect=read):
            with self.assertRaisesRegex(Failure, "inconsistent industrial view: " + message):
                industrial_views()

    def test_replay_links(self):
        def stale_input(data):
            profile = next(p for p in data["profiles"] if p["label"] == "iceberg")
            profile["inputs"][0]["sha256"] = profile["pair"]["inputs"][0]["sha256"]

        def swapped_proof(data):
            copies = data["forwarding"]["proofs"]
            copies["MerchantForward"] = copies["MerchantReassigned"]

        def changed_readback(data):
            data["weight-sync"]["inputs"].reverse()

        self.check_mismatch("profiles", stale_input, "examples/good.json")
        self.check_mismatch("credit", swapped_proof, "good certificate")
        self.check_mismatch("readback", changed_readback, "weight-sync")

    def test_totals_cannot_mask_a_different_source_location(self):
        def other_rank(data):
            data["weight-sync"]["facts"]["runs"][2]["differences"][0]["rank"] = 0

        def other_position(data):
            data["iceberg"]["facts"]["runs"][2]["page"][0][1] += 1

        self.check_mismatch("recompute", other_rank, "weight identity")
        self.check_mismatch("recompute", other_position, "Iceberg scan 3")

    def test_same_totals_different_token_or_payer(self):
        report = read_json(HERE / "evidence/credit.json")
        books = {f: read_json(FORWARD / "records" / f) for f in ARCHIVE}
        policy = books["bad.json"]["policy"]
        token = policy["token"]
        policy["token"] = "0x" + "11" * 20
        with self.assertRaisesRegex(Failure, "bad book"):
            payments(report, books)
        policy["token"] = token
        policy["orders"][0]["payer"] = policy["orders"][1]["payer"]
        with self.assertRaisesRegex(Failure, "bad attribution"):
            payments(report, books)
