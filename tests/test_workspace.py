"""Exercise the runner against a fresh offline Git/Lake fixture."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from factory.tour import suite
from factory.projects import (Failure, HERE, Project, TOOLCHAIN, audit, checkout, command,
                              modules, read_lock)


class Workspace(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix="leanfactory-test-")
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.repo = self.root / "test-lean"
        self.repo.mkdir()
        self.git("init", "-q", "-b", "main")
        self.write("lean-toolchain", TOOLCHAIN + "\n")
        self.write(".gitignore", ".lake/\nlake-manifest.json\n")
        self.write("lakefile.toml", 'name = "test-lean"\ndefaultTargets = ["Tiny"]\n'
                   '[[lean_lib]]\nname = "Tiny"\n')
        self.write("Tiny.lean", "import Tiny.Inner\n")
        self.write("Tiny/Inner.lean", "private theorem useful : 4 + 4 = 8 := rfl\n")
        self.write("other/Tiny/Unrelated.lean", "theorem test : False := by sorry\n")
        self.pinned = self.commit()

    def git(self, *args):
        return command(self.repo, "git", *args).strip()

    def write(self, path, content):
        p = self.repo / path
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(content)

    def commit(self):
        self.git("add", "-A")
        self.git("-c", "user.name=Test", "-c", "user.email=test@example.invalid",
                 "-c", "commit.gpgsign=false", "commit", "-m", "fixture")
        return Project(self.repo.name, self.git("rev-parse", "HEAD"), "existing")

    def test_real_audit_and_incomplete_proof(self):
        self.assertEqual(modules(self.repo), ["Tiny", "Tiny.Inner"])
        first = audit(self.repo, self.pinned)
        self.assertEqual(first["modules"], 2)
        self.assertGreaterEqual(first["theorems"], 1)
        self.write("Tiny/Inner.lean", "private theorem incomplete : False := by sorry\n")
        with self.assertRaisesRegex(Failure, "unexpected axiom sorryAx"):
            audit(self.repo, self.commit())

    def test_untracked_by_import_tree_is_not_silently_omitted(self):
        self.write("Tiny/Absent.lean", "theorem missed : True := trivial\n")
        with self.assertRaisesRegex(Failure, "Absent"):
            audit(self.repo, self.commit())

    def test_multiple_lake_entrypoints_stay_under_the_audited_root(self):
        lake = (self.repo / "lakefile.toml").read_text()
        self.write("Tiny/Extra.lean", "theorem extra : True := trivial\n")
        self.git("add", "Tiny/Extra.lean")
        for option in ['roots = ["Tiny", "Tiny.Extra"]', 'globs = ["Tiny", "Tiny.Extra"]',
                       'globs = ["Tiny", "Tiny.+"]']:
            self.write("lakefile.toml", lake + option + "\n")
            self.assertEqual(modules(self.repo), ["Tiny", "Tiny.Extra", "Tiny.Inner"])
        for option in ['roots = ["Other"]', 'roots = ["Tiny", "Other.Side"]',
                       'globs = ["Tiny", "Tiny.Absent"]', 'globs = ["Tiny", "Tiny.*"]']:
            self.write("lakefile.toml", lake + option + "\n")
            with self.assertRaises(Failure):
                modules(self.repo)

    def test_unreferenced_axiom(self):
        self.write("Tiny/Inner.lean", "axiom bad : True\ntheorem good : True := trivial\n")
        with self.assertRaisesRegex(Failure, "axiom declaration"):
            audit(self.repo, self.commit())

    def test_suite_keeps_both_commands_and_stops_on_failure(self):
        for name in ("check", "check_optimizer"):
            self.write("scripts/" + name + ".sh", "#!/bin/sh\necho ok\n")
            (self.repo / "scripts" / (name + ".sh")).chmod(0o755)
        def pin():
            return Project("lean-resharding", self.commit().revision, "extended")
        expected = ["./scripts/check.sh", "./scripts/check_optimizer.sh"]
        record = self.root / "lean-resharding.log"
        self.assertTrue(suite(self.repo, pin(), self.root).startswith(" && ".join(expected)))
        self.assertEqual(record.read_text().splitlines(), ["$ " + expected[0], "ok", "$ " + expected[1], "ok"])
        record.unlink()
        self.write("scripts/check.sh", "#!/bin/sh\nexit 8\n")
        with self.assertRaisesRegex(Failure, "check.sh exited 8"):
            suite(self.repo, pin(), self.root)
        self.assertEqual(record.read_text().splitlines(), ["$ " + expected[0]])

    def test_never_overwrite_a_checkout(self):
        self.assertEqual(checkout(self.root, self.pinned), "present")
        self.write("Tiny/Inner.lean", "theorem changed : 1 = 1 := rfl\n")
        with self.assertRaisesRegex(Failure, "checkout has changes"):
            checkout(self.root, self.pinned)
        latest = self.commit()
        with self.assertRaisesRegex(Failure, "expected"):
            checkout(self.root, self.pinned)
        self.assertEqual(self.git("rev-parse", "HEAD"), latest.revision)
        result = audit(self.repo, self.pinned, working_tree=True)
        self.assertEqual(result["revision"], latest.revision)

    def test_bad_names_and_revisions(self):
        path = self.root / "fake.json"
        for name, revision in [("../escape", "f" * 40), ("ok", "main"), ("-option", "0"*40)]:
            path.write_text(json.dumps({"schema": 1, "toolchain": TOOLCHAIN, "projects": [
                {"name": name, "revision": revision, "group": "new"}]}))
            with self.assertRaises(Failure):
                read_lock(path)

    def test_checked_in_lock(self):
        rows = read_lock()
        self.assertTrue(rows)
        proc = subprocess.run([sys.executable, str(HERE/"factory.py"), "list"], text=True,
                              check=True, capture_output=True)
        self.assertEqual([s.split()[1] for s in proc.stdout.splitlines()], [p.name for p in rows])

    def test_report_tracks_failure(self):
        out = self.root / "failures.json"
        name = read_lock()[0].name
        proc = subprocess.run([sys.executable, str(HERE/"factory.py"), "--root", str(self.root),
                               "check", name, "--report", str(out)], text=True, capture_output=True)
        self.assertEqual(proc.returncode, 1)
        self.assertEqual(json.loads(out.read_text())["projects"], [])
        self.assertIn(name, json.loads(out.read_text())["errors"])


if __name__ == "__main__":
    unittest.main()
