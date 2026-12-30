"""A successful build alone cannot establish which record a proof uses."""
from copy import deepcopy
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from factory.anchors import ANCHORS, Anchor
from factory.certificates import CASES, alternate, dependency_check
from factory.projects import HERE, Failure, command, read_json, read_lock
from factory.controls import CONTROLS, intervention_check
from factory.profiles import PROFILES
from factory.pair_cases import PAIRS
from factory.scorecard import additional, certificates, evaluate, evaluate_profiles, reports


class Scorecard(unittest.TestCase):
    def test_bindings(self):
        data = certificates()
        proofs, captures = reports()
        self.assertEqual(set(data), {p.name for p in read_lock()})
        self.assertEqual(set(data), set(CASES))
        self.assertEqual(len(data), 37)
        all_rows = list(proofs.values()) + list(additional(captures).values())
        bindings = [(r.get("name") or r["project"], i["path"]) for r in all_rows for i in r["inputs"]]
        self.assertEqual((len(all_rows), len(bindings), len(set(bindings))), (53 + len(PAIRS), 68 + len(PAIRS), 67 + len(PAIRS)))
        self.assertEqual(sum(len(p["inputs"]) for p in data.values()), 49)
        self.assertEqual(sum(c["theorems"] for c in data.values()), 319)
        self.assertEqual(sum(len(c["compared"]) for c in captures.values()), 111 + sum(len(p.files) for p in PAIRS.values()))
        self.assertEqual(sum(c["theorems"] for c in captures.values()), 423)
        self.assertEqual(sum(p["control"]["theorems"] for p in proofs.values()), 262)
        for name, card in data.items():
            self.assertEqual(card["commands"], CASES[name].commands())
            self.assertIn(card["record"], card["witnessType"])
            self.assertIn(card["record"], card["resultType"])
            self.assertIn(card["rule"], (HERE / "PROJECTS.md").read_text())
            for path, pair in zip(card["inputs"], proofs[name]["inputs"], strict=True):
                self.assertTrue(path["url"].endswith("/" + pair["path"]))

    def test_report_regressions(self):
        originals = [json.loads((HERE / "evidence" / name).read_text())
                     for name in ("certificates.json", "recapture.json")]
        for edit in [
            lambda c, l: c.pop(),
            lambda c, l: c[0].update(revision="0" * 40),
            lambda c, l: c[0].update(verified=False),
            lambda c, l: c[0]["control"].update(leanchecker=False),
            lambda c, l: c[0]["control"].update(target="different.input"),
            lambda c, l: c[0]["control"].update(resultRefuted=c[0]["dependency"]["witness"]),
            lambda c, l: c[0]["control"].update(sha256="a" * 64),
            lambda c, l: next(r for r in c if r["name"] == "lean-lora")["control"]["oneBit"].update(verify=False),
            lambda c, l: next(r for r in c if r["name"] == "lean-lora")["control"].pop("oneBit"),
            lambda c, l: next(r for r in l if r["name"] == "lean-lora")["peftGrid"].update(different=100),
            lambda c, l: next(r for r in l if r["name"] == "lean-lora").pop("peftGrid"),
            lambda c, l: c[0].update(commands="echo success"),
            lambda c, l: c[0].update(diagnostic=""),
            lambda c, l: c[0]["proof"].update(leanchecker=False),
            lambda c, l: c[0]["proof"].update(theorems=0),
            lambda c, l: c[0]["dependency"].update(rule="True.intro"),
            lambda c, l: c[0]["dependency"].update(ruleType="  "),
            lambda c, l: c[0]["dependency"].update(resultType="True"),
            lambda c, l: c[0]["inputs"][0].update(originalProofOnAlternate=0),
            lambda c, l: c[0]["inputs"][0].update(alternateProofSHA256=c[0]["proof"]["sha256"]),
            lambda c, l: c[0]["inputs"].clear(),
            lambda c, l: l[0].update(proofSHA256="a" * 64),
            lambda c, l: l[0]["compared"].clear(),
            lambda c, l: l[0]["compared"].pop("examples/subgroup.json"),
            lambda c, l: l[0]["compared"].update({"examples/gloo.json": "f" * 64}),
            lambda c, l: l[0]["dependency"].update(witness="rfl"),
        ]:
            certs, live = deepcopy(originals)
            edit(certs["projects"], live["projects"])
            with self.subTest(location=edit.__code__.co_firstlineno), self.assertRaises(Failure):
                evaluate(certs, live)

    def test_profiles(self):
        _, captures = reports()
        rows = additional(captures)
        self.assertEqual(list(rows), list(PROFILES))
        self.assertEqual(len(rows), 16 + len(PAIRS))
        self.assertEqual(sum(len(r["inputs"]) for r in rows.values()), 19 + len(PAIRS))
        self.assertEqual(sum(r["theorems"] for k, r in rows.items() if k not in PAIRS), 117)
        self.assertEqual(sum(r["control"]["theorems"] for k, r in rows.items() if k not in PAIRS), 193)
        self.assertEqual(len({(r["project"], i["path"]) for r in rows.values() for i in r["inputs"]}), 19 + len(PAIRS))
        self.assertEqual(sum(r["rejection"] is not None for r in rows.values()), 7)
        self.assertFalse(rows["viem-blocked"]["observation"]["valid"])
        self.assertEqual((rows["viem-blocked"]["issued"], rows["viem-blocked"]["verified"]), (1, 0))
        original = read_json(HERE / "evidence/profiles.json")
        for change in [
            lambda rs: rs["MiniFloat"]["rejection"].update(exit=True),
            lambda rs: rs["MiniGPU"]["rejection"].update(verified=0),
            lambda rs: rs["MiniCompiler"]["rejection"].update(wrongBadProof=1),
            lambda rs: rs["MiniCollectives"]["rejection"].update(wrongGoodProof=1),
            lambda rs: rs["MiniKVCache"]["rejection"].update(truncated=1),
            lambda rs: rs["MiniTensor"]["rejection"]["inputs"][0].update(originalProofOnAlternate=1),
            lambda rs: rs["MiniAttention"]["rejection"]["inputs"][0].update(sha256="0" * 64),
            lambda rs: rs["MiniGPU"]["inputs"].clear(),
            lambda rs: rs["MiniGPU"]["rejection"].update(source="irrelevant"),
            lambda rs: rs["MiniTensor"]["control"].update(resultRefuted="Observed.checked"),
            lambda rs: rs["row-words"]["control"].update(leanchecker=False),
            lambda rs: rs["wallet"]["inputs"][0].update(alternateProofOnOriginal=0),
            lambda rs: rs["qwen-wide"]["inputs"][0].update(alternateProofSHA256=rs["qwen-wide"]["proofSHA256"]),
            lambda rs: rs["viem-blocked"]["observation"].update(valid=True),
            lambda rs: rs["viem-blocked"].update(issued=0),
            lambda rs: rs["qwen"]["observation"].update(division64_differences=False),
            lambda rs: rs["qwen-wide"].update(inputs=rs["qwen"]["inputs"]),
            lambda rs: rs["queues"]["dependency"].update(rule="True.intro"),
            lambda rs: rs["encode"]["dependency"].update(ruleType=False),
            lambda rs: rs["produce"].update(commands="echo success"),
            lambda rs: rs["encode"].update(verified=False),
            lambda rs: rs["row-words"].update(leanchecker=False),
        ]:
            report = deepcopy(original)
            change({r["label"]: r for r in report["profiles"]})
            with self.subTest(location=change.__code__.co_firstlineno), self.assertRaises(Failure):
                evaluate_profiles(report, captures)

    def test_ambiguous_manifest(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "report.json"
            for data in ['{"proof":{"ok":false,"ok":true}}', '{"v":NaN}', '{"v":1e9999}']:
                path.write_text(data)
                with self.assertRaises(Failure):
                    read_json(path)

    def test_alternate_preserves_payload(self):
        payload = b"{}" + b" " * 6
        data = bytes(range(65))
        padded = alternate(Path("x.safetensors"), len(payload).to_bytes(8, "little") + payload + data)
        self.assertEqual(int.from_bytes(padded[:8], "little"), 16)
        self.assertEqual(json.loads(padded[8:24]), {})
        self.assertEqual(padded[24:], data)
        self.assertEqual(alternate(Path("x.txt"), data), data + b"\n")

    def test_compiled_anchors(self):
        with TemporaryDirectory() as tmp:
            d = Path(tmp)
            def lean(name, text):
                path = d / (name + ".lean")
                path.write_text(text)
                return command(HERE, "env", "LEAN_PATH=" + tmp, "lean", "--root=" + tmp,
                               "-o", str(path.with_suffix(".olean")), str(path))

            lean("Rule", "theorem sound (n : Nat) (h : Nat.succ n = 8) : 7 = n := (Nat.succ.inj h).symm\n")
            check = "import Lean\nimport FactoryReplay\n" + dependency_check(
                Anchor("claim", "sample", "accepted", "sound"))
            def probe(accepted=": Nat.succ sample = 8 := rfl", claim=": 7 = sample := sound sample accepted"):
                lean("FactoryReplay", "import Rule\ndef sample : Nat := 7\n"
                     "abbrev Alias (n : Nat) := 7 = n\n"
                     "def Mask (n : Nat) : Prop := 7 = n\n"
                     "def Hide (p : Prop) : Prop := p\n"
                     "def Fixed (_ : Nat) : Nat := 7\n"
                     "def ignoreFact (_ : Nat.succ sample = 8) : Nat.succ sample = 8 := rfl\n"
                     "theorem ignoreBoth (_ : 7 = sample) : 7 = sample := rfl\n"
                     "theorem forwardDrop (h : 7 = sample) : 7 = sample := ignoreBoth h\n"
                     "theorem keep (h : 7 = sample) : 7 = sample := h\n"
                     "theorem letDrop (h : 7 = sample) : 7 = sample := by have _unused := h; rfl\n"
                     "def skipProjection (h : Nat.succ sample = 8) : Nat.succ sample = 8 :=\n"
                     "  (And.intro (show Nat.succ sample = 8 from rfl) h).left\n"
                     "def HiddenFalse (n : Nat) : Prop := False ∧ n = n\n"
                     f"theorem accepted {accepted}\n"
                     f"theorem claim {claim}\n-- sound sample accepted\n")
                return lean("Audit", check)
            self.assertIn("LEANFACTORY_DEPENDENCY Rule", probe())
            with self.assertRaisesRegex(Failure, "omits its witness"):
                probe(claim=": 7 = sample := sound sample rfl")
            with self.assertRaisesRegex(Failure, "omits its rule"):
                probe(claim=": 7 = sample := (Nat.succ.inj accepted).symm")
            with self.assertRaisesRegex(Failure, "Claim claim omits its record"):
                probe(claim=": 7 = 7 := sound sample accepted")
            with self.assertRaisesRegex(Failure, "Witness accepted omits its record"):
                probe(accepted=": (8 : Nat) = 8 := rfl")
            with self.assertRaisesRegex(Failure, "undischarged parameters"):
                probe(accepted="(h : Nat.succ sample = 8) : Nat.succ sample = 8 := h",
                      claim=": 7 = sample := sound sample (accepted rfl)")
            with self.assertRaisesRegex(Failure, "assumes its conclusion"):
                probe(claim="(_h : 7 = sample) : 7 = sample := sound sample accepted")
            with self.assertRaisesRegex(Failure, "assumes its conclusion"):
                probe(claim="(_h : Alias sample) : 7 = sample := sound sample accepted")
            with self.assertRaisesRegex(Failure, "discards|omits its rule"):
                probe(claim=": 7 = sample := by\n  have _unused := sound sample accepted\n  exact (Nat.succ.inj accepted).symm")
            with self.assertRaisesRegex(Failure, "discards|omits its witness"):
                probe(claim=": 7 = sample := (fun _ : Nat.succ sample = 8 => sound sample rfl) accepted")
            with self.assertRaisesRegex(Failure, "assumes its conclusion"):
                probe(claim="(_h : True ∧ Alias sample) : 7 = sample := sound sample accepted")
            with self.assertRaisesRegex(Failure, "assumes its conclusion in reverse"):
                probe(claim="(_h : sample = 7) : 7 = sample := sound sample accepted")
            with self.assertRaisesRegex(Failure, "discards data|omits its record"):
                probe(claim=": 7 = (fun _ : Nat => 7) sample := sound sample accepted")

            # A defined proposition can hide an identity or an impossible antecedent.
            for name, claim, reason in [
                ("alias", "(_h : Mask sample) : 7 = sample := sound sample accepted", "assumes its conclusion"),
                ("permuted", "(_h : True ∧ Mask sample) : 7 = sample ∧ True := "
                 "⟨sound sample accepted, trivial⟩", "assumes its conclusion"),
                ("repack", "(_h : Mask sample) (_j : 8 = 8) : 8 = 8 ∧ 7 = sample := "
                 "⟨rfl, sound sample accepted⟩", "assumes its conclusion"),
                ("impossible", "(_h : HiddenFalse sample) : 7 = sample := sound sample accepted", "impossible premise"),
                ("opposites", "(_h : sample = 4) (_k : 4 ≠ sample) : 7 = sample := sound sample accepted",
                 "contradictory premises"),
                ("hidden witness", "(_h : Nat) : Nat.succ sample = 8 := "
                 "congrArg Nat.succ (sound sample accepted).symm", "assumes its conclusion"),
                ("projected", ": 7 = sample := (And.intro (show 7 = sample from rfl) "
                 "(sound sample accepted)).left", "discards|omits"),
            ]:
                with self.subTest(name=name), self.assertRaisesRegex(Failure, reason):
                    probe(claim=claim)

            # Neither a tautological conjunct nor an alias turns a supplied fact
            # into a new result. All these examples compile in the kernel.
            for claim in [
                "(_h : 7 = sample) : 7 = sample ∧ sample = sample := ⟨sound sample accepted, rfl⟩",
                "(_h : 7 = sample) : (Mask sample ↔ Mask sample) ∧ 7 = sample := ⟨Iff.rfl, sound sample accepted⟩",
                ": Nat.succ sample = 8 ∧ sample = sample := ⟨congrArg Nat.succ (sound sample accepted).symm, rfl⟩",
                ": sample = sample := (sound sample accepted).symm.trans (sound sample accepted)",
                "(_h : True → Mask sample) : 7 = sample := sound sample accepted",
                "(_h : (True ∧ sample = sample) → Mask sample) : 7 = sample := sound sample accepted",
                "(_h : " + "Hide (" * 7 + "Mask sample" + ")" * 7 + ") : 7 = sample := sound sample accepted",
            ]:
                with self.subTest(claim=claim), self.assertRaisesRegex(Failure, "assumes its conclusion"):
                    probe(claim=claim)
            with self.assertRaisesRegex(Failure, "alias limit"):
                probe(claim="(_h : " + "Hide (" * 33 + "Mask sample" + ")" * 33 +
                      ") : 7 = sample := sound sample accepted")
            self.assertIn("LEANFACTORY_DEPENDENCY Rule", probe(claim=": 7 = sample := keep (sound sample accepted)"))

            # A proof can mention both dependencies without applying the rule to that witness.
            for term in [
                ": 7 = sample ∧ Nat.succ sample = 8 := ⟨sound sample rfl, accepted⟩",
                ": 7 = sample := ignoreBoth (sound sample accepted)",
                ": 7 = sample := sound sample (ignoreFact accepted)",
                ": 7 = sample := forwardDrop (sound sample accepted)",
                ": 7 = sample := letDrop (sound sample accepted)",
                ": 7 = sample := sound sample (skipProjection accepted)",
                ": (accepted = accepted) → 7 = sample := fun _ => sound sample rfl",
            ]:
                with self.subTest(term=term), self.assertRaisesRegex(Failure, "does not connect"):
                    probe(claim=term)
            with self.assertRaisesRegex(Failure, "discards data"):
                probe(claim=": 7 = Fixed sample := sound sample accepted")
            self.assertIn("LEANFACTORY_DEPENDENCY Rule",
                          probe(claim=": 7 = sample ∧ Nat.succ sample = 8 := ⟨sound sample accepted, accepted⟩"))

            exists = ": ∃ k, Nat.succ sample = 8 ∧ k = sample := ⟨sample, rfl, rfl⟩"
            eliminate = ": 7 = sample := by\n  obtain ⟨_, hx⟩ := accepted\n  exact sound sample "
            self.assertIn("LEANFACTORY_DEPENDENCY Rule", probe(exists, eliminate + "hx.1"))
            for arg in ["rfl", "(ignoreFact hx.1)", "(skipProjection hx.1)"]:
                with self.subTest(arg=arg), self.assertRaisesRegex(Failure, "does not connect|omits"):
                    probe(exists, eliminate + arg)
            with self.assertRaisesRegex(Failure, "does not connect|omits"):
                probe(exists, ": 7 = sample ∧ 7 = sample := by\n  obtain ⟨_, hx⟩ := accepted\n"
                      "  exact ⟨sound sample rfl, forwardDrop (sound sample hx.1)⟩")

            # Closed proofs can instantiate misleading general library rules.
            for ty, body in [
                ("(h : Nat.succ n = 8) : Nat.succ n = 8 := h",
                 "congrArg Nat.pred (sound sample accepted)"),
                ("(h : Nat.succ n = 8) : Nat.succ n = 8 ∧ n = n := ⟨h, rfl⟩",
                 "congrArg Nat.pred (sound sample accepted).1"),
                (": Nat.succ n = 8 ↔ Nat.succ n = 8 := Iff.rfl",
                 "congrArg Nat.pred ((sound sample).mp accepted)"),
                ("(h : True ∧ Nat.succ n = 8) : 8 = Nat.succ n := h.2.symm",
                 "congrArg Nat.pred (sound sample ⟨trivial, accepted⟩).symm"),
            ]:
                lean("Rule", f"theorem sound (n : Nat) {ty}\n")
                with self.subTest(ty=ty), self.assertRaisesRegex(Failure, "Claim sound assumes its conclusion"):
                    probe(claim=": sample = 7 := " + body)
            lean("Rule", "theorem sound (n : Nat) (h : n = 7) : Nat.succ n = 8 := congrArg Nat.succ h\n")
            with self.assertRaisesRegex(Failure, "Claim claim assumes its conclusion"):
                probe(accepted=": sample = 7 := rfl",
                      claim=": sample = 7 := Nat.succ.inj (sound sample accepted)")

    def test_control_rejects_a_different_true_theorem(self):
        # All three controls are true, but only the first one negates the
        # original result under exactly the substitution that was tested.
        with TemporaryDirectory() as tmp:
            src = Path(tmp) / "Probe.lean"
            base = """import Lean
namespace Recorded
def c : Nat := 7
theorem replay : c = 7 := rfl
theorem valid : c + 1 = 8 := rfl
end Recorded
namespace FactoryControl
def changed : Nat := 8
theorem refuted : ¬ (changed = 7) := by decide +kernel
theorem resultFails : ¬ (PROPOSITION) := by decide +kernel
end FactoryControl
"""
            def run(proposition, audit):
                src.write_text(base.replace("PROPOSITION", proposition) + audit)
                return command(HERE, "lean", "--trust=0", "-DwarningAsError=true", str(src))
            check = intervention_check(CONTROLS["lean-ai-labs"], ANCHORS["lean-ai-labs"])
            self.assertIn("LEANFACTORY_REFUTATIONS 2", run("changed + 1 = 8", check))
            for wrong in ("changed = 7", "changed + 1 = 6"):
                run(wrong, "")
                with self.subTest(wrong=wrong), self.assertRaisesRegex(Failure, "does not negate"):
                    run(wrong, check)
