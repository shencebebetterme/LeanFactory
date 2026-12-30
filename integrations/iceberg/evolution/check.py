"""Exercise real archived observations, negative controls and optional live producers."""

import argparse
from collections import Counter
from copy import deepcopy
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory
import unittest

from ..formats import canonical, decode, digest, read, rows_digest, write
from . import archive, fixture, layout, readers
from .run import replay

HERE = Path(__file__).resolve().parent
ORDERS = HERE / "sample"
CASH = HERE / "spark-sample"


def document(folder, name):
    return decode(read(folder / (name + ".json")))


def table_bytes(folder):
    return {p.relative_to(folder): digest(p.read_bytes()) for p in folder.rglob("*") if p.is_file()}


class Case(unittest.TestCase):
    def setUp(self):
        scratch = TemporaryDirectory(prefix="iceberg-evolution-test-")
        self.addCleanup(scratch.cleanup)
        self.tmp = Path(scratch.name).resolve()


class Offline(Case):
    def test_release_and_regeneration(self):
        out = self.tmp / "passed"
        report = replay(REPO, ORDERS, out=out)
        self.assertEqual(report["status"], "accepted")
        self.assertTrue(report["verified"] and report["accepted"])
        self.assertEqual(report["checked"], ["pyiceberg", "duckdb", "spark"])
        self.assertEqual([e["observedRows"] for e in report["engines"]], [9, 9, 9])
        self.assertEqual(report["evolution"]["physicalRows"], 10)
        example = report["evolution"]["nameReuse"]
        self.assertEqual((example["keptID"], example["newID"]), (2, 4))
        self.assertEqual(example["byID"], [1250, None])
        self.assertEqual(example["byName"], [None, 1250])
        self.assertEqual(report, replay(REPO, ORDERS, verify=out))
        proof = out / "acceptance.lean"
        text = proof.read_text()
        for name in ("layout", "bound", "absentMeansOptional", "exact", "exampleExists", "swapped", "reader2", "origin2", "agree2"):
            self.assertIn("theorem " + name + " ", text)
        self.assertNotIn("theorem followsNames", text)
        proof.write_text(text + "\n#eval 0\n")
        with self.assertRaisesRegex(ValueError, "regeneration"):
            replay(REPO, ORDERS, verify=out)

    def test_name_control_same_count_and_filter_loss(self):
        for case, expected, observed, lost in (
            (ORDERS, 9, 9, ["east", 1250, None]),
            (CASH, 6, 4, ["east", "9007199254740993.25", None]),
        ):
            out = self.tmp / case.name
            report = replay(REPO, case, out=out, control=True)
            self.assertTrue(report["verified"])
            self.assertEqual(report["status"], "refuted")
            self.assertFalse(report["accepted"])
            self.assertEqual(report["expectedRows"], expected)
            self.assertEqual([e["accepted"] for e in report["engines"]], [True, True, True, False])
            self.assertEqual(report["engines"][-1]["observedRows"], observed)
            self.assertEqual(report["engines"][-1]["witness"], dict(
                row=lost, expected=2, observed=0, suppressedPositions=[]))
            source = (out / "acceptance.lean").read_text()
            for name in ("namesChangeAnswer", "followsNames", "refuted3"):
                self.assertIn("theorem " + name + " ", source)

    def test_name_model_cannot_be_faked_by_copying_correct_rows(self):
        # Update every local file hash. The Lean statement about the wrong
        # scan still has to hold on the actual projected values.
        snap, _, _, observations, _ = archive.load(ORDERS)
        observations["by-name"]["rows"] = observations["duckdb"]["rows"]
        folder = self.tmp / "changed"
        folder.mkdir()
        archive.save(folder, snap, document(ORDERS, "layout"), observations)
        out = self.tmp / "result"
        with self.assertRaisesRegex(ValueError, "kernel error in certificate"):
            replay(REPO, folder, out=out, control=True)
        self.assertFalse(out.exists())

    def test_layout_and_commit_constraints(self):
        snapshot, evidence = document(ORDERS, "snapshot"), document(ORDERS, "layout")
        for mutate in (
            lambda d: d["commits"][0].update(sequence=2),
            lambda d: d["commits"][2].update(schemaId=1),
            lambda d: d["schemas"][2]["columns"][1].update(required=True),
            lambda d: d["schemas"][1]["columns"][1].update(type="string"),
            lambda d: d["schemas"][1]["columns"][1].update(name="AMOUNT"),
            lambda d: d["schemas"][2]["columns"].pop(2),
            lambda d: d["schemas"][0]["columns"][0].update(id=True),
            lambda d: d["schemas"][0]["columns"][1].update(id=1),
            lambda d: d["files"][0]["order"].pop(),
            lambda d: d["files"][0]["order"].reverse(),
            lambda d: d["files"][1]["rows"][0].__setitem__(1, True),
            lambda d: d["files"][0].update(path="other.parquet"),
            lambda d: d["files"][0]["rows"].pop(),
            lambda d: d["binding"].update(tableUuid="other"),
        ):
            changed = deepcopy(evidence)
            mutate(changed)
            with self.assertRaises((ValueError, TypeError)):
                layout.validate(snapshot, changed, control=True)

    def test_rebound_inventory_cannot_launder_name_alias(self):
        snapshot, evidence = document(ORDERS, "snapshot"), document(ORDERS, "layout")
        inv = snapshot["inventory"]
        old, = [f for f in inv["files"] if f["seq"] == 1]
        # Both are nullable longs, so the logical row types still check.
        old["rows"][0][1], old["rows"][0][2] = old["rows"][0][2], old["rows"][0][1]
        snapshot["binding"]["inventorySha256"] = digest(canonical(inv))
        evidence["binding"] = snapshot["binding"]
        from upgrade_format import validate_snapshot
        validate_snapshot(snapshot)
        with self.assertRaisesRegex(ValueError, "field-ID projection mismatch"):
            layout.validate(snapshot, evidence, control=True)

    def test_mixed_capture_and_symlinks(self):
        folder = self.tmp / "changed"
        shutil.copytree(ORDERS, folder)
        (folder / "spark.json").write_bytes(read(CASH / "spark.json"))
        with self.assertRaisesRegex(ValueError, "capture file mismatch"):
            archive.load(folder)
        (folder / "spark.json").unlink()
        (folder / "spark.json").symlink_to(ORDERS / "spark.json")
        with self.assertRaises(OSError):
            archive.load(folder)
        meta = document(ORDERS, "capture")
        (folder / "spark.json").unlink()
        meta["assets"].pop("spark")
        (folder / "capture.json").write_bytes(canonical(meta))
        with self.assertRaisesRegex(ValueError, "missing reader"):
            archive.load(folder)

    def test_no_overwrite_or_partial_output(self):
        out = self.tmp / "existing"
        out.mkdir()
        (out / "keep").write_text("original")
        with self.assertRaisesRegex(ValueError, "new output directory"):
            replay(REPO, ORDERS, out=out)
        self.assertEqual((out / "keep").read_text(), "original")


