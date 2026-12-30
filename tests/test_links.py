"""Examples of broken links that should stop a directory release."""
from pathlib import Path
import tempfile
import unittest

from factory.projects import HERE, Failure, Project, command
from factory.validate_tree import local_link, manual_workflows, pinned_link


class ReadingLinks(unittest.TestCase):
    def test_local_links(self):
        source = HERE / "examples" / "training.md"
        local_link(source, "../PROJECTS.md#lean-resharding")
        local_link(source, "TrainingCase.lean")
        local_link(source, "../README.md#training--teaching")
        local_link(source, "../README.zh-CN.md#钱包与-web3")
        with self.assertRaises(Failure):
            local_link(source, "../README.md#training-&-teaching")
        for href in ("../PROJECTS.md#lean-missing", "../../lean-resharding/README.md",
                     "absent.lean", "file:///tmp"):
            with self.subTest(href=href), self.assertRaises(Failure):
                local_link(source, href)

    def test_pinned_files_and_folders(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            folder = root / "lean-example"
            (folder / "Example").mkdir(parents=True)
            command(folder, "git", "init", "-q")
            (folder / "Example/Test.lean").write_text("theorem one : True := trivial\n")
            command(folder, "git", "add", "Example/Test.lean")
            command(folder, "git", "-c", "user.name=Local", "-c", "user.email=local@example.org",
                    "-c", "commit.gpgsign=false", "commit", "-qm", "fixture")
            p = Project(folder.name, command(folder, "git", "rev-parse", "HEAD").strip(), "existing")
            pins = {p.name: p}
            blob = f"{p.url}/blob/{p.revision}/Example/Test.lean"
            tree = f"{p.url}/tree/{p.revision}/Example"
            pinned_link(root, pins, blob + "#L1")
            pinned_link(root, pins, tree)
            for link in (tree.replace("/tree/", "/blob/"), blob.replace(p.revision, "main"),
                         blob.replace(p.name, "lean-unknown"), blob + "#L2", blob + "#L0",
                         tree + "#L1", blob + ".missing"):
                with self.subTest(link=link), self.assertRaises(Failure):
                    pinned_link(root, pins, link)

    def test_reject_automatic_workflows(self):
        try:
            import yaml
        except ImportError:
            self.skipTest("optional workflow lint requires PyYAML")
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / ".github/workflows/check.yml"
            path.parent.mkdir(parents=True)
            for event in ("[push, workflow_dispatch]", "pull_request",
                          "\n  workflow_dispatch:\n  schedule:", "\n  push:"):
                path.write_text(f"name: check\non: {event}\njobs: {{}}\n")
                with self.subTest(event=event), self.assertRaisesRegex(Failure, "manual only"):
                    manual_workflows([Path(tmp)], yaml)
