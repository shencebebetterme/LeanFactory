import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from xml.etree import ElementTree

from factory.acceptance.plan import Bundle, Input, freeze_intent, parse, seal, snapshot
from factory.acceptance.protocol import encoded, sha
from factory.acceptance.runner import execute
from factory.acceptance.trees import compare, inventory, publication, read_document
from factory.projects import Failure


C = "3" * 64


def result(kind):
    return {"schema": 1, "status": "accepted", "direction": kind, "details": {}, "proofs": ["Test.lean"],
            "credits": [{"sourceDomain": 1, "chainId": 2, "nonce": "0x" + "1" * 64,
                         "transactionHash": "0x" + "2" * 64, "logIndex": 3}]}


class Workspace(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.root = Path(d.name)
        self.source = self.root / "inputs/item"
        self.source.mkdir(parents=True)
        (self.source / "x").write_bytes(b"hello")
        self.plan = self.root / "plan.json"
        self.spec = {"schema": 1, "cases": [{"id": "item", "direction": "credit"}]}
        self.plan.write_bytes(encoded(self.spec))
        self.bundle = parse(self.plan)

    def test_plan(self):
        locked = self.root / "locked.json"
        summary = seal(self.bundle, locked)
        self.assertEqual(summary["planSHA256"], sha(locked.read_bytes()))
        self.assertEqual(snapshot(parse(locked), None), snapshot(self.bundle, None))
        with self.assertRaises(FileExistsError):
            seal(self.bundle, locked)
        (self.source / "x").write_bytes(b"changed")
        with self.assertRaisesRegex(Failure, "sealed"):
            snapshot(parse(locked), None)
        (self.source.parent / "missing").mkdir()
        with self.assertRaisesRegex(Failure, "exactly"):
            snapshot(self.bundle, None)

    def test_bad_plans(self):
        for case in ({"id": "../x", "direction": "credit"}, {"id": "item", "direction": "test"},
                     {"id": "A", "direction": "credit", "args": []}):
            self.plan.write_bytes(encoded({**self.spec, "cases": [case]}))
            with self.assertRaises(Failure):
                parse(self.plan)
        for extra in (dict(id="ITEM", direction="credit"), dict(id="x", direction="credit", inputSHA256=C)):
            self.plan.write_bytes(encoded({**self.spec, "cases": self.spec["cases"] + [extra]}))
            with self.assertRaises(Failure):
                parse(self.plan)
        self.plan.write_text('{"schema": 1,"schema":1}')
        with self.assertRaisesRegex(Failure, "duplicate"):
            read_document(self.plan)

    def test_frozen_snapshot(self):
        dst = self.root / "copy"
        (self.source / "empty").mkdir()
        self.assertEqual(inventory(self.source, dst), inventory(dst))
        compare(self.source, dst)
        (dst / "empty").rmdir()
        with self.assertRaises(Failure):
            compare(self.source, dst)
        (dst / "empty").symlink_to(self.source / "empty")
        with self.assertRaises(Failure):
            compare(self.source, dst)
        with self.assertRaises(Failure):
            inventory(dst)
        (dst / "empty").unlink()
        os.mkfifo(dst / "fifo")
        with self.assertRaises(Failure):
            inventory(dst)
        with self.assertRaises(Failure):
            read_document(dst / "fifo")

    def test_intermediate_symlink(self):
        alias = self.root / "moved"
        alias.symlink_to(self.source.parent, target_is_directory=True)
        with self.assertRaises(OSError):
            inventory(alias / "item")
        with self.assertRaises(OSError):
            read_document(alias / "item/x")

    def test_snapshot_does_not_turn_a_hard_link_into_independent_evidence(self):
        worker = self.source / "worker"
        worker.mkdir()
        os.link(self.source / "x", worker / "x")
        (self.root / "copy").mkdir()
        for dst in (self.root / "copy", None):
            with self.assertRaisesRegex(Failure, "one file"):
                snapshot(self.bundle, dst)
        with self.assertRaisesRegex(Failure, "one file"):
            seal(self.bundle, self.root / "locked.json")

    def test_publication(self):
        dest = self.root / "out"
        with self.assertRaises(Failure):
            with publication(dest, None) as (_, stage):
                (stage / "example").write_bytes(b"x")
        self.assertFalse(dest.exists())
        with self.assertRaises(Failure):
            self.bundle.separate(self.source / "review")
        with self.assertRaises(Failure):
            self.bundle.separate(self.root)
        with self.assertRaises(Failure):
            execute(self.root, self.bundle, dest, None, 1, C)
        self.assertFalse(dest.exists())

    def test_runner(self):
        for role in ["bridge/deployment.json", "merchant/policy.json"]:
            path = self.source / role
            path.parent.mkdir()
            path.write_bytes(b"{}")
        tags = ["a", "b"]
        bundle = Bundle([Input(n, "credit", self.source) for n in tags])

        def fake(module, root, source_dir, dest):
            dest.mkdir()
            (dest / "Test.lean").write_text("test")
            doc = {**result("credit"), "summary": "</p><script>alert(1)</script>"}
            (dest / "result.json").write_bytes(encoded(doc))
            return 0

        target = self.root / "review"
        with patch("factory.acceptance.runner.prepare", return_value={}), \
                patch("factory.acceptance.runner.check_revision"), patch("factory.acceptance.runner.invoke", fake), \
                patch("factory.acceptance.runner.prove", return_value={}):
            first = execute(self.root, bundle, target, None, 3, None)
            self.assertEqual(first["intentSHA256"], sha((target / "intent.json").read_bytes()))
            self.assertEqual(first["status"], "refuted")
            self.assertEqual(len(first["conflicts"]), 2)
            self.assertNotIn("<script>", (target / "report.html").read_text())
            self.assertEqual(ElementTree.parse(target / "junit.xml").getroot().get("failures"), "1")
            self.assertEqual(first, execute(self.root, bundle, None, target, 1, first["planSHA256"]))
            (target / "cases/a/Test.lean").write_text("evil")
            with self.assertRaisesRegex(Failure, "different evidence"):
                execute(self.root, bundle, None, target, 1, None)

    def test_reject_relabelled_model_before_invoking_a_checker(self):
        bundle = Bundle([Input("model", "rollout", self.source)])
        order = self.source / "fleet.json"
        order.write_bytes(encoded({"model": "a"}))
        first = freeze_intent(bundle, self.root / "owner")
        (self.source / "audit.json").write_bytes(b"{}")
        self.assertEqual(first, freeze_intent(bundle, self.root / "late"))
        order.write_bytes(encoded({"model": "b"}))
        with self.assertRaisesRegex(Failure, "owner intent"):
            execute(self.root, bundle, self.root / "out", None, 1, None, first["intentSHA256"])