class Live(Case):
    def test_fresh_duckdb_pyiceberg_and_optional_spark(self):
        root, capture = self.tmp / "orders", self.tmp / "capture"
        meta = fixture.build(root)
        before = table_bytes(root)
        from freeze import freeze
        with self.assertRaisesRegex(ValueError, "selected manifest schema changed"):
            freeze(meta, document(root, "query"))
        readers.capture(meta, root / "query.json", capture, control=True, spark_python=SPARK)
        self.assert_measured(ORDERS, capture)
        report = replay(REPO, capture, out=self.tmp / "proof", control=True, metadata=meta)
        self.assertEqual(report["status"], "refuted")
        self.assertTrue(report["sourceRechecked"])
        self.assertEqual(table_bytes(root), before)
        with meta.open("ab") as stream:
            stream.write(b" ")
        with self.assertRaisesRegex(ValueError, "source bytes or layout changed"):
            readers.recheck(meta, document(capture, "snapshot"), capture)

    def assert_measured(self, expected, folder):
        snapshot, _, summary, observations, _ = archive.load(folder)
        self.assertEqual(summary["physicalRows"], 10 if expected == ORDERS else 8)
        self.assertEqual(document(folder, "layout")["schemas"], document(expected, "layout")["schemas"])
        self.assertNotEqual(snapshot["binding"], document(expected, "snapshot")["binding"])
        for key, obs in observations.items():
            archived = document(expected, key)
            self.assertEqual(obs["version"], archived["version"])
            self.assertEqual(rows_digest(obs["rows"]), rows_digest(archived["rows"]))

    def test_query_only_the_new_field(self):
        root = self.tmp / "orders"
        meta = fixture.build(root)
        q = dict(document(root, "query"), columns=["amount"], predicates=[])
        write(root / "new-only.json", q)
        capture = self.tmp / "capture"
        readers.capture(meta, root / "new-only.json", capture)
        _, physical, _, observations, _ = archive.load(capture)
        self.assertEqual(sum(len(rows) for cols, rows in physical if not cols), 7)
        self.assertEqual(Counter(r[0] for r in observations["duckdb"]["rows"]), Counter({None: 8, 2200: 1, 1780: 1}))
        self.assertTrue(replay(REPO, capture, out=self.tmp / "ok")["accepted"])
        with self.assertRaisesRegex(ValueError, "original ID"):
            readers.capture(meta, root / "new-only.json", self.tmp / "blocked", control=True)

    def test_control_does_not_always_refute(self):
        root = self.tmp / "orders"
        meta = fixture.build(root)
        q = document(root, "query")
        q["predicates"][0]["value"] += 7
        write(root / "latest.json", q)
        capture = self.tmp / "capture"
        readers.capture(meta, root / "latest.json", capture, control=True)
        result = replay(REPO, capture, out=self.tmp / "control", control=True)
        self.assertEqual(result["status"], "no-difference")
        self.assertFalse(result["accepted"])
        self.assertTrue(all(r["accepted"] for r in result["engines"]))

    def test_fail_closed_profile(self):
        from .source import freeze_current

        root = self.tmp / "orders"
        meta = fixture.build(root)
        doc, q = decode(read(meta)), document(root, "query")
        for mutate in (
            lambda d: d.update({"format-version": 3}),
            lambda d: d["snapshots"][0]["summary"].update(operation="overwrite"),
            lambda d: d["snapshots"].pop(0),
            lambda d: d["snapshots"][-1].update({"manifest-list": "s3://not-contacted/file.avro"}),
            lambda d: d["schemas"][2]["fields"][1].update({"initial-default": 1}),
            lambda d: d["schemas"][1]["fields"][1].update(type="double"),
            lambda d: d["partition-specs"][0]["fields"].append({"transform": "identity"}),
            lambda d: d["properties"].update({"schema.name-mapping.default": "[]"}),
        ):
            changed = deepcopy(doc)
            mutate(changed)
            meta.write_bytes(canonical(changed))
            with self.assertRaises(ValueError):
                freeze_current(meta, q)
        meta.write_bytes(canonical(doc))
        with self.assertRaisesRegex(ValueError, "current snapshot"):
            freeze_current(meta, dict(q, snapshotId=doc["snapshots"][0]["snapshot-id"]))
        with self.assertRaisesRegex(ValueError, "outside"):
            readers.capture(meta, root / "query.json", meta.parent.parent / "unsafe")

    def test_spark_sql_ddl(self):
        if SPARK is None:
            self.skipTest("supply --spark-python to recreate the Spark SQL writer")
        import subprocess
        root = self.tmp / "settlements"
        proc = subprocess.run([str(SPARK), "-B", "-m", "integrations.iceberg.evolution", "spark-fixture",
                               "--out", str(root)], cwd=HERE.parents[2], text=True, capture_output=True, timeout=300)
        self.assertEqual(proc.returncode, 0, proc.stderr[-1000:])
        meta = Path(proc.stdout.strip())
        capture = self.tmp / "capture"
        readers.capture(meta, root / "query.json", capture, control=True, spark_python=SPARK)
        self.assert_measured(CASH, capture)
        good = replay(REPO, capture, out=self.tmp / "result", metadata=meta)
        self.assertTrue(good["verified"] and good["accepted"])
        self.assertEqual(good["expectedRows"], 6)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--root", type=Path, default=HERE.parents[3])
    parser.add_argument("--live", action="store_true")
    parser.add_argument("--spark-python", type=Path)
    args = parser.parse_args()
    REPO = layout.use_repository(args.root)
    SPARK = args.spark_python.absolute() if args.spark_python else None
    classes = (Offline, Live) if args.live else (Offline,)
    suite = unittest.TestSuite(unittest.defaultTestLoader.loadTestsFromTestCase(cls) for cls in classes)
    raise SystemExit(not unittest.TextTestRunner(verbosity=2).run(suite).wasSuccessful())
