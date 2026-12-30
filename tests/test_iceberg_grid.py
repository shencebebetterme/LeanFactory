"""Exercise the matrix without either upstream reader installed."""
from collections import Counter
import csv
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from factory.certificates import sha
from factory.iceberg_grid import ARCHIVE, KEYS, PAIRS, check_one, check_pair, data, line, load, location, rows, validate
from factory.projects import Failure, HERE, parse_json, read_json, read_lock


def captures():
    raw = (ARCHIVE / "records.jsonl").read_text().splitlines(keepends=True)
    return {key: parse_json(s, location(key)) for key, s in zip(KEYS, raw, strict=True)}


class IcebergGrid(unittest.TestCase):
    def test_reports_and_coverage(self):
        traces = captures()
        self.assertEqual((len(traces), len(PAIRS)), (60, 40))
        self.assertEqual(len({location(k) for k in traces}), 60)
        report = read_json(ARCHIVE / "report.json")
        pin, = [p for p in read_lock() if p.name == "lean-iceberg"]
        self.assertEqual(report["revision"], pin.revision)
        self.assertEqual(report["archiveSHA256"], sha((ARCHIVE / "records.jsonl").read_bytes()))
        self.assertEqual(report["matrixSHA256"], sha((ARCHIVE / "matrix.csv").read_bytes()))
        self.assertEqual(report["audit"]["proofSHA256"], sha((HERE / "examples/Visibility.lean").read_bytes()))
        self.assertIs(report["audit"]["leanchecker"], True)
        self.assertEqual(report["audit"]["modules"], 2)
        self.assertEqual("".join(map(line, traces.values())), (ARCHIVE / "records.jsonl").read_text())
        with (ARCHIVE / "matrix.csv").open() as stream:
            entries = list(csv.DictReader(stream))
        failed = Counter()
        for k, item in zip(PAIRS, entries, strict=True):
            sid, i, mode = k
            ref = traces[sid, i, "post"]
            t = traces[k]
            validate(k, t)
            validate((sid, i, "post"), ref)
            self.assertEqual(item["proof"], location(k) + "/Compare.lean")
            self.assertEqual(item["version"], t["source"]["pyiceberg"])
            self.assertEqual(len(item["sha256"]), 64)
            self.assertEqual(item["referencePage"], line(ref["page"]).strip())
            self.assertEqual(item["candidatePage"], line(t["page"]).strip())
            self.assertEqual(item["loadedPositions"], str(len(t["loaded"])))
            same = rows(t) == rows(ref)
            self.assertEqual(str(same), item["sameRows"])
            self.assertEqual(str(same), item["accepted"])
            if not same:
                self.assertEqual((sid, mode), (202, "old"))
                self.assertEqual([r for r in rows(t) if r not in rows(ref)], [[1, 2, 8]])
                failed.update(["refuted"])
                if t["page"] == ref["page"]:
                    failed.update(["identicalPage"])
                if [r[2] for r in t["page"]] == [r[2] for r in ref["page"]]:
                    failed.update(["identicalAmounts"])
        self.assertEqual(failed, dict(refuted=8, identicalPage=2, identicalAmounts=7))
        self.assertEqual({k: report[k] for k in failed}, failed)

    def test_page_can_match_while_the_scan_is_wrong(self):
        traces = captures()
        ref = traces[202, 1, "post"]
        old = traces[202, 1, "old"]
        self.assertEqual((ref["query"]["limit"], ref["page"]), (1, [[1, 0, 3]]))
        self.assertNotEqual(ref["scan"], rows(ref))
        answer = dict(verified=True, accepted=False, sameRows=False, samePage=True, sameAmounts=True,
                      referencePage=ref["page"], candidatePage=old["page"])
        self.assertEqual(check_pair(ref, old, answer), (False, True, True))
        with self.assertRaisesRegex(Failure, "inconsistent"):
            check_pair(ref, old, dict(answer, accepted=True))
        with self.assertRaisesRegex(Failure, "DuckDB"):
            check_pair(ref, dict(old, duck=old["scan"]), answer)

    def test_multiplicity_and_sorting(self):
        source = captures()[202, 5, "post"]
        actual = rows(source)
        self.assertEqual(rows(dict(source, scan=list(reversed(source["scan"])))), actual)
        self.assertNotEqual(rows(dict(source, scan=source["scan"] + [actual[0]])), actual)

    def test_namespace_and_query_bindings(self):
        traces = captures()
        k = (202, 5, "old")
        with self.assertRaisesRegex(Failure, "version"):
            validate(k, traces[202, 5, "new"])
        with self.assertRaisesRegex(Failure, "query"):
            validate(k, traces[202, 4, "old"])
        with TemporaryDirectory() as tmp:
            dest = Path(tmp)
            for key in [(202, 5, "post"), k]:
                folder = dest / location(key)
                folder.mkdir(parents=True)
                (folder / "scan.json").write_bytes(data(traces[key]))
            (folder / "Compare.lean").write_text("import Iceberg\n-- input-sha256 changed\n")
            with patch("factory.iceberg_grid.invoke", return_value=b"{}"), \
                    patch("factory.iceberg_grid.check_pair", return_value=(False, False, True)), \
                    self.assertRaisesRegex(Failure, "unbound"):
                check_one(dest, dest, traces, k)

    def test_missing_records(self):
        with TemporaryDirectory() as tmp:
            work = Path(tmp)
            (work / "records.jsonl").write_text("{}\n")
            with patch("factory.iceberg_grid.ARCHIVE", work), self.assertRaisesRegex(Failure, "incomplete"):
                load(work, work, None, False)
