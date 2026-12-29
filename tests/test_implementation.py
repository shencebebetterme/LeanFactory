"""Fast checks on the saved observations. Full kernel replay uses the six pinned projects."""
from copy import deepcopy
from fractions import Fraction
import json
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory
import unittest

from factory.implementation import TRAIN, WALLET, NAMES, mutations
from factory.observed import head, head_gradient, movements, nll, read
from factory.projects import HERE, Failure, read_lock
from factory.guide import select, INTEGRATIONS
from factory.recordings import display, recordings


class Implementation(unittest.TestCase):
    def test_reader(self):
        ui = recordings()
        self.assertEqual(len(ui["tokens"]), 7)
        self.assertEqual([w["accepted"] for w in ui["worlds"]], [True, False])
        self.assertEqual([w["received"] for w in ui["worlds"]], [1000, 999])
        self.assertAlmostEqual(ui["losses"]["expected"], 3.1209475994)
        self.assertAlmostEqual(ui["losses"]["other"], 3.9842643738)
        self.assertEqual([p.name for p in select(read_lock(), ["replay"])], list(NAMES))
        demos = read(HERE / "evidence/examples.json")["projects"]
        self.assertEqual({d["name"] for d in demos if "integration" in d}, set(INTEGRATIONS))

    def test_exact_coordinate(self):
        expected = head(TRAIN / "expected")
        other = head(TRAIN / "other")
        self.assertEqual(expected[0][2], Fraction(-17, 32))
        self.assertEqual(other[0][2], Fraction(19, 32))
        diff = [(i, j) for i in range(16) for j in range(4) if expected[i][j] != other[i][j]]
        self.assertEqual(len(diff), 14)
        self.assertEqual({j for _, j in diff}, {2})

    def test_masked_gradient_and_loss(self):
        hidden = [[1, 2, 0, 0], [1000, 0, 0, 0]]
        grad, loss = head_gradient([[0]*4]*2, hidden, [1, -100], 1)
        self.assertAlmostEqual(loss, 0.6931471805599453)
        self.assertEqual(grad, [[0.5, 1.0, 0, 0], [-0.5, -1.0, 0, 0]])
        self.assertEqual(nll([10000, 10000], 0), loss)
        with self.assertRaisesRegex(Failure, "denominator"):
            head_gradient([[0]*4]*2, hidden, [1, -100], 2)

    def test_report_damage(self):
        base = read(HERE / "evidence/implementation.json")
        for path, value in [
                (("sha256", "wallet/full.json"), "1" * 64),
                (("training", "sharedProbe", 0), "9"),
                (("training", "supervised", 3, "other"), 0.0),
                (("training", "cases", "expectedOnOther", "accepted"), True),
                (("wallet", "worlds", "short", "received"), 1000),
                (("wallet", "cases", "short", "accepted"), True)]:
            report = deepcopy(base)
            here = report
            for key in path[:-1]:
                here = here[key]
            here[path[-1]] = value
            with self.subTest(path=path), self.assertRaises(Failure):
                display(report)

    def test_transfer_data_and_balances(self):
        for name, field, change in [
                ("origin", "refund", lambda d: d["logs"][1].update(data="0x0")),
                ("origin", "removed", lambda d: d["logs"][0].update(removed=True)),
                ("origin", "supply", lambda d: d["after"].update(supply="101")),
                ("destination", "allowance", lambda d: d["short"]["after"].update(allowance="0")),
                ("destination", "block", lambda d: d["short"].update(block=d["full"]["block"]))]:
            with self.subTest(field=field), TemporaryDirectory() as tmp:
                copy = shutil.copytree(WALLET, Path(tmp) / "copy")
                path = copy / (name + ".json")
                data = read(path)
                change(data)
                path.write_text(json.dumps(data))
                with self.assertRaises(Failure):
                    movements(copy)

    def test_move_child_without_changing_receipt(self):
        original = read(WALLET / "full.json")
        variants = dict(mutations(original))
        self.assertEqual(set(variants), {"owner", "amount", "argument", "log"})
        misplaced = variants["owner"]
        self.assertEqual(misplaced["trace"], original["trace"])
        tx = misplaced["execution"]["transactions"][0]
        self.assertEqual(tx["receipt"], original["execution"]["transactions"][0]["receipt"])
        self.assertEqual([len(c["calls"]) for c in tx["frame"]["calls"]], [1, 0])
        self.assertEqual(original, read(WALLET / "full.json"))


if __name__ == "__main__":
    unittest.main()
