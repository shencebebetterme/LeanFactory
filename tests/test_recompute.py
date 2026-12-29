"""The standalone tests need no siblings. reproduce.sh also recomputes every real case."""

from contextlib import redirect_stderr, redirect_stdout
from copy import deepcopy
from dataclasses import replace
from importlib import import_module
from io import StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from factory.certificates import sha
from factory.projects import Failure, HERE, read_json
from factory.recompute import __main__ as cli
from factory.recompute.common import Record, require
from factory.recompute.differences import changes, comparison, summary
from factory.recompute.replay import challenge, exact, replace_leaf, replay
from factory.recompute.sources import archived_records, compact, evidence, records


def sample(index, value):
    return Record(index, {"n": value}, {"n": value}, int(index == 2), f"test{index}", True)


def edit(name="wrong-product", index=1, old=6):
    return dict(name=name, index=index, edits=[[field, ["n"], old, 7] for field in ("raw", "view")],
                error="product mismatch")


def calculate(rows):
    for r in rows:
        require(r.raw == r.view, "inconsistent views")
    total = rows[0].raw["n"] * rows[1].view["n"]
    require(total == 42, "product mismatch")
    return {"product": total}


class Controls(unittest.TestCase):
    def setUp(self):
        self.rows = [sample(1, 6), sample(2, 7)]
        self.edits = [edit(), edit("second", 2, 7)]
        for item in self.edits[1]["edits"]:
            item[-1] = 8

    def test_both_sides_change_before_calculation(self):
        result = replay(calculate, self.rows, self.edits, deepcopy)
        self.assertEqual(result["facts"], {"product": 42})
        self.assertTrue(all(r["editedReadback"] for r in result["controls"].values()))
        self.assertEqual(self.rows, [sample(1, 6), sample(2, 7)])

    def test_no_op_or_one_sided_edits(self):
        for entry in (edit(index=0), edit(old=5), edit(old=7), edit(index=True)):
            with self.subTest(entry=entry), self.assertRaises(ValueError):
                challenge(calculate, self.rows, entry, deepcopy)
        for direction in (0, 1):
            item = edit()
            item["edits"].pop(direction)
            with self.assertRaisesRegex(ValueError, "control must"):
                challenge(calculate, self.rows, item, deepcopy)

    def test_edit_must_reproject_before_trying_to_reject_it(self):
        item = edit()
        item["edits"][1][-1] = 8
        with self.assertRaisesRegex(ValueError, "differs after projection"):
            challenge(calculate, self.rows, item, deepcopy)
        item["edits"][1][-1] = True
        item["edits"][0][-1] = 1
        with self.assertRaisesRegex(ValueError, "differs after projection"):
            challenge(calculate, self.rows, item, deepcopy)

    def test_missed_or_misdiagnosed_control(self):
        with self.assertRaisesRegex(ValueError, "missed control"):
            challenge(lambda rows: {}, self.rows, edit(), deepcopy)
        with self.assertRaisesRegex(ValueError, "wrong diagnosis"):
            challenge(calculate, self.rows, dict(edit(), error="random failure"), deepcopy)
        with self.assertRaisesRegex(ValueError, "repeated"):
            replay(calculate, self.rows, [edit(), edit()], deepcopy)
        with self.assertRaisesRegex(ValueError, "two independent"):
            replay(calculate, self.rows, [edit()], deepcopy)

    def test_fields_and_exact_types(self):
        for key, old in [(["a", -1], 0), (["a", False], 0), (["missing"], 0), (["a", 0], False)]:
            with self.assertRaises(ValueError):
                replace_leaf({"a": [0]}, key, old, 1)
        for x in (2.0, (1,), [b""], {1: "wrong"}, {True}, {"a": [0, None, 0.0]}):
            self.assertFalse(exact(x))
        self.assertTrue(exact({"values": [2**2000, True, None, "0"]}))

    def test_algorithm_cannot_change_inputs(self):
        def mutating(rows):
            rows[0].view["n"] = 42
            return {"n": 42}

        with self.assertRaisesRegex(ValueError, "altered its inputs"):
            replay(mutating, self.rows, self.edits, deepcopy)

    def test_reject_changes_outside_data(self):
        for field in ("status", "tag", "__dict__"):
            item = edit()
            item["edits"][0][0] = field
            with self.assertRaisesRegex(ValueError, "only data"):
                challenge(calculate, self.rows, item, deepcopy)
        item = edit()
        item["edits"].append(item["edits"][0])
        with self.assertRaisesRegex(ValueError, "duplicate"):
            challenge(calculate, self.rows, item, deepcopy)


