"""Challenge comparison statements, not just proof bytes and counters."""
from copy import deepcopy
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from factory.anchors import link
from factory.pair_cases import PAIRS
from factory.paired import contrast_audit, contrast_source, expect_values
from factory.projects import HERE, Failure, command, read_json
from factory.scopes import PAIR_LIMITS
from factory.scorecard import additional, evaluate_profiles, reports, validate_pair


class Paired(unittest.TestCase):
    def test_registries(self):
        _, live = reports()
        more = additional(live)
        self.assertTrue(PAIRS)
        self.assertEqual(set(PAIR_LIMITS), set(PAIRS))
        for language in ("en", "zh"):
            limits = {getattr(item, language) for item in PAIR_LIMITS.values()}
            self.assertEqual(len(limits), len(PAIRS))
            self.assertTrue(all(len(s) > 24 for s in limits))
        origins = set()
        for label, spec in PAIRS.items():
            self.assertTrue(spec.refusal)
            self.assertTrue(spec.failure)
            self.assertTrue(spec.capture)
            self.assertEqual(len(set(spec.files)), len(spec.files))
            origins.add(spec.project)
            for key in ("first", "second", "bad"):
                self.assertTrue(getattr(spec, key).endswith(".json"))
            self.assertTrue(more[label]["pair"]["contrast"]["rejection"])
            self.assertTrue(more[label]["pair"]["contrast"]["resultRefuted"])
            self.assertEqual(more[label]["pair"]["fault"]["exit"], 1)
            self.assertEqual(set(spec.files) - live[spec.project]["compared"].keys(), set())
        self.assertEqual(len(origins), len(PAIRS))
        self.assertEqual(origins, set(live))

    def test_exact_fields(self):
        for x, y in [([True], [1]), ({"a": False}, {"a": 0}), (None, False),
                     ([1, 2], [2, 1]), ([1], [1.0])]:
            with self.assertRaises(Failure):
                expect_values({"items": x}, {"items": y})
        with self.assertRaises(Failure):
            expect_values({}, {"a": None})

    def test_detachments(self):
        _, live = reports()
        additional(live)
        original = read_json(HERE / "evidence/profiles.json")
        label = "groups"
        name = PAIRS[label].project
        primary = next(r for r in original["profiles"] if r["label"] == label)
        validate_pair(label, primary, live[name])
        for edit in [
            lambda r, p, l: p.update(originalOnPeer=0),
            lambda r, p, l: p["replays"].pop(),
            lambda r, p, l: p["replays"][0].update(exit=False),
            lambda r, p, l: p["replays"][1].update(exit=0),
            lambda r, p, l: p["replays"][2].update(inputSHA256=p["fault"]["sha256"]),
            lambda r, p, l: p["replays"][3].update(proofSHA256=p["proofSHA256"]),
            lambda r, p, l: p["replays"][8].update(exit=0),
            lambda r, p, l: p.update(peerOnOriginal=False),
            lambda r, p, l: p.update(proofSHA256=r["proofSHA256"]),
            lambda r, p, l: p["inputs"][0].update(path=r["inputs"][0]["path"]),
            lambda r, p, l: p["inputs"][0].update(alternateProofSHA256=r["proofSHA256"]),
            lambda r, p, l: p["fault"].update(wrongOnGood=1),
            lambda r, p, l: p["fault"].update(proofSHA256=p["proofSHA256"]),
            lambda r, p, l: p["fault"].update(goodOnFault=0),
            lambda r, p, l: p["fault"].update(verified=True),
            lambda r, p, l: p["fault"].update(commands="echo 1"),
            lambda r, p, l: p["fault"]["observation"].update(lost=[]),
            lambda r, p, l: p["fault"]["observation"].update(lostLocal=[[True, 1]]),
            lambda r, p, l: p["contrast"].update(rejection=False),
            lambda r, p, l: p["contrast"].update(resultRefuted=False),
            lambda r, p, l: p["contrast"].update(resultRefuted=1),
            lambda r, p, l: p["contrast"].update(distinct=1),
            lambda r, p, l: p["contrast"].update(sameValue=False),
            lambda r, p, l: p["contrast"].update(leanchecker=False),
            lambda r, p, l: p["contrast"].update(sha256=p["proofSHA256"]),
            lambda r, p, l: p["dependency"].update(resultType="True"),
            lambda r, p, l: l.update(first=p["proofSHA256"]),
            lambda r, p, l: l["fault"].update(exit=True),
            lambda r, p, l: l["fault"].update(sha256=p["inputs"][0]["sha256"]),
            lambda r, p, l: r.pop("pair"),
        ]:
            doc, capture = deepcopy(original), deepcopy(live)
            row = next(r for r in doc["profiles"] if r["label"] == label)
            edit(row, row["pair"], capture[name]["pairs"][label])
            with self.subTest(line=edit.__code__.co_firstlineno), self.assertRaises(Failure):
                evaluate_profiles(doc, capture)

    def test_exact_compiled_comparisons(self):
        spec = replace(PAIRS["groups"], anchor=link("", "claim", "sample", "checked", "rule"),
                       distinct="decide +kernel", deny="decide +kernel")

        def good(n):
            return (f"import Rule\ndef sample : Nat := {n}\n"
                    "theorem checked : sample < 2 := by decide\n"
                    "theorem funProof (_ : Nat) (_ : sample ≤ 2) : sample ≤ 2 := by decide\n"
                    "theorem claim : sample ≤ 2 := rule sample checked\n").encode()

        with TemporaryDirectory() as tmp:
            def compile_module(name, source):
                file = Path(tmp) / (name + ".lean")
                file.write_bytes(source)
                return command(HERE, "env", "LEAN_PATH=" + tmp, "lean", "--trust=0", "--root=" + tmp,
                               "-o", str(file.with_suffix(".olean")), str(file))

            compile_module("Rule", b"theorem rule (n : Nat) (h : n < 2) : n \xe2\x89\xa4 2 := Nat.le_of_lt h\n")
            compile_module("FactoryReplay", good(0))
            fault = b"import Rule\ndef sample : Nat := 3\n"
            source = contrast_source(spec, good(1), good(0), fault)
            audit = contrast_audit(spec).encode()

            def inspect(text):
                compile_module("FactoryContrast", text.encode())
                return compile_module("Verify", audit)

            self.assertIn("LEANFACTORY_REFUSAL 2", inspect(source))
            # A failed check need not falsify the result. At 2, < 2 fails but ≤ 2 holds.
            with self.assertRaises(Failure):
                inspect(contrast_source(spec, good(1), good(0), fault.replace(b":= 3", b":= 2")))
            for old, new, why in [
                ("sample ≠ FactorySecond.sample", "(0 : Nat) ≠ 1", "wrong contrast"),
                ("sample = FactoryFormat.sample", "sample = sample", "wrong contrast"),
                ("¬recordedAcceptance", "¬(FactoryFault.sample < 1)", "different predicate"),
                ("¬recordedResult", "¬recordedAcceptance", "different predicate"),
                ("¬recordedResult", "¬(FactoryFault.sample ≤ 1)", "different predicate"),
                ("rule sample checked", "rule sample (by decide)", "discarded"),
                ("rule sample checked", "funProof sample (rule sample checked)", "does not connect"),
                ("rule sample checked", "(And.intro (show sample ≤ 2 from by decide) "
                 "(rule sample checked)).left", "discarded"),
            ]:
                with self.subTest(change=new), self.assertRaisesRegex(Failure, why):
                    inspect(source.replace(old, new))
            # Byte-different sources could still be the same typed value.
            with self.assertRaises(Failure):
                inspect(contrast_source(spec, good(0) + b"-- new sha\n", good(0), fault))
            with self.assertRaises(Failure):
                inspect(contrast_source(spec, good(1), good(1), fault))
            with self.assertRaises(Failure):
                inspect(contrast_source(spec, good(1), good(0), good(1)))
