"""Regression tests for semantics, artifact integrity and the shape of the derived evidence."""

from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
import subprocess
import sys
import unittest

from factory.anchors import link
from factory.certificates import sha
from factory.crosscheck import recordings
from factory.projects import HERE, Failure, command, read_json, read_lock
from factory.scorecard import reports, additional
from factory.variants import Change, GENERATORS, PAIRS, prepare
from factory.variants.measure import accepts, bind
from factory.variants.proof import combined, outcome
from factory.variants.runner import compare
from factory.variants import groups


def sample_rows():
    return [(tag, i % 2, "reason", {"v": i}) for i, tag in enumerate("abcdefgh")]


class Inputs(unittest.TestCase):
    def test_generator_changes_cannot_edit_previous_rows(self):
        def changes():
            doc = {}
            for tag, status, reason, data in sample_rows():
                doc.update(data)
                yield tag, status, reason, doc

        rows = prepare(changes(), [])
        self.assertEqual([r.raw for r in rows], [f'{{"v":{i}}}\n'.encode() for i in range(8)])

    def test_no_duplicates_or_format_only_changes(self):
        with self.assertRaisesRegex(Failure, "distinct JSON"):
            prepare(sample_rows(), [b'{ "v" : 1 }'])
        rows = sample_rows()
        rows[-1] = (*rows[-1][:3], rows[2][3])
        with self.assertRaisesRegex(Failure, "distinct JSON"):
            prepare(rows, [])

    def test_names_counts_and_types(self):
        rows = sample_rows()
        for change in [("c", 0), ("baseline", 0), ("../bad", 0), ("a", True), ("a", 1.0), ("a", 1), ("a", 2)]:
            with self.subTest(change=change), self.assertRaises(Failure):
                prepare([(*change, *rows[0][2:]), *rows[1:]], [])
        with self.assertRaises(Failure):
            prepare(rows[:4], [])

    def test_midnight_is_an_interior_match(self):
        day = groups.DAY_US
        g = {"rows": [1, 2], "nullCount": 0, "bounds": [day - 1, day + 1]}
        q = {"atUs": 0, "beforeUs": day}
        self.assertFalse(groups._could_match(g, q))
        q["beforeUs"] += 1
        self.assertTrue(groups._could_match(g, q))
        g.update(bounds=None, nullCount=2)
        self.assertFalse(groups._could_match(g, q))
        g["nullCount"] = None
        self.assertTrue(groups._could_match(g, q))

    def test_measurement_binding(self):
        case = Change("masked-twin-read", 1, "one wrong read", b'{"a":1}')
        item = dict(tag=case.tag, reason=case.reason, exit=1, inputSHA256=sha(case.raw),
                    witnessHolds=False, resultHolds=True, certificate={"sha256": "e" * 64})
        values = dict(bad_gathers=0, cache_changes=0, support_changes=1,
                      context_changes=0, logit_changes=0, same_events=True)

        def check(row, readings):
            return bind("kv-decode", PAIRS["kv-decode"], [case], {"variants": [row]},
                        {case.tag: "e" * 64}, readings)

        self.assertEqual(check(item, {case.tag: values})[case.tag]["measured"], values)
        for key, wrong in [("exit", True), ("tag", "wrong"), ("inputSHA256", "e" * 64),
                           ("witnessHolds", 0), ("certificate", {"sha256": "1" * 64}),
                           ("resultHolds", False), ("reason", "wrong")]:
            with self.subTest(key=key), self.assertRaises(Failure):
                check({**item, key: wrong}, {case.tag: values})
        for data in [{}, {"other": values}, {case.tag: dict(values, same_events=False)},
                     {case.tag: dict(values, support_changes=0)}]:
            with self.assertRaises(Failure):
                check(item, data)

    def test_published_signs_and_links(self):
        signed = read_json(HERE / "evidence/variants.json")
        measured = read_json(HERE / "evidence/measurements.json")
        _, live = reports()
        profiles = additional(live)
        pins = {p.name: p.revision for p in read_lock()}
        self.assertEqual(set(signed), set(GENERATORS))
        self.assertEqual(set(measured), set(signed))
        self.assertEqual(len(signed), 8)
        counts = []
        for label, entry in signed.items():
            spec = PAIRS[label]
            self.assertEqual(entry["project"], spec.project)
            self.assertEqual(entry["revision"], pins[spec.project])
            self.assertEqual(entry["result"], spec.anchor.result)
            self.assertEqual(entry["witness"], spec.anchor.witness)
            self.assertEqual(entry["baselineSHA256"], profiles[label]["proofSHA256"])
            self.assertEqual(entry["sources"], {p: live[spec.project]["compared"][p]
                                                for _, p, _, _ in recordings(label, spec)})
            self.assertEqual([entry[k] for k in ("pairings", "wrongProofs", "wrongBodies")], [81, 72, 72])
            rows = entry["variants"]
            self.assertEqual(len(rows), 8)
            self.assertEqual(len({row["inputSHA256"] for row in rows}), 8)
            self.assertEqual(len({row["certificate"]["sha256"] for row in rows}), 8)
            self.assertEqual({r["tag"] for r in rows}, set(measured[label]))
            self.assertEqual(sum(r["exit"] for r in rows), 4)
            for row in rows:
                with self.subTest(label=label, tag=row["tag"]):
                    item = measured[label][row["tag"]]
                    self.assertIs(type(row["exit"]), int)
                    self.assertIn(row["exit"], (0, 1))
                    self.assertIs(row["certificate"]["leanchecker"], True)
                    self.assertIs(row["certificate"]["dependencyChecked"], row["exit"] == 0)
                    self.assertEqual(row["inputSHA256"], item["inputSHA256"])
                    self.assertEqual(row["certificate"]["sha256"], item["proofSHA256"])
                    self.assertIs(accepts(label, item["measured"]), row["exit"] == 0)
                    change = Change(row["tag"], row["exit"], row["reason"], b"")
                    witness, result, _ = outcome(label, spec, change)
                    self.assertIs(witness, row["witnessHolds"])
                    self.assertIs(result, row["resultHolds"])
                    counts.append((row["exit"], witness, result))
        self.assertCountEqual(counts, [(0, True, True)] * 32 + [(1, True, True)] * 4 +
                              [(1, False, True)] * 5 + [(1, False, False)] * 23)

    def test_same_observations_can_conceal_a_change(self):
        measurements = read_json(HERE / "evidence/measurements.json")
        records = {label: {k: v["measured"] for k, v in group.items()} for label, group in measurements.items()}
        self.assertEqual(sum(r["steps"] for r in records["continuation"].values()), 14)
        self.assertEqual(sum(r["logits"] for r in records["kv-decode"].values()), 544)
        self.assertEqual(sum(r["same_events"] for r in records["kv-decode"].values()), 7)
        self.assertEqual(sum(r["comparisons"] for r in records["window"].values()), 80)
        self.assertEqual(sum(r["maskedByWords"] for r in records["window"].values()), 4)
        self.assertEqual(sum(r["glooCalls"] for r in records["workers"].values()), 24)
        self.assertEqual(records["overlap"]["gather-ring"]["strict_orders"], 0)
        self.assertEqual(sum(r["logs"] for r in records["custody"].values()), 448)
        match = records["receipt-window"]["hidden-collision"]
        self.assertIs(match["scanEqual"], True)
        self.assertEqual(match["globalIndexDifferences"], 1)
        a = records["groups"]["keep-twins"]
        b = records["groups"]["drop-twins"]
        self.assertEqual((a["fullIds"], a["manualIds"]), ([3, 9, 10, 16], [3, 9, 10, 16]))
        self.assertEqual((a["nativeIds"], b["nativeIds"], b["manualIds"]), ([9, 10, 16], [9, 10, 16], [3, 16]))
        self.assertEqual(a["manualRows"], b["manualRows"])
        for name, row_id in (("drop-overnight", 3), ("drop-unknown", 5)):
            doc = records["groups"][name]
            self.assertEqual(doc["manualIds"], doc["fullIds"])
            self.assertEqual(doc["witness"]["fullIds"], sorted([row_id] + doc["fullIds"]))