class Comparison(unittest.TestCase):
    def test_json_pointer_and_missing_subtree(self):
        a = {"a/b": {"~": [False, None]}, "d": {"v": 2}}
        b = {"a/b": {"~": [0]}, "e": None}
        self.assertEqual(list(changes(a, b)), [
            dict(path="/a~1b/~0/0", before=False, after=0), dict(path="/a~1b/~0/1", before=None),
            dict(path="/d", before={"v": 2}), dict(path="/e", after=None),
        ])

    def test_order_is_preserved_when_looking_up_reverse_pair(self):
        a, b = sample(1, [1, 2]), sample(2, [2, 1])
        result = comparison(b, a, 1)
        self.assertEqual(result["records"], [2, 1])
        self.assertEqual(result["theorem"], "apart1_2")
        self.assertEqual(result["changes"], [{"path": "/n/0", "before": 2, "after": 1}])
        self.assertEqual(result["count"], 2)
        with self.assertRaisesRegex(ValueError, "identical"):
            comparison(a, replace(a, index=3), 1)

    def test_one_change_and_equal_status(self):
        item = summary([sample(1, None), sample(2, False), sample(3, 0)])
        self.assertEqual((item["pairs"], item["differentExits"]), (3, 2))
        self.assertEqual((item["oneChange"], item["oneChangeDifferentExits"]), (3, 2))
        with self.assertRaisesRegex(ValueError, "both statuses"):
            summary([sample(1, 1), sample(3, 2)])


class Sources(unittest.TestCase):
    """This small in-memory reference exercises the loader, not the correctness of the KV model."""

    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name) / "readback"
        self.folder = self.root / "kv-decode"
        self.folder.mkdir(parents=True)
        views = [{"slot": None}, {"slot": 0}]
        self.blobs = [compact(v) for v in views]
        export = (json.dumps(views, indent=2, sort_keys=True) + "\n").encode()
        (self.folder / "projections.json").write_bytes(export)
        (self.folder / "Samples.lean").write_bytes(b"data only")
        self.items = []
        for i, blob in enumerate(self.blobs, 1):
            proof = f"not executable {i}".encode()
            (self.folder / f"R{i}.lean").write_bytes(proof)
            (self.folder / f"R{i}.json").write_bytes(blob)
            self.items.append(dict(inputSHA256=sha(blob), proofSHA256=sha(proof), projectionSHA256=sha(blob),
                                   scalars=1, tag=f"example{i}", exit=i - 1, path=None))
        self.reference = {"kv-decode": dict(inputs=self.items, projectionsSHA256=sha(export),
                                            modules={"Samples": sha(b"data only")})}
        self.save()

    def save(self):
        text = json.dumps(self.reference, indent=2, sort_keys=True) + "\n"
        (self.root / "report.json").write_text(text)

    def load(self):
        return archived_records(self.root, ["kv-decode"], self.reference)["kv-decode"]

    def test_directory_and_missing_record(self):
        self.assertEqual([r.status for r in self.load()], [0, 1])
        (self.folder / "R2.json").unlink()
        with self.assertRaisesRegex(ValueError, "missing or unexpected"):
            self.load()

    def test_malformed_export_even_if_file_digest_matches(self):
        export = b'[{"slot": null},{"slot": false}]'
        (self.folder / "projections.json").write_bytes(export)
        self.reference["kv-decode"]["projectionsSHA256"] = sha(export)
        self.save()
        with self.assertRaisesRegex(Failure, "wrong or ambiguous"):
            self.load()

    def test_rewriting_submitted_hash_is_insufficient(self):
        trusted = deepcopy(self.reference)
        (self.folder / "R1.lean").write_bytes(b"rewritten evidence")
        self.items[0]["proofSHA256"] = sha(b"rewritten evidence")
        self.save()
        self.reference = trusted
        with self.assertRaisesRegex(ValueError, "report.json"):
            self.load()
        self.save()
        with self.assertRaisesRegex(ValueError, "R1.lean"):
            self.load()

    def test_symlink_and_unexpected_contents(self):
        extra = self.folder / "R3.json"
        extra.touch()
        with self.assertRaises(ValueError):
            self.load()
        extra.unlink()
        original = self.folder / "Samples.lean"
        real = original.rename(self.root.parent / "real")
        original.symlink_to(real)
        with self.assertRaisesRegex(ValueError, "regular file"):
            self.load()

    def test_input_and_projection_are_bound_separately(self):
        entry = self.reference["kv-decode"]
        for field in ("inputSHA256", "projectionSHA256", "scalars", "projectionsSHA256"):
            bad = deepcopy(entry)
            if field == "projectionsSHA256":
                bad[field] = "0" * 64
            else:
                bad["inputs"][0][field] = 999 if field == "scalars" else "0" * 64
            with self.subTest(field=field), self.assertRaises(ValueError):
                records("kv-decode", bad, self.blobs)

    def test_selecting_a_subset_still_checks_the_whole_directory(self):
        self.reference["another"] = self.reference["kv-decode"]
        (self.root / "another").mkdir()
        self.save()
        with self.assertRaisesRegex(ValueError, "another"):
            self.load()

    def test_cli_input_errors(self):
        for opts in (["invented"], ["ties", "ties"], ["--diff", "R1", "R1", "mixed"],
                     ["--diff", "R2", "R0", "mixed"], ["--diff", "R1", "R8", "mixed"],
                     ["--diff", "R1", "R3"], ["--limit", "3"], ["--out", str(self.root / "report.json")],
                     ["--readback", str(self.root), "--out", str(self.root / "next.json")]):
            with self.subTest(opts=opts), self.assertRaises(SystemExit) as exc, redirect_stderr(StringIO()):
                cli.main(opts)
            self.assertEqual(exc.exception.code, 2)
        self.assertFalse((self.root / "next.json").exists())

    def test_cli_failed_checks_do_not_publish_partial_output(self):
        dest = self.root.parent / "new.json"
        (self.folder / "R2.lean").write_bytes(b"changed")
        with patch.object(cli, "evidence", return_value=self.reference), redirect_stderr(StringIO()) as err:
            code = cli.main(["--readback", str(self.root), "--out", str(dest), "kv-decode"])
        self.assertIn("R2.lean", err.getvalue())
        self.assertEqual(code, 1)
        self.assertFalse(dest.exists())

    def test_diff_runs_exact_comparison_after_requested_checks(self):
        with patch.object(cli, "evidence", return_value=self.reference), \
                patch.object(cli, "run", return_value={}) as verify, redirect_stdout(StringIO()) as out:
            code = cli.main(["--readback", str(self.root), "--check", "--diff", "R1", "R2", "kv-decode"])
        self.assertEqual(code, 0)
        self.assertTrue(verify.call_args.args[2])
        self.assertEqual(json.loads(out.getvalue())["kv-decode"]["changes"],
                         [dict(path="/slot", before=None, after=0)])


