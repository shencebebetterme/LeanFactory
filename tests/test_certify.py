"""Selective runs have the same acceptance criteria as the complete replay."""
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from factory.certify import Selection, same_record, select_profile
from factory.projects import HERE, Failure, read_json, read_lock


def cli(root, *args):
    return subprocess.run([sys.executable, str(HERE / "factory.py"), "--root", str(root), "certify", *args],
                          cwd=root, capture_output=True, text=True)


class Certify(unittest.TestCase):
    def test_selection(self):
        pins = read_lock()
        for profile in ("all", "primary"):
            self.assertEqual(select_profile(pins, profile), pins)
        labs = select_profile(pins, "MiniCollectives")
        self.assertEqual([p.name for p in labs], ["lean-ai-labs"])
        with self.assertRaisesRegex(Failure, "requires lean-wallet-calls"):
            select_profile(labs, "viem-blocked")

    def test_record_types_and_order(self):
        expected = dict(status=1, files=["a", "b"])
        same_record(dict(files=["a", "b"], status=1), expected, "ok")
        for observed in (dict(expected, status=True), dict(expected, files=["b", "a"]), dict(expected, more=None)):
            with self.assertRaisesRegex(Failure, "differs"):
                same_record(observed, expected, "mutation")

    def test_missing_checkout(self):
        with TemporaryDirectory() as tmp:
            report = Path(tmp) / "result.json"
            proc = cli(tmp, "--profile", "viem-blocked", "--report", str(report))
            self.assertEqual(proc.returncode, 1)
            result = read_json(report)
            self.assertEqual(result["projects"], [])
            self.assertEqual(list(result["errors"]), ["lean-wallet-calls"])
            self.assertIn("missing checkout", result["errors"]["lean-wallet-calls"])

    def test_output_paths(self):
        with TemporaryDirectory() as tmp:
            out = Path(tmp) / "new"
            target = Path(tmp) / "kept"
            target.write_text("original")
            for args in (["--report", str(target)], ["--artifacts", str(target)],
                         ["--report", str(out), "--artifacts", str(out)],
                         ["lean-reorg", "--profile", "MiniGPU", "--artifacts", str(out)]):
                with self.subTest(args=args):
                    self.assertNotEqual(cli(tmp, *args).returncode, 0)
                    self.assertEqual(target.read_text(), "original")
                    self.assertFalse(out.exists())

    @patch("factory.certify.check_revision")
    @patch("factory.certify.command")
    @patch("factory.certify.check_profile")
    def test_verified_refusal(self, fresh, build, revision):
        project, = select_profile(read_lock(), "viem-blocked")
        runner = Selection(Path("."), "viem-blocked", None)
        evidence = runner.extra["viem-blocked"]
        fresh.return_value = evidence
        result = runner.run(project)
        self.assertEqual(revision.call_count, 2)
        build.assert_called_once()
        self.assertEqual(result["revision"], project.revision)
        self.assertEqual(result["paths"], [
            dict(label="viem-blocked", issued=1, verified=0, proofSHA256=evidence["proofSHA256"],
                 controlSHA256=evidence["control"]["sha256"])])
        for key, value in (("issued", 0), ("verified", False), ("proofSHA256", "0" * 64)):
            fresh.return_value = dict(evidence, **{key: value})
            with self.assertRaisesRegex(Failure, "differs"):
                runner.run(project)

    @patch("factory.certify.check_revision")
    @patch("factory.certify.command")
    @patch("factory.certify.check_profile")
    def test_related_refusal_with_true_result(self, fresh, build, revision):
        project, = select_profile(read_lock(), "kv-decode")
        runner = Selection(Path("."), "kv-decode", None)
        fresh.return_value = runner.extra["kv-decode"]
        row, = runner.run(project)["paths"]
        group = fresh.return_value["pair"]["related"]
        self.assertEqual(row["relatedProofSHA256"], group["audit"]["sha256"])
        self.assertEqual(row["standaloneCount"], 10)
        self.assertEqual([x["resultHolds"] for x in row["related"]], [False, False, True, True, True])
        self.assertEqual([x["verified"] for x in row["related"]], [1, 1, 0, 1, 1])
        for output, item in zip(row["related"], group["items"], strict=True):
            self.assertEqual(output["inputSHA256"], item["sha256"])
            self.assertEqual(output["proofSHA256"], item["proofSHA256"])

    def test_selected_recapture(self):
        from factory import recapture
        rows = read_json(HERE / "evidence/recapture.json")["projects"]
        wanted = {"lean-ai-labs", "lean-dlpack"}
        selected = {row["name"]: row for row in rows if row["name"] in wanted}
        with TemporaryDirectory() as tmp, patch.dict("os.environ"), patch.object(recapture, "recapture") as gather:
            report = Path(tmp) / "checked.json"
            options = ["driver", "--out", str(report), "--check", "--root", tmp,
                       "--project", "lean-dlpack", "--project", "lean-ai-labs", "--project", "lean-dlpack"]
            gather.side_effect = lambda root, venvs, p: selected[p.name]
            with patch.object(sys, "argv", options):
                recapture.main()
            self.assertEqual(gather.call_count, 2)
            self.assertEqual(read_json(report)["projects"], list(selected.values()))
            report.unlink()
            gather.side_effect = lambda root, venvs, p: dict(selected[p.name], revision="wrong")
            with patch.object(sys, "argv", options), self.assertRaisesRegex(Failure, "differ"):
                recapture.main()
            self.assertFalse(report.exists())

    def test_recapture_scope_and_exit(self):
        with TemporaryDirectory() as tmp:
            report = Path(tmp) / "capture.json"
            cmd = [sys.executable, "-m", "factory.recapture", "--out", str(report),
                   "--root", tmp, "--project", "lean-ai-labs"]
            for args, status in [([], 1), (["--all"], 2), (["--project", "missing"], 2)]:
                proc = subprocess.run([*cmd, *args], cwd=HERE, capture_output=True, text=True)
                self.assertEqual(proc.returncode, status)
                self.assertNotIn("Traceback", proc.stderr)
                self.assertFalse(report.exists())
