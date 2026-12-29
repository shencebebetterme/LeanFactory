"""Each positive wallet witness and denied decision must use the same changed input."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from factory.controls import intervention_check
from factory.profile_controls import control
from factory.profiles import PROFILES
from factory.projects import HERE, Failure, command


class WalletControlTests(unittest.TestCase):
    def test_valid_alternatives_cannot_borrow_true_proofs(self):
        src = """import Lean
def sample := 0
theorem executed : sample ≠ 1 := by decide
theorem certified : sample = 0 := rfl

namespace FactoryControl
def changed := 1
def baseline := 1
def alternate := 2
def policyFlip := 3
theorem refuted : ¬(changed ≠ 1) := by decide
theorem resultFails : ¬(changed = 0) := by decide
theorem baselineRefuted : ¬(baseline ≠ 1) := by decide
theorem baselineFails : ¬(baseline = 0) := by decide
theorem alternateWitness : alternate ≠ 1 := by decide
theorem alternateFails : ¬(alternate = 0) := by decide
theorem flipExecuted : policyFlip ≠ 1 := by decide
theorem flipFails : ¬(policyFlip = 0) := by decide
end FactoryControl
"""
        label = "viem-blocked"
        checks = intervention_check(control(label)[0], PROFILES[label].anchor)
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "Intervention.lean"

            def run(code):
                path.write_text(code + checks)
                return command(HERE, "lean", "--trust=0", "-DwarningAsError=true", str(path))

            self.assertIn("LEANFACTORY_REFUTATIONS 2", run(src))
            for before, after in [
                    ("¬(baseline ≠ 1)", "alternate ≠ 1"),
                    ("¬(baseline = 0)", "¬(changed = 0)"),
                    ("alternate ≠ 1", "policyFlip ≠ 1"),
                    ("¬(alternate = 0)", "¬(policyFlip = 0)"),
                    ("policyFlip ≠ 1", "sample ≠ 1"),
                    ("¬(policyFlip = 0)", "¬(alternate = 0)")]:
                self.assertEqual(src.count(before), 1)
                with self.subTest(before=before), self.assertRaisesRegex(Failure, "wrong polarity or wallet input"):
                    run(src.replace(before, after))
