"""Check that directory values are tied to pinned replays, including both derived windows."""
from copy import deepcopy
import unittest

from factory.joint_views import check_views
from factory.projects import HERE, Failure, read_json


class JointViews(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        def load(name):
            return read_json(HERE / f"evidence/{name}.json")

        cls.scan = load("scan")
        cls.branch = load("branch")
        cls.profiles = {r["label"]: r for r in load("profiles")["profiles"]}
        cls.live = {r["name"]: r["compared"] for r in load("recapture")["projects"]}

    def test_views(self):
        views = check_views(self.scan, self.branch, self.profiles, self.live)
        self.assertEqual(sum(c["parent"] != c["written"] for c in views["children"]), 4)
        self.assertEqual([r["name"] for r in views["runs"]],
                         ["reincluded", "repriced", "redirected", "stale", "short"])
        self.assertEqual(views["runs"][-1]["widths"], [1, 32, 32])
        self.assertEqual(views["runs"][-1]["logs"], views["runs"][0]["logs"])

    def test_swapped_or_mistyped_fields(self):
        for label, field, bad in [
            ("SameWallet", "exit", False), ("SameBefore", "exit", False),
            ("PriceAfter", "source", self.branch["inputs"]["SameAfter"]["source"]),
            ("WrongWallet", "proofSHA256", self.branch["inputs"]["PriceWallet"]["proofSHA256"]),
            ("WrongBefore", "dataBytes", [32, 32, 1]), ("Stale", "exit", True),
            ("Short", "inputSHA256", self.branch["inputs"]["SameAfter"]["inputSHA256"]),
            ("Short", "dataBytes", [True, 32, 32]), ("Short", "dataBytes", [32] * 3),
            ("Short", "observation", self.branch["inputs"]["Stale"]["observation"]),
        ]:
            data = deepcopy(self.branch)
            data["inputs"][label][field] = bad
            with self.subTest(label=label, field=field), self.assertRaises(Failure):
                check_views(self.scan, data, self.profiles, self.live)

    def test_swapped_scan_evidence(self):
        for field in ("source", "inputSHA256", "observation", "proofSHA256"):
            data = deepcopy(self.scan)
            data["inputs"]["ArrowGood"][field] = data["inputs"]["ArrowFault"][field]
            with self.subTest(field=field), self.assertRaises(Failure):
                check_views(data, self.branch, self.profiles, self.live)
