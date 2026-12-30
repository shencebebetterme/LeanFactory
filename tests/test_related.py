"""Challenge the sign, specialization and recording of each supplementary claim."""
from copy import deepcopy
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from factory.anchors import link
from factory.observations import Observation
from factory.pair_cases import PAIRS
from factory.projects import Failure, HERE, command, read_json
from factory.related import related_audit, related_source
from factory.scorecard import additional, evaluate_profiles, reports


class Related(unittest.TestCase):
    def test_verdict_is_not_truth(self):
        _, captures = reports()
        rows = additional(captures)
        extra = [r["pair"]["related"] for r in rows.values() if "related" in r.get("pair", {})]
        items = [x for group in extra for x in group["items"]]
        replays = [x for group in extra for x in group["replays"]]
        self.assertEqual((len(extra), len(items), len(replays)), (13, 31, 186))
        self.assertEqual(sum(r["exit"] == 2 for r in replays), 142)
        self.assertEqual(sum(not x["resultHolds"] for x in items), 25)
        self.assertEqual(sum(x["issued"] for x in items), 27)
        self.assertEqual({x["path"] for x in items if x["verified"] and x["resultHolds"]},
                         {"examples/kv/skipped.json", "examples/kv/wrong.json"})
        modules = [m for r in rows.values() for m in r.get("standalone", {}).values()]
        self.assertEqual((len(modules), sum(m["dependencyChecked"] for m in modules)), (223, 152))

    def test_independent_capture_and_proof_records(self):
        original = read_json(HERE / "evidence/profiles.json")
        _, live = reports()
        for edit in [
            lambda r, g, c: g["items"][3].update(resultHolds=False),
            lambda r, g, c: g["items"][3].update(routingRefuted=1),
            lambda r, g, c: g["items"][3].update(issued=True),
            lambda r, g, c: g["items"][2].update(verified=1),
            lambda r, g, c: g["items"][0].update(proof="Related2.lean"),
            lambda r, g, c: g["items"].reverse(),
            lambda r, g, c: g["audit"].update(leanchecker=1),
            lambda r, g, c: g["audit"].update(sha256="f" * 64),
            lambda r, g, c: g["items"][0]["observation"].clear(),
            lambda r, g, c: g["replays"][1].update(exit=1),
            lambda r, g, c: g["replays"][12].update(inputSHA256=g["items"][3]["sha256"]),
            lambda r, g, c: g["replays"][7].update(proofSHA256=g["items"][1]["proofSHA256"]),
            lambda r, g, c: g["replays"].pop(),
            lambda r, g, c: c[3].update(proofSHA256=c[4]["proofSHA256"]),
            lambda r, g, c: c[4].update(sha256=c[3]["sha256"]),
            lambda r, g, c: c.pop(),
            lambda r, g, c: r["standalone"]["Compact.lean"].update(dependencyChecked=False),
            lambda r, g, c: r["standalone"]["Related3.lean"].update(leanchecker=1),
            lambda r, g, c: r["standalone"]["Related4.lean"].update(sha256=g["items"][0]["proofSHA256"]),
            lambda r, g, c: r["standalone"].pop("Refused.lean"),
            lambda r, g, c: r["pair"].pop("related"),
            lambda r, g, c: r.pop("standalone"),
        ]:
            doc, captures = deepcopy(original), deepcopy(live)
            row = next(r for r in doc["profiles"] if r["label"] == "kv-decode")
            edit(row, row["pair"]["related"], captures[row["project"]]["pairs"]["kv-decode"]["related"])
            with self.subTest(line=edit.__code__.co_firstlineno), self.assertRaises(Failure):
                evaluate_profiles(doc, captures)

    def test_compiled_polarity(self):
        spec = replace(PAIRS["workers"], anchor=link("", "claim", "sample", "checked", "rule"),
                       captures=("bad", "good"), deny="decide +kernel")
        cases = {("toy", path): Observation(code, {"n": 4}, "case", "序号")
                 for path, code in [("bad", 1), ("good", 0)]}

        def good(n):
            return (f"import Rule\ndef sample : Nat := {n}\n"
                    "theorem checked : sample < 2 := by decide\n"
                    "theorem claim : sample ≤ 2 := rule sample checked\n").encode()

        with TemporaryDirectory() as tmp, patch.dict("factory.related.OBSERVATIONS", cases):
            def build(name, source):
                f = Path(tmp) / (name + ".lean")
                f.write_bytes(source)
                return command(HERE, "env", "LEAN_PATH=" + tmp, "lean", "--trust=0",
                               "--root=" + tmp, "-o", str(f.with_suffix(".olean")), str(f))

            build("Rule", "theorem rule (n : Nat) (h : n < 2) : n ≤ 2 := Nat.le_of_lt h\n".encode())
            build("FactoryReplay", good(0))
            raw = b"import Rule\ndef sample : Nat := 3\n"
            src = related_source("toy", spec, [raw, good(1)])
            audit = related_audit("toy", spec).encode()

            def check(text):
                build("FactoryRelated", text.encode())
                return build("Inspect", audit)

            self.assertIn("LEANFACTORY_RELATED 2", check(src))
            # At 2 the witness fails, but the claim still holds.
            with self.assertRaises(Failure):
                check(src.replace("Nat := 3", "Nat := 2"))
            for old, new, error in [
                ("¬observedResult Related1", "¬observedCheck Related1", "wrong observed proposition"),
                ("¬observedResult Related1", "Related1.sample > 2", "wrong observed proposition"),
                ("¬observedResult Related1", "¬(Related2.sample > 2)", "missing record"),
                ("rule sample checked", "rule sample (by decide)", "ignores its own witness"),
            ]:
                with self.subTest(new=new), self.assertRaisesRegex(Failure, error):
                    check(src.replace(old, new))
