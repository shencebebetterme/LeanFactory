from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import json
import shutil
import sqlite3
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from xml.etree import ElementTree

from factory.acceptance import registry
from factory.acceptance.protocol import encoded, sha
from factory.acceptance.trees import compare, read_document
from factory.projects import Failure


def credit(number):
    return dict(sourceDomain=3, nonce="0x" + sha(str(number).encode()), chainId=9,
                transactionHash="0x" + sha(str(number + 500).encode()), logIndex=2)


def snapshot(row):
    return dict(table="table", snapshot=1, querySHA256=sha(b"query"), rowsSHA256=sha(row.encode()))


def report(identifier, credits, rows=None):
    cases = []
    for kind, claims in (("credit", credits), ("iceberg", rows)):
        if claims:
            cases.append(dict(status="accepted", id=kind, direction=kind, identities=claims))
    return dict(status="accepted", planSHA256=sha(identifier.encode()), cases=cases)


class Registry(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)
        self.db = self.folder / "approved.sqlite"
        registry.initialize(self.db)

    def apply(self, action, name):
        return registry.record(self.db, action, self.folder / name)

    def test_idempotence(self):
        with self.assertRaises(FileExistsError):
            registry.initialize(self.db)
        a = report("one", [credit(1)])
        self.assertEqual(self.apply(a, "first")["exit"], 0)
        self.assertTrue(self.apply(a, "again")["alreadyRecorded"])
        self.assertEqual(self.apply(report("another", [credit(3)]), "next")["exit"], 0)
        self.assertTrue(self.apply(a, "third")["alreadyRecorded"])
        compare(self.folder / "first", self.folder / "third")
        with self.assertRaisesRegex(Failure, "different review"):
            self.apply(report("one", [credit(2)]), "fork")
        self.assertFalse((self.folder / "fork").exists())
        with registry.exclusive(self.db) as conn:
            self.assertEqual(conn.execute("select count(*) from reviews").fetchone(), (2,))

    def test_concurrent_and_atomic(self):
        def reserve(i):
            return self.apply(report(f"run-{i}", [credit(1), credit(i+2)]), str(i))

        with ThreadPoolExecutor(max_workers=2) as task:
            outcomes = list(task.map(reserve, (0, 1)))
        self.assertCountEqual([o["exit"] for o in outcomes], [0, 1])
        rejected = next(i for i, o in enumerate(outcomes) if o["exit"] == 1)
        result = read_document(self.folder / str(rejected) / "receipt.json")
        checks = result["overlap"]
        self.assertEqual([c["kind"] for c in checks[0]["conflicts"]], ["nonce", "transfer"])
        self.assertTrue(checks[0]["gate"]["leanchecker"])
        self.assertEqual(self.apply(report("retry", [credit(rejected+2)]), "retry")["exit"], 0)

    def test_snapshot_mutation_and_proof_failure(self):
        self.apply(report("alpha", [], [snapshot("x")]), "a")
        with patch.object(registry, "prove", side_effect=Failure("unexpected")):
            with self.assertRaisesRegex(Failure, "unexpected"):
                self.apply(report("beta", [credit(4)], [snapshot("x")]), "broken")
        self.assertFalse((self.folder / "broken").exists())
        self.assertEqual(self.apply(report("gamma", [credit(4)], [snapshot("x")]), "c")["exit"], 0)
        self.assertEqual(self.apply(report("delta", [], [snapshot("y")]), "d")["exit"], 1)
        with registry.exclusive(self.db) as conn:
            self.assertEqual(conn.execute("select count(*) from claims").fetchone(), (3,))

    def test_wrong_database(self):
        with registry.exclusive(self.db) as db:
            db.execute("create table foreign_object(value)")
        with self.assertRaisesRegex(Failure, "schema"):
            self.apply(report("alpha", [credit(1)]), "wrong")
        self.assertFalse((self.folder / "wrong").exists())

    def test_tip_pinning_and_wrong_database(self):
        other = self.folder / "other.sqlite"
        start = registry.initialize(other)
        a = report("a", [credit(1)])
        initial = registry.status(self.db)
        self.assertNotEqual(initial["headSHA256"], start["headSHA256"])
        wrong = self.folder / "wrong"
        with self.assertRaisesRegex(Failure, "unexpected registry head"):
            registry.record(other, a, wrong, initial["headSHA256"])
        self.assertFalse(wrong.exists())
        self.assertEqual(registry.status(other), start)
        result = registry.record(self.db, a, self.folder / "first", initial["headSHA256"])
        self.assertEqual(result["previousHeadSHA256"], initial["headSHA256"])
        self.assertEqual(result["headSHA256"], result["reviewHeadSHA256"])
        self.assertEqual(result["reviewSHA256"], sha(encoded(a)))
        receipt = read_document(self.folder / "first/receipt.json")
        self.assertEqual(result["receiptSHA256"], sha(encoded(receipt)))
        self.assertEqual(receipt["addedClaims"], 2)
        self.assertEqual(receipt["registryId"], initial["registryId"])
        with self.assertRaisesRegex(Failure, "unexpected registry head"):
            registry.status(self.db, initial["headSHA256"])
        with self.assertRaisesRegex(Failure, "unexpected registry head"):
            registry.record(self.db, a, self.folder / "stale", initial["headSHA256"])
        self.assertFalse((self.folder / "stale").exists())
        latest = registry.status(self.db, result["headSHA256"], a["planSHA256"])
        self.assertTrue(latest["recorded"])
        self.assertEqual((latest["reviews"], latest["claims"]), (1, 2))
        for key in ("planSHA256", "previousHeadSHA256", "reviewHeadSHA256", "receiptSHA256"):
            self.assertEqual(latest[key], result[key])
        self.assertFalse(registry.status(self.db, plan=sha(b"missing"))["recorded"])

    def test_detect_incomplete_restore(self):
        a = report("a", [credit(1)])
        b = report("b", [credit(1)])
        self.apply(a, "registered")
        # Removing child rows violates neither SQLite constraints nor the file format.
        with registry.exclusive(self.db) as db:
            db.execute("delete from claims")
        for call in (lambda: registry.status(self.db), lambda: self.apply(a, "retry"),
                     lambda: self.apply(b, "duplicate")):
            with self.assertRaisesRegex(Failure, "incomplete claim index"):
                call()
        self.assertFalse((self.folder / "retry").exists())
        self.assertFalse((self.folder / "duplicate").exists())

    def test_changed_history(self):
        self.apply(report("a", [credit(1)]), "registered")
        self.apply(report("b", [credit(2)]), "later")
        for i, (statement, reason) in enumerate([
            ("update claims set payload = x'6162' where sequence=1", "changed claim index"),
            ("delete from claims where sequence=1 and identity=(select min(identity) from claims where sequence=1)",
             "incomplete claim index"),
            ("update reviews set receipt=printf('%064d',0) where sequence=1", "broken history digest"),
            ("update reviews set previous=printf('%064d',0) where sequence=2", "broken registry sequence"),
            ("delete from claims where sequence=2; delete from reviews where sequence=2", "head does not match"),
            ("delete from claims where sequence=1; delete from reviews where sequence=1", "broken registry sequence"),
            ("delete from tip", "missing registry head"),
            ("pragma user_version=1", "v2 registry schema"),
        ]):
            with self.subTest(statement=statement):
                altered = self.folder / f"changed-{i}.sqlite"
                shutil.copyfile(self.db, altered)
                db = sqlite3.connect(altered)
                try:
                    db.executescript(statement)
                finally:
                    db.close()
                with self.assertRaisesRegex(Failure, reason):
                    registry.status(altered)

    def test_rollback_requires_external_head(self):
        first = self.apply(report("first", [credit(1)]), "receipt1")
        backup = self.folder / "before.sqlite"
        shutil.copyfile(self.db, backup)
        second = self.apply(report("second", [credit(2)]), "receipt2")
        self.assertEqual(registry.status(backup)["headSHA256"], first["headSHA256"])
        with self.assertRaisesRegex(Failure, "unexpected registry head"):
            registry.status(backup, second["headSHA256"])
        retry = self.apply(report("first", [credit(1)]), "retry")
        self.assertEqual(retry["headSHA256"], second["headSHA256"])
        self.assertEqual(retry["reviewHeadSHA256"], first["headSHA256"])
        compare(self.folder / "receipt1", self.folder / "retry")

    def test_distinct_prior_history_binds_receipt(self):
        # Fork two copies of the same empty registry to keep its identity constant.
        other = self.folder / "copy.sqlite"
        shutil.copyfile(self.db, other)
        self.apply(report("first", [credit(1)]), "first")
        registry.record(other, report("different", [credit(2)]), self.folder / "different")
        current = report("same", [credit(3)])
        a = self.apply(current, "new-1")
        b = registry.record(other, current, self.folder / "new-2")
        self.assertEqual(a["registryId"], b["registryId"])
        self.assertEqual(a["reviewSHA256"], b["reviewSHA256"])
        for key in ("previousHeadSHA256", "headSHA256", "receiptSHA256"):
            self.assertNotEqual(a[key], b[key])

    def test_publish_failure_and_recovery(self):
        a = report("publish", [credit(4)])
        with patch.object(Path, "rename", side_effect=OSError("out of space")):
            with self.assertRaisesRegex(registry.PublicationFailure, "already committed") as err:
                self.apply(a, "missing")
        self.assertFalse((self.folder / "missing/receipt.json").exists())
        plan = registry.status(self.db, plan=a["planSHA256"])
        self.assertTrue(plan["recorded"])
        self.assertEqual(plan["receiptSHA256"], err.exception.summary["receiptSHA256"])
        restored = registry.record(self.db, a, self.folder / "recovered", plan["headSHA256"])
        self.assertTrue(restored["alreadyRecorded"])
        self.assertEqual(restored["receiptSHA256"], plan["receiptSHA256"])
        self.assertEqual(registry.status(self.db)["claims"], 2)

    def test_precommit_failure_rolls_back(self):
        a = report("candidate", [credit(4)])
        before = registry.status(self.db)
        with patch.object(Path, "write_bytes", side_effect=OSError("staging failed")):
            with self.assertRaisesRegex(OSError, "staging failed"):
                self.apply(a, "unwritten")
        self.assertEqual(registry.status(self.db), before)
        with self.assertRaisesRegex(Failure, "SQLite"):
            registry.record(self.db, a, Path(str(self.db) + "-journal"))
        self.assertEqual(registry.status(self.db), before)
        self.assertFalse((self.folder / "unwritten").exists())

    def test_conflicting_facts_in_claimed_accepted_review(self):
        before = registry.status(self.db)
        for row in (report("one", [credit(1), credit(1)]),
                    report("two", [], [snapshot("first"), snapshot("second")])):
            with self.assertRaisesRegex(Failure, "conflicting identities"):
                self.apply(row, "invalid")
        self.assertEqual(before, registry.status(self.db))

    def test_compare_and_append(self):
        start = registry.status(self.db)["headSHA256"]

        def append(i):
            try:
                summary = registry.record(self.db, report(str(i), [credit(i)]), self.folder / str(i), start)
                return summary["exit"]
            except Failure as exc:
                self.assertIn("unexpected registry head", str(exc))
                return 2

        with ThreadPoolExecutor(max_workers=2) as jobs:
            self.assertCountEqual(list(jobs.map(append, [1, 2])), [0, 2])
        self.assertEqual(registry.status(self.db)["reviews"], 1)

    def test_second_chunk_reconciles_both_credit_keys(self):
        self.apply(report("a", [credit(1)]), "a")
        first = self.apply(report("b", [credit(2)]), "b")
        prior = registry.status(self.db)
        rows = [credit(i) for i in range(1000, 1256)]
        rows.append({**credit(1), "transactionHash": credit(2)["transactionHash"]})
        result = self.apply(report("c", rows), "c")
        self.assertEqual(result["exit"], 1)
        self.assertFalse(result["recorded"])
        self.assertEqual(first["headSHA256"], result["headSHA256"])
        self.assertEqual(registry.status(self.db), prior)
        receipt = read_document(self.folder / "c/receipt.json")
        self.assertEqual((receipt["checkedFacts"], receipt["addedClaims"]), (257, 0))
        check, = receipt["overlap"]
        self.assertEqual(len(check["groups"]["prior-credit"]), 2)
        self.assertEqual(check["groups"]["new-credit"][0]["index"], 256)
        self.assertEqual([c["kind"] for c in check["conflicts"]], ["nonce", "transfer"])
        self.assertTrue(check["gate"]["leanchecker"])
        xml = (self.folder / "c/junit.xml").read_bytes()
        self.assertEqual(receipt["junitSHA256"], sha(xml))
        self.assertEqual(ElementTree.fromstring(xml).get("failures"), "1")
        self.assertEqual(ElementTree.parse(self.folder / "a/junit.xml").getroot().get("failures"), "0")
        # A refused review has no effect on the fresh claims in earlier chunks.
        self.assertTrue(self.apply(report("d", rows[:1]), "d")["recorded"])

    def test_reusable_claim_is_only_indexed_once(self):
        one = self.apply(report("a", [], [snapshot("x"), snapshot("x")]), "a")
        self.assertEqual(read_document(self.folder / "a/receipt.json")["addedClaims"], 1)
        two = self.apply(report("b", [], [snapshot("x")]), "b")
        self.assertEqual(read_document(self.folder / "b/receipt.json")["addedClaims"], 0)
        self.assertNotEqual(one["headSHA256"], two["headSHA256"])
        current = registry.status(self.db)
        self.assertEqual((current["claims"], current["reviews"]), (1, 2))
        self.assertTrue(self.apply(report("b", [], [snapshot("x")]), "repeat")["alreadyRecorded"])
        compare(self.folder / "b", self.folder / "repeat")

    def test_status_cli(self):
        def run(*args):
            return subprocess.run([sys.executable, "-BS", "-m", "factory.acceptance.registry", *args],
                                  cwd=registry.HERE, capture_output=True, timeout=20)

        other = self.folder / "db with spaces.sqlite"
        proc = run("init", other)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        head = json.loads(proc.stdout)["headSHA256"]
        self.assertEqual(run("init", other).returncode, 2)
        proc = run("status", other, "--expect-head", head, "--plan", sha(b"missing"))
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertFalse(json.loads(proc.stdout)["recorded"])
        proc = run("status", other, "--expect-head", sha(b"stale"))
        self.assertEqual(proc.returncode, 2)
        self.assertIn("unexpected registry head", json.loads(proc.stderr)["error"])

    def test_cli_publish_failure(self):
        from io import BytesIO
        from types import SimpleNamespace
        inputs = self.folder / "inputs"
        inputs.mkdir()
        (inputs / "case").mkdir()
        plan = self.folder / "plan.json"
        plan.write_bytes(encoded(dict(schema=1, cases=[dict(id="case", direction="credit")])))
        verified = report("publish", [credit(1)])
        err = BytesIO()
        args = ["record", str(self.db), str(plan), "--review", str(self.folder / "review"),
                "--expect-head", registry.status(self.db)["headSHA256"], "--out", str(self.folder / "failure")]
        with patch.object(registry, "execute", return_value=verified), \
                patch.object(Path, "rename", side_effect=OSError("simulated publication failure")), \
                patch.object(sys, "stderr", SimpleNamespace(buffer=err)):
            self.assertEqual(registry.main(args), 2)
        response = json.loads(err.getvalue())
        self.assertEqual(response["status"], "publication-failed")
        self.assertEqual(response["exit"], 2)
        self.assertTrue(response["recorded"])
        self.assertFalse(response["alreadyRecorded"])
        self.assertIn("fresh --out", response["error"])
        self.assertEqual(registry.status(self.db, response["headSHA256"])["reviews"], 1)
