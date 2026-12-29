"""The extra PEFT audit must check the two replacements together."""
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from factory import peft
from factory.anchors import ANCHORS
from factory.controls import CONTROLS, intervention_check
from factory.projects import HERE, Failure, command


class PeftControlTests(unittest.TestCase):
    def test_one_bit_and_five_unmodified_files(self):
        files = peft.recorded_inputs(peft.FIXTURE.read_bytes())
        edited = files[peft.FILE]
        original, index = peft.toggle(edited, edited=True)
        self.assertEqual((index, original[index], edited[index]), (160, 0, 1))
        self.assertEqual(peft.toggle(original), (edited, index))
        files[peft.FILE] = original
        checks = {k: sha256(v).hexdigest() for k, v in files.items()}
        report = peft.describe(checks)
        self.assertEqual(report["byteOffset"], index)
        self.assertEqual(report["editedSHA256"], sha256(edited).hexdigest())
        for key in checks:
            with self.subTest(key=key), self.assertRaisesRegex(Failure, "six pinned"):
                peft.describe({**checks, key: "0" * 64})

    def test_grid_checks_observed_bytes_and_summary(self):
        report, rows = peft.reference()
        self.assertEqual((len(rows), report["grid"], report["different"]), (3500, 125, 56))
        self.assertEqual((report["beforeLE"], report["afterLE"]), ("000000c00000c0bf", "010000c00000c0bf"))
        live = dict(report, wordsLE=rows.hex())
        self.assertEqual(peft.compare_grid(json.dumps(live).encode()), report)
        for edit in (dict(editedSHA256="0"*64), dict(outputSHA256="0"*64), dict(different=100),
                     dict(wordsLE=rows[:-1].hex()), dict(basis=[0, 0, True]),
                     dict(beforeLE=report["afterLE"])):
            with self.subTest(key=next(iter(edit))), self.assertRaisesRegex(Failure, "CPU grid"):
                peft.compare_grid(json.dumps({**live, **edit}).encode())

    def test_rejects_layout_and_file_drift(self):
        source = peft.FIXTURE.read_bytes()
        raw = peft.recorded_inputs(source)[peft.FILE]
        for other in (raw[:-1], raw.replace(b"F32", b"F16"), raw, raw + b"x"):
            with self.assertRaises(Failure):
                peft.toggle(other)
        for other in (source[:50], source.replace(b"input.json", b"run.json"),
                      source.replace(b"19 bytes", b"18 bytes"),
                      source.replace(b"-- 7b", b"-- zz", 1)):
            self.assertNotEqual(other, source)
            with self.assertRaises(Failure):
                peft.recorded_inputs(other)

    def test_rejects_true_statements_about_the_wrong_model(self):
        # No child checkout required. Each substitution below still gives a
        # true Lean statement, but the model and the bytes no longer match.
        code = """import Lean
namespace Lora.Peft
def Recorded (n m : Nat) : Prop := n = m
def check (n m : Nat) : Bool := n == m && n == 7
def Spec (n m : Nat) : Prop := n = m ∧ n = 7
end Lora.Peft
open Lora.Peft
def record := 7
def captured := 7
theorem linked : check record captured = true := rfl
theorem capturedMerge : Spec record captured := ⟨rfl, rfl⟩
namespace FactoryControl
def changed := 8
def adjusted := 8
theorem refuted : ¬(check record changed = true) := by decide
theorem resultFails : ¬Spec record changed := fun h => by exact absurd h.1 (by decide)
theorem recordedAgain : Recorded adjusted changed := rfl
namespace OneBit
def record := 8
def captured := 8
end OneBit
theorem reissuedModel : OneBit.record = adjusted := rfl
theorem reissuedBytes : OneBit.captured = changed := rfl
theorem witnessReboundFails : ¬(check adjusted changed = true) := by decide
theorem resultReboundFails : ¬Spec adjusted changed := by unfold Spec; decide
end FactoryControl
"""
        checks = intervention_check(CONTROLS["lean-lora"], ANCHORS["lean-lora"])
        with TemporaryDirectory() as tmp:
            file = Path(tmp) / "Test.lean"

            def audit(src):
                file.write_text(src + checks)
                return command(HERE, "lean", "--trust=0", "-DwarningAsError=true", str(file))

            self.assertIn("LEANFACTORY_REFUTATIONS 2", audit(code))
            for before, after, message in [
                    ("OneBit.record = adjusted", "adjusted = adjusted", "does not link"),
                    ("OneBit.captured = changed", "changed = changed", "does not link"),
                    ("Recorded adjusted changed", "Recorded record captured", "PEFT observation"),
                    ("check adjusted changed", "check record changed", "does not negate the adjusted linked"),
                    ("Spec adjusted changed", "Spec record changed", "does not negate the adjusted capturedMerge")]:
                with self.subTest(before=before), self.assertRaisesRegex(Failure, message):
                    audit(code.replace(before, after))
