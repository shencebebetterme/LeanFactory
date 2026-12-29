"""A successful build alone cannot establish which record a proof uses."""
from copy import deepcopy
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from factory.anchors import Anchor
from factory.certificates import CASES, alternate, dependency_check
from factory.projects import HERE, Failure, command, read_json, read_lock
from factory.scorecard import certificates, evaluate, reports


class Scorecard(unittest.TestCase):
    def test_bindings(self):
        data = certificates()
        proofs, captures = reports()
        self.assertEqual(set(data), {p.name for p in read_lock()})
        self.assertEqual(set(data), set(CASES))
        self.assertEqual(len(data), 24)
        self.assertEqual(sum(len(p["inputs"]) for p in data.values()), 36)
        self.assertEqual(sum(c["theorems"] for c in data.values()), 224)
        self.assertEqual(sum(len(c["compared"]) for c in captures.values()), 72)
        self.assertEqual(sum(c["theorems"] for c in captures.values()), 328)
        self.assertEqual(sum(p["control"]["theorems"] for p in proofs.values()), 76)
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
            lambda c, l: c[0]["control"].update(sha256="a" * 64),
            lambda c, l: c[0].update(commands="echo success"),
            lambda c, l: c[0].update(diagnostic=""),
            lambda c, l: c[0]["proof"].update(leanchecker=False),
            lambda c, l: c[0]["proof"].update(theorems=0),
            lambda c, l: c[0]["dependency"].update(rule="True.intro"),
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

            lean("Rule", "theorem sound (n : Nat) (h : n = 7) : 7 = n := h.symm\n")
            check = "import Lean\nimport FactoryReplay\n" + dependency_check(
                Anchor("claim", "sample", "accepted", "sound"))
            def probe(accepted=": sample = 7 := rfl", claim=": 7 = sample := sound sample accepted"):
                lean("FactoryReplay", "import Rule\ndef sample : Nat := 7\n"
                     f"theorem accepted {accepted}\n"
                     f"theorem claim {claim}\n-- sound sample accepted\n")
                return lean("Audit", check)
            self.assertIn("LEANFACTORY_DEPENDENCY Rule", probe())
            with self.assertRaisesRegex(Failure, "omits its witness"):
                probe(claim=": 7 = sample := sound sample rfl")
            with self.assertRaisesRegex(Failure, "omits its rule"):
                probe(claim=": 7 = sample := accepted.symm")
            with self.assertRaisesRegex(Failure, "Claim claim omits its record"):
                probe(claim=": 7 = 7 := sound sample accepted")
            with self.assertRaisesRegex(Failure, "Witness accepted omits its record"):
                probe(accepted=": (7 : Nat) = 7 := rfl")
            with self.assertRaisesRegex(Failure, "undischarged parameters"):
                probe(accepted="(h : sample = 7) : sample = 7 := h",
                      claim=": 7 = sample := sound sample (accepted rfl)")
            with self.assertRaisesRegex(Failure, "assumes its conclusion"):
                probe(claim="(_h : 7 = sample) : 7 = sample := sound sample accepted")