class Verification(unittest.TestCase):
    def test_compare_is_data_only_and_exact(self):
        with TemporaryDirectory() as tmp:
            a, b = (Path(tmp) / name for name in ("generated", "candidate"))
            for directory in (a, b):
                (directory / "a").mkdir(parents=True)
                (directory / "a" / "Test.lean").write_bytes(b"#check False")
            compare(a, b)
            file = b / "a" / "Test.lean"
            for data in (b"", b"#check True ", b"#check False\n"):
                file.write_bytes(data)
                with self.assertRaises(Failure):
                    compare(a, b)
            file.unlink()
            with self.assertRaisesRegex(Failure, "missing"):
                compare(a, b)
            file.symlink_to(a / "a" / "Test.lean")
            with self.assertRaisesRegex(Failure, "unexpected"):
                compare(a, b)
            file.unlink()
            file.write_bytes(b"#check False")
            (b / "extra").mkdir()
            with self.assertRaisesRegex(Failure, "unexpected"):
                compare(a, b)

    def test_arguments_never_clobber_existing_output(self):
        with TemporaryDirectory() as tmp:
            out = Path(tmp) / "old"
            out.write_bytes(b"saved")
            for name in ("factory.variants", "factory.variants.measure"):
                for args in (["--out", str(out)], ["--out", str(out.parent / "fresh"), "bad-label"],
                             ["--out", str(out.parent / "fresh"), "overlap", "overlap"]):
                    run = subprocess.run([sys.executable, "-m", name, *args], cwd=HERE, capture_output=True)
                    self.assertEqual(run.returncode, 2, run.stderr)
            self.assertEqual(out.read_bytes(), b"saved")
            self.assertEqual(list(out.parent.iterdir()), [out])


    def test_compiled_witness_and_signed_result(self):
        spec = replace(PAIRS["workers"], anchor=link("", "result", "sample", "checked", "rule"),
                       deny="decide +kernel")

        def positive(n):
            return (f"import Rule\ndef sample : Nat := {n}\n"
                    "theorem checked : sample < 2 := by decide\n"
                    "theorem result : sample ≤ 2 := rule sample checked\n").encode()

        rows = [Change("good", 0, "one", b""), Change("bad", 1, "three", b"")]
        code, audit = combined("example", spec, rows, [positive(1), b"import Rule\ndef sample : Nat := 3\n"])
        with TemporaryDirectory() as tmp:
            def build(name, source):
                f = Path(tmp) / (name + ".lean")
                f.write_text(source)
                return command(HERE, "env", "LEAN_PATH=" + tmp, "lean", "--trust=0", "--root=" + tmp,
                               "-o", str(f.with_suffix(".olean")), str(f))

            build("Rule", "theorem rule (n : Nat) (h : n < 2) : n ≤ 2 := Nat.le_of_lt h\n")
            build("FactoryReplay", positive(0).decode())

            def check(text, probe=audit):
                build("FactoryChanges", text)
                return build("Inspect", probe)

            self.assertIn("LEANFACTORY_VARIANTS 2", check(code))
            for old, new, message in [
                ("¬observedResult Change2", "¬observedCheck Change2", "wrong detail or polarity"),
                ("¬observedCheck Change2", "¬(Change1.sample > 2)", "detached input"),
                ("rule sample checked", "rule sample (by decide)", "does not use the stated premise"),
            ]:
                with self.subTest(edit=new), self.assertRaisesRegex(Failure, message):
                    check(code.replace(old, new))
            wrong = audit.replace("Change2, false, false, false", "Change2, false, false, true")
            with self.assertRaisesRegex(Failure, "wrong detail or polarity"):
                check(code, wrong)

    def test_refusal_can_preserve_both_premise_and_result(self):
        spec = PAIRS["continuation"]
        case = Change("missed-final-decay", 1, "test", b"")
        src, probe = combined("continuation", spec, [case], [b"import Rule\n"])
        self.assertIn("historyFails : ¬observedHistory Change1", src)
        self.assertIn("Change1.ContinuationReplay.result : observedResult Change1", src)
        self.assertIn("Change1.ContinuationReplay.checked : observedCheck Change1", src)
        self.assertIn("Change1, false, true, true", probe)
        self.assertIn("check `ContinuationReplay.observed", probe)
