"""The reader and both project replays must use the exact same files."""
from pathlib import Path
import unittest
from unittest.mock import patch

from factory.certificates import sha
from factory.pair_cases import PAIRS
from factory.projects import Failure, HERE, TOOLCHAIN, read_json, read_lock
from factory.scan import SOURCES, assemble, issue_samples


class Scan(unittest.TestCase):
    def test_provenance(self):
        record = read_json(HERE / "evidence/scan.json")
        pins = {p.name: p.revision for p in read_lock()}
        profiles = {p["label"]: p for p in read_json(HERE / "evidence/profiles.json")["profiles"]}
        live = {p["name"]: p["compared"] for p in read_json(HERE / "evidence/recapture.json")["projects"]}
        self.assertEqual(record["toolchain"], TOOLCHAIN)
        self.assertEqual(record["proofSourceSHA256"], sha((HERE / "examples/Scan.lean").read_bytes()))
        self.assertEqual(record["parquetSHA256"], live["lean-parquet"]["examples/groups.parquet"])
        self.assertEqual(record["audit"]["modules"], 2)
        self.assertEqual(record["audit"]["certificates"], 6)
        self.assertEqual(len(record["inputs"]), 6)
        self.assertEqual(len(set(i["proofSHA256"] for i in record["inputs"].values())), 6)
        for label, (prefix, _) in SOURCES.items():
            entry = profiles[label]
            project = entry["project"]
            self.assertEqual(pins[project], record["revisions"][project])
            pair = entry["pair"]
            for suffix, saved in (("Good", entry), ("Alt", pair), ("Fault", pair["fault"])):
                row = record["inputs"][prefix + suffix]
                self.assertEqual(row["project"], project)
                self.assertEqual(row["inputSHA256"], live[project][row["source"]])
                self.assertEqual(row["proofSHA256"], saved["proofSHA256"])
                self.assertEqual(row["observation"], saved["observation"])
        obs = {k: item["observation"] for k, item in record["inputs"].items()}
        for suffix in ("Good", "Alt"):
            self.assertEqual(obs["Scan" + suffix]["hits"], obs["Arrow" + suffix]["selected"])
        self.assertNotEqual(obs["ScanGood"]["hits"], obs["ArrowAlt"]["selected"])
        self.assertEqual(obs["ScanFault"]["lost"], [3])
        self.assertEqual(obs["ArrowFault"]["ownerErrors"], [4, 5, 6, 7])
        self.assertEqual(obs["ArrowFault"]["payloadErrors"], [])

    def test_wrong_file_stops_before_emission(self):
        paths = {PAIRS[label].project: Path("unused") for label in SOURCES}
        with patch("factory.scan.bound_file", side_effect=[b"file", b'{"source":{"sha256":"other"}}']), \
                patch("factory.scan.issue") as emit:
            with self.assertRaisesRegex(Failure, "does not name the locked"):
                issue_samples(paths, Path("unused"))
            emit.assert_not_called()

    def test_certificate_imports(self):
        proofs = {prefix + suffix: (header + "\n").encode() for prefix, header in SOURCES.values()
                  for suffix in ("Good", "Alt", "Fault")}
        self.assertEqual(assemble(proofs).count(b"namespace "), 6)
        with self.assertRaisesRegex(Failure, "unexpected proof"):
            assemble(dict(proofs, extra=b""))
        with self.assertRaisesRegex(Failure, "unexpected imports"):
            assemble(dict(proofs, ArrowGood=b"import Other\n"))
