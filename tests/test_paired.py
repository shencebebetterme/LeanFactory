"""Challenge comparison statements, not just proof bytes and counters."""
from copy import deepcopy
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from factory.anchors import link
from factory.certificates import sha
from factory.json_forms import FORMS, INVALID, encodings, malformed
from factory.pair_cases import PAIRS
from factory.paired import contrast_audit, contrast_source, expect_values
from factory.projects import HERE, Failure, command, equal_json, parse_json, read_json
from factory.scopes import PAIR_LIMITS
from factory.scorecard import additional, check_json_sources, evaluate_profiles, reports, validate_pair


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
            record = more[label]["pair"]["encodings"]
            self.assertEqual([r["exit"] for r in record["replays"]], [0, 2, 2, 2, 0, 2, 2, 2, 0])
            self.assertEqual(set(record["malformed"]), set(INVALID))
            self.assertEqual(set(spec.files) - live[spec.project]["compared"].keys(), set())
        self.assertEqual(len(origins), len(PAIRS))
        self.assertEqual(origins, set(live))

    def test_json_transformations(self):
        raw = b'{"n": 4, "items": [{"a":1,"b":false},2],"json":"{}"}'
        forms = encodings(raw)
        self.assertEqual(tuple(forms), FORMS)
        self.assertEqual(forms["Reordered"], b'{"json":"{}","items":[{"b":false,"a":1},2],"n":4}')
        for data in forms.values():
            self.assertTrue(equal_json(parse_json(data, "input"), parse_json(raw, "base")))
        bad = malformed(raw)
        self.assertEqual(set(bad), set(INVALID))
        self.assertEqual(len(set(bad.values())), len(INVALID))
        with self.assertRaisesRegex(Failure, "duplicate"):
            parse_json(bad["duplicate"], "duplicate")
        with self.assertRaisesRegex(Failure, "non-finite"):
            parse_json(bad["nan"], "nan")
        with self.assertRaises(UnicodeError):
            parse_json(bad["utf8"], "truncated bytes")
        with self.assertRaisesRegex(Failure, "multi-field"):
            encodings(b"[]")

    def test_recompute_encoding_digests_from_git_input(self):
        raw = b'{"a": 2, "b": 3, "nested": [{"x": 4, "y": 5}]}'
        forms = encodings(raw)
        rows = [{} for _ in range(9)]
        for key, i in zip(FORMS, (4, 8), strict=True):
            rows[i]["inputSHA256"] = sha(forms[key])
        bad = {k: {"sha256": sha(v)} for k, v in malformed(raw).items()}
        pair = {"encodings": {"replays": rows, "malformed": bad}}
        self.assertEqual(check_json_sources(pair, raw), forms)
        # A coherent grid for a different source must not authenticate this one.
        with self.assertRaisesRegex(Failure, "derived JSON Compact"):
            check_json_sources(pair, raw.replace(b"5", b"6"))
        rows[8]["inputSHA256"] = sha(forms["Compact"])
        with self.assertRaisesRegex(Failure, "derived JSON Reordered"):
            check_json_sources(pair, raw)
        rows[8]["inputSHA256"] = sha(forms["Reordered"])
        bad["duplicate"]["sha256"] = bad["missing"]["sha256"]
        with self.assertRaisesRegex(Failure, "invalid JSON duplicate"):
            check_json_sources(pair, raw)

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
            lambda r, p, l: p["contrast"].update(sha256="f" * 64),
            lambda r, p, l: l.update(contrastSHA256="e" * 64),
            lambda r, p, l: l["formats"]["Formatted"].update(inputSHA256="1" * 64),
            lambda r, p, l: l["formats"]["Compact"].update(proofSHA256="2" * 64),
            lambda r, p, l: l["formats"].pop("Reordered"),
            lambda r, p, l: p["contrast"].update(compactValue=1),
            lambda r, p, l: p["contrast"].update(reorderedValue=False),
            lambda r, p, l: p["encodings"]["replays"][1].update(exit=0),
            lambda r, p, l: p["encodings"]["replays"][4].update(exit=False),
            lambda r, p, l: p["encodings"]["replays"][8].update(proofSHA256=p["proofSHA256"]),
            lambda r, p, l: p["encodings"]["replays"][2].update(inputSHA256=p["fault"]["sha256"]),
            lambda r, p, l: p["encodings"]["replays"].pop(),
            lambda r, p, l: p["encodings"]["malformed"].pop("duplicate"),
            lambda r, p, l: p["encodings"]["malformed"]["utf8"].update(emitted=0),
            lambda r, p, l: p["encodings"]["malformed"]["nan"].update(verify=1),
            lambda r, p, l: p["encodings"]["malformed"]["empty"].update(sha256=r["inputs"][0]["sha256"]),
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
            variants = dict(Compact=good(0), Reordered=good(0))

            def make(peer, lf, bad):
                return contrast_source(spec, peer, lf, bad, variants)

            source = make(good(1), good(0), fault)
            audit = contrast_audit(spec).encode()

            def inspect(text):
                compile_module("FactoryContrast", text.encode())
                return compile_module("Verify", audit)

            self.assertIn("LEANFACTORY_REFUSAL 2", inspect(source))
            # A failed check need not falsify the result. At 2, < 2 fails but ≤ 2 holds.
            with self.assertRaises(Failure):
                inspect(make(good(1), good(0), fault.replace(b":= 3", b":= 2")))
            for old, new, why in [
                ("sample ≠ FactorySecond.sample", "(0 : Nat) ≠ 1", "wrong contrast"),
                ("sample = FactoryFormat.sample", "sample = sample", "wrong contrast"),
                ("sample = FactoryCompact.sample", "sample = FactoryFormat.sample", "wrong contrast"),
                ("sample = FactoryReordered.sample", "sample = FactoryCompact.sample", "wrong contrast"),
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
                inspect(make(good(0) + b"-- new sha\n", good(0), fault))
            with self.assertRaises(Failure):
                inspect(make(good(1), good(1), fault))
            with self.assertRaises(Failure):
                inspect(make(good(1), good(0), good(1)))