class PublishedCalculations(unittest.TestCase):
    def test_scope_and_fingerprints(self):
        manifest = evidence()
        report = read_json(HERE / "evidence/recompute.json")
        controls = read_json(HERE / "factory/recompute/controls.json")
        self.assertEqual(set(report), set(manifest))
        self.assertEqual(set(report), set(controls))
        self.assertEqual(len(report), 24)
        for key, item in report.items():
            with self.subTest(key=key):
                implementation = import_module("factory.recompute." + key.replace("-", "_"))
                self.assertTrue(callable(implementation.evaluate))
                meta = manifest[key]
                for field in ("project", "revision"):
                    self.assertEqual(item[field], meta[field])
                self.assertEqual(item["readbackSHA256"], sha(compact(meta)))
                self.assertEqual(item["controlsSHA256"], sha(compact(controls[key])))
                self.assertEqual(item["inputs"], len(meta["inputs"]))
                self.assertEqual(item["comparisons"]["pairs"], meta["separations"])
                self.assertTrue(item["facts"] and exact(item["facts"]))
                self.assertEqual(len(controls[key]), 2)
                for step in controls[key]:
                    check = item["controls"][step["name"]]
                    self.assertEqual(check["index"], step["index"])
                    self.assertIn(step["error"], check["diagnosis"])
                    self.assertIs(check["projectionMatched"], True)
                    self.assertIs(check["editedReadback"], True)
                    self.assertEqual({edit[0] for edit in step["edits"]}, {"raw", "view"})

    def test_recorded_differences(self):
        report = read_json(HERE / "evidence/recompute.json")
        self.assertEqual(sum(item["inputs"] for item in report.values()), 160)
        for name, n in (("pairs", 694), ("differentExits", 376), ("oneChange", 13), ("oneChangeDifferentExits", 11)):
            self.assertEqual(sum(x["comparisons"][name] for x in report.values()), n)
        self.assertEqual(report["workers"]["facts"]["jobs"], 89)
        self.assertEqual(report["kv-decode"]["facts"]["equalEventsDespiteRefusal"], [7, 8, 10, 12, 16])
        self.assertEqual(report["groups"]["facts"]["extraIdsWithSameStatistics"], {"r7": [3], "r9": [5]})
