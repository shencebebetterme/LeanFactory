"""Exercise standalone replay against a local, dependency-free Lake package."""
from dataclasses import asdict
import hashlib
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from factory.anchors import Anchor
from factory.projects import Failure, TOOLCHAIN, command
from factory.standalone import MODULES, audit_one


ANCHOR = Anchor("claim", "sample", "accepted", "sound")
DEPENDENCY = dict(**asdict(ANCHOR), file="Rule.lean", line=1,
                  witnessType="sample = 7", resultType="sample + 1 = 8",
                  ruleType="∀ (n : Nat), n = 7 → n + 1 = 8")
SOURCE = b"""import Rule
def sample : Nat := 7
theorem accepted : sample = 7 := rfl
theorem claim : sample + 1 = 8 := sound sample accepted
"""


class Standalone(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        package = TemporaryDirectory()
        cls.addClassCleanup(package.cleanup)
        cls.folder = Path(package.name)
        (cls.folder / "lean-toolchain").write_text(TOOLCHAIN + "\n")
        (cls.folder / "lakefile.toml").write_text('name = "tiny"\n[[lean_lib]]\nname = "Rule"\n')
        (cls.folder / "Rule.lean").write_text(
            "theorem sound (n : Nat) (h : n = 7) : n + 1 = 8 := congrArg Nat.succ h\n"
            "axiom unproved : False\ntheorem inherited : False := unproved\n")
        command(cls.folder, "lake", "build", "Rule")

    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.work = Path(directory.name)
        for name in ("Peer.lean", "Peer.olean", "Inspect.lean"):
            (self.work / name).write_bytes(b"leave this file alone")
        self.before = self.contents()

    def contents(self):
        return {p.name: p.read_bytes() for p in self.work.iterdir()}

    def tearDown(self):
        self.assertEqual(self.contents(), self.before)

    def test_fresh_peer_and_refusal(self):
        raw = SOURCE.replace(b"\n", b"\r\n")
        peer = audit_one(self.folder, self.work, raw, "Peer", ANCHOR, DEPENDENCY)
        self.assertEqual(peer, dict(sha256=hashlib.sha256(raw).hexdigest(), theorems=2,
                                    leanchecker=True, dependencyChecked=True))
        raw = b"theorem rejected : Not (8 = 0) := Nat.succ_ne_zero 7\n"
        refused = audit_one(self.folder, self.work, raw, "Refused")
        self.assertEqual(refused, dict(sha256=hashlib.sha256(raw).hexdigest(), theorems=1,
                                       leanchecker=True, dependencyChecked=False))

    def test_fixed_module_names(self):
        self.assertEqual(MODULES, {"Peer", "Formatted", "Compact", "Reordered",
                                   "Refused", "Rejected", "Companion"})
        for name in ("", "peer", "Peer.lean", "Peer.Other", "../Peer", "/tmp/Peer",
                     "FactoryReplay", "Lean", "Peer\nimport Lean", Path("Peer")):
            with self.subTest(name=name), self.assertRaisesRegex(Failure, "unsupported standalone"):
                audit_one(self.folder, self.work, SOURCE, name)

    def test_no_sibling_import(self):
        sibling = self.work / "FactoryReplay.lean"
        sibling.write_bytes(SOURCE)
        command(self.folder, "lake", "env", "lean", f"--root={self.work}",
                "-o", str(sibling.with_suffix(".olean")), str(sibling))
        self.before = self.contents()
        raw = b"import FactoryReplay\ntheorem aliasClaim : sample + 1 = 8 := claim\n"
        with patch.dict(os.environ, LEAN_PATH=str(self.work)), self.assertRaisesRegex(Failure, "FactoryReplay"):
            audit_one(self.folder, self.work, raw, "Companion")

    def test_mandatory_link_and_types(self):
        for anchor, dependency in ((ANCHOR, None), (None, DEPENDENCY)):
            with self.assertRaisesRegex(Failure, "both anchor and dependency"):
                audit_one(self.folder, self.work, SOURCE, "Peer", anchor, dependency)
        for key in asdict(ANCHOR):
            with self.subTest(key=key), self.assertRaisesRegex(Failure, "names disagree"):
                audit_one(self.folder, self.work, SOURCE, "Peer", ANCHOR, dict(DEPENDENCY, **{key: "other"}))
        for key in ("witnessType", "resultType", "ruleType"):
            with self.subTest(key=key), self.assertRaisesRegex(Failure, "compiled statements disagree"):
                audit_one(self.folder, self.work, SOURCE, "Peer", ANCHOR, dict(DEPENDENCY, **{key: "True"}))
        with self.assertRaisesRegex(Failure, "different library module"):
            audit_one(self.folder, self.work, SOURCE, "Peer", ANCHOR, dict(DEPENDENCY, file="Other.lean"))
        # This compiles and has precisely the same three types.
        with self.assertRaisesRegex(Failure, "omits its witness"):
            audit_one(self.folder, self.work, SOURCE.replace(b"sound sample accepted", b"sound sample rfl"),
                      "Peer", ANCHOR, DEPENDENCY)

    def test_no_theorem_or_untrusted_axiom(self):
        for reason, raw in (
            ("no library theorems", b"def onlyData : Nat := 7\n"),
            ("axiom declaration", b"axiom localClaim : True\ntheorem ok : True := trivial\n"),
            ("unexpected axiom unproved", b"import Rule\ntheorem bad : False := inherited\n"),
        ):
            with self.subTest(reason=reason), self.assertRaisesRegex(Failure, reason):
                audit_one(self.folder, self.work, raw, "Rejected")
