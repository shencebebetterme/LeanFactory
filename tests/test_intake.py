"""Public input mode keeps replay outcomes distinct from tooling failures."""
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from factory import intake
from factory.projects import Failure


class Intake(unittest.TestCase):
    def test_cases(self):
        good = dict(accepted=True, verified=True, status="closed", pending=[])
        open_case = dict(accepted=False, verified=True, status="pending", pending=[11])
        bad = dict(accepted=False, verified=True, status="mismatch")
        self.assertEqual(intake.verdict("ai-metering", 0, good), "accepted")
        self.assertEqual(intake.verdict("ai-metering", 1, open_case), "pending")
        self.assertEqual(intake.verdict("ai-metering", 1, bad), "refuted")
        self.assertEqual(intake.verdict("kv-cache", 1, bad), "refuted")
        self.assertEqual(intake.verdict("paid-inference", 0, dict(good, pendingIds=[41])), "pending")
        self.assertEqual(intake.verdict("paid-inference", 0, dict(good, pendingIds=[])), "accepted")
        with self.assertRaises(Failure):
            intake.verdict("paid-inference", 0, good)
        for wrong in (False, 1, "1", [False], [-1], [["id"]]):
            with self.subTest(ids=wrong), self.assertRaises(Failure):
                intake.verdict("paid-inference", 0, dict(good, pendingIds=wrong))
            with self.assertRaises(Failure):
                intake.verdict("ai-metering", 1, dict(open_case, pending=wrong))
        for code, item in ((0, dict(good, pending=[11])), (0, bad), (0, open_case), (1, good), (False, good), (2, bad),
                           (1, dict(bad, verified=1)), (1, dict(bad, accepted=0)),
                           (1, dict(open_case, pending=[])), (1, dict(bad, status="unknown"))):
            with self.subTest(code=code, item=item), self.assertRaises(Failure):
                intake.verdict("ai-metering", code, item)
        for states, code in ((["accepted"], 0), (["accepted", "pending"], 3),
                             (["refuted", "pending"], 1), (["pending", "refuted"], 1)):
            self.assertEqual(intake.status([dict(outcome=s) for s in states]), code)
        for rows in ([], [dict(outcome="unknown")]):
            with self.assertRaises(Failure):
                intake.status(rows)

    def test_incomplete_input_is_never_a_refutation(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "trace"
            for raw in (b"{}", b"[]", b'{"x":1,"x":2}', b'{"x":NaN}', b"\xff", b"{"):
                path.write_bytes(raw)
                if raw == b"{}":
                    self.assertEqual(intake.read_trace(path), (b"{}", {}))
                    continue
                with self.assertRaises((Failure, ValueError)):
                    intake.read_trace(path)
            with patch.object(intake, "LIMIT", 1), self.assertRaisesRegex(Failure, "larger"):
                path.write_bytes(b"{}")
                intake.read_trace(path)
            with self.assertRaises(Failure):
                intake.read_trace(path.parent)

    def test_compare_rejects_extra_replaced_or_linked_sources(self):
        with TemporaryDirectory() as tmp:
            expected = Path(tmp) / "expected"
            supplied = Path(tmp) / "supplied"
            for root in (expected, supplied):
                (root / "R1").mkdir(parents=True)
                (root / "R1/Replay.lean").write_text("proof")
            intake.compare(expected, supplied)
            proof = supplied / "R1/Replay.lean"
            proof.write_text("other")
            with self.assertRaisesRegex(Failure, "different evidence"):
                intake.compare(expected, supplied)
            proof.unlink()
            proof.symlink_to(expected / "R1/Replay.lean")
            with self.assertRaisesRegex(Failure, "different evidence"):
                intake.compare(expected, supplied)
            proof.unlink()
            with self.assertRaisesRegex(Failure, "missing"):
                intake.compare(expected, supplied)
            proof.write_text("proof")
            (supplied / "extra").touch()
            with self.assertRaisesRegex(Failure, "extra"):
                intake.compare(expected, supplied)

    def test_invalid_batch_publishes_nothing(self):
        with TemporaryDirectory() as tmp, patch.object(intake, "run") as run, redirect_stderr(StringIO()):
            path = Path(tmp) / "report"
            run.side_effect = Failure("no certificate")
            self.assertEqual(intake.main(["iceberg", "one", "two", "--out", str(path)]), 2)
            self.assertEqual(list(Path(tmp).iterdir()), [])
            path.mkdir()
            with self.assertRaises(SystemExit) as cm:
                intake.main(["iceberg", "one", "--out", str(path)])
            self.assertEqual(cm.exception.code, 2)
            self.assertEqual(run.call_count, 1)

    def test_verification_rebuilds_in_fresh_directory(self):
        with TemporaryDirectory() as tmp, redirect_stderr(StringIO()), redirect_stdout(StringIO()):
            target = Path(tmp) / "directory"

            def issue(root, label, paths, dest):
                self.assertNotEqual(dest, target)
                self.assertEqual(list(dest.iterdir()), [])
                (dest / "R1").mkdir()
                (dest / "R1/Replay.lean").write_text("generated proof")
                result = dict(records=[dict(outcome="pending")])
                (dest / "report.json").write_bytes(intake.encode(result))
                return result

            with patch.object(intake, "run", side_effect=issue):
                argv = ["ai-metering", "one"]
                self.assertEqual(intake.main([*argv, "--out", str(target)]), 3)
                self.assertEqual(intake.main([*argv, "--verify", str(target)]), 3)
                (target / "report.json").write_text("{}")
                self.assertEqual(intake.main([*argv, "--verify", str(target)]), 2)
                (target / "report.json").write_bytes(intake.encode(dict(records=[dict(outcome="pending")])))
                (target / "R1/Replay.lean").write_text("untrusted proof")
                self.assertEqual(intake.main([*argv, "--verify", str(target)]), 2)
