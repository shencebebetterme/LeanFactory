from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from zipfile import ZipFile

from factory.acceptance.kit import ASSETS, EXAMPLES, clean, collect_sources, compress, git, index
from factory.acceptance.protocol import sha
from factory.acceptance.trees import compare
from factory.projects import Failure


class PortableKit(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.work = Path(tmp.name).resolve()
        self.src = self.work / "archive"
        self.src.mkdir()

    def test_layout_and_readback(self):
        (self.src / "empty").mkdir()
        (self.src / "logs").mkdir()
        (self.src / "logs/run").write_bytes(b"raw\0")
        target = self.work / "test.zip"
        checksum = compress(self.src, target)
        self.assertEqual(sha(target.read_bytes()), checksum)
        with ZipFile(target) as z:
            z.extractall(self.work)
        clone = self.work / "LeanFactory-acceptance"
        compare(self.src, clone)
        subprocess.run(["sha256sum", "--quiet", "-c", "SHA256SUMS"], cwd=clone, check=True)
        (clone / "empty").rmdir()
        with self.assertRaises(Failure):
            compare(self.src, clone)
        with self.assertRaises(Failure):
            compress(self.src, self.work / "another.zip")

    def test_no_links(self):
        (self.src / "alias").symlink_to(__file__)
        with self.assertRaises(Failure):
            compress(self.src, self.work / "test.zip")
        self.assertFalse((self.work / "test.zip").exists())

    def test_starter_and_negative_controls(self):
        summary = {"scenarios": {k: {"status": row[-1]} for k, row in EXAMPLES.items()}}
        text = index(summary, "0" * 40)
        self.assertNotIn("@@", text)
        for name in EXAMPLES:
            self.assertIn(f"examples/{name}/review/report.html", text)
        summary["scenarios"]["reject"]["status"] = "accepted"
        with self.assertRaises(Failure):
            index(summary, "0" * 40)

    def test_git_offline_restore_and_atomically_refuse_edits(self):
        repo = self.work / "original"
        repo.mkdir()
        git(repo, "init", "-q", "--initial-branch=source")
        (repo / "tracked").write_text("hello")
        git(repo, "add", "tracked")
        git(repo, "-c", "user.name=Exercise", "-c", "user.email=fixture@example.org",
            "-c", "commit.gpgsign=false", "commit", "-q", "-m", "fixture")
        git(repo, "checkout", "--detach")
        rev = clean(repo)
        chosen = {k: (repo, rev) for k in ("LeanFactory", "lean-a", "lean-b", "lean-c", "lean-d", "lean-e")}
        collect_sources(self.src, chosen)
        shutil.copyfile(ASSETS / "restore.sh", self.src / "restore.sh")
        compress(self.src, self.work / "example.zip")
        target = self.work / "restored checkouts"
        cmd = ["bash", "restore.sh", target]
        subprocess.run(cmd, cwd=self.src, capture_output=True, check=True)
        for key in chosen:
            self.assertEqual(clean(target / key), rev)
        self.assertNotEqual(subprocess.run(cmd, cwd=self.src, capture_output=True).returncode, 0)
        file = self.src / "bundles/lean-a.bundle"
        file.write_bytes(file.read_bytes() + b"X")
        bad = self.work / "refused"
        self.assertNotEqual(subprocess.run([*cmd[:-1], bad], cwd=self.src, capture_output=True).returncode, 0)
        self.assertFalse(bad.exists())
        (repo / "unrelated").write_text("private")
        with self.assertRaises(Failure):
            clean(repo)


if __name__ == "__main__":
    unittest.main()
