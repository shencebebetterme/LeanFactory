"""The joint theorems must use the same inputs as the standalone and live runs."""
from pathlib import Path
import unittest
from unittest.mock import patch

from factory.certificates import sha
from factory.industrial import STUDIES
from factory.industrial_observations import OBSERVED
from factory.joins import JOINS, assemble, cases, issue_record
from factory.pair_cases import PAIRS
from factory.projects import Failure, HERE, TOOLCHAIN, read_json, read_lock


class JointChecks(unittest.TestCase):
    def test_replays_match(self):
        pins = {p.name: p.revision for p in read_lock()}
        live = {p["name"]: p["compared"] for p in read_json(HERE / "evidence/recapture.json")["projects"]}
        profiles = {p["label"]: p for p in read_json(HERE / "evidence/profiles.json")["profiles"]}
        for name, domains in JOINS.items():
            report = read_json(HERE / f"evidence/{name.lower()}.json")
            self.assertEqual(report["toolchain"], TOOLCHAIN)
            self.assertEqual(report["revisions"], {PAIRS[k].project: pins[PAIRS[k].project]
                                                   for k in domains.values()})
            audit = report["audit"]
            self.assertEqual(audit["proofSHA256"], sha((HERE / f"examples/{name}.lean").read_bytes()))
            self.assertEqual(audit["modules"], 2)
            self.assertIs(audit["leanchecker"], True)
            self.assertGreater(audit["theorems"], 8)
            size = 5 if name == "Rollout" else 6
            self.assertEqual(len(report["inputs"]), size)
            self.assertEqual(len({i["proofSHA256"] for i in report["inputs"].values()}), size)
            for domain, label in domains.items():
                profile, spec = profiles[label], PAIRS[label]
                if label == "kv-cache":
                    stale = report["inputs"]["PagesStale"]
                    self.assertEqual(stale["inputSHA256"], live[spec.project]["examples/stale.json"])
                    replay, = (item for item in profile["pair"]["related"]["items"]
                               if item["path"] == "examples/stale.json")
                    self.assertEqual(stale["proofSHA256"], replay["proofSHA256"])
                    self.assertEqual(stale["exit"], 1)
                    self.assertEqual(stale["project"], spec.project)
                for suffix, path, code, ref in (("Good", spec.first, 0, profile),
                                                ("Fault", spec.bad, 1, profile["pair"]["fault"])):
                    self.assertEqual(report["inputs"][domain + suffix], dict(
                        project=spec.project, path=path, exit=code, inputSHA256=live[spec.project][path],
                        proofSHA256=ref["proofSHA256"]))

    def test_same_asset_forwarding(self):
        report = read_json(HERE / "evidence/credit.json")
        directory = HERE / "examples/forwarding/records"
        summary = read_json(directory / "comparison.json")
        self.assertEqual(summary["bridgeSha256"], report["inputs"]["BridgeGood"]["inputSHA256"])
        self.assertEqual((summary["burned"], summary["fees"], summary["credited"]),
                         (2000027, 27, 2000000))
        self.assertEqual(summary["good"]["mismatches"], [])
        self.assertEqual([r["order"] for r in summary["bad"]["mismatches"]], [4101, 4102])
        for name, digest in report["forwarding"]["files"].items():
            self.assertEqual(digest, sha((directory / name).read_bytes()))
        for key, case in [("MerchantForward", "good"), ("MerchantReassigned", "bad")]:
            row = report["inputs"][key]
            self.assertEqual(row["source"], "LeanFactory")
            self.assertEqual(row["exit"], 0)
            self.assertTrue(summary[case]["merchantAccepted"])
            self.assertEqual(row["inputSHA256"], sha((directory / (case + ".json")).read_bytes()))
            self.assertEqual(row["proofSHA256"], sha(report["forwarding"]["proofs"][key].encode()))

    def test_registries_and_claims(self):
        self.assertEqual(set(OBSERVED), {s.removeprefix("lean-") for s in STUDIES})
        for label, (good, alternate, bad) in OBSERVED.items():
            self.assertIs(good["accepted"], True)
            self.assertIs(alternate["accepted"], True)
            self.assertIs(bad["accepted"], False)
            self.assertEqual(good.keys(), alternate.keys())
            self.assertEqual(good.keys(), bad.keys())
            self.assertGreater(len(good), 4)
            self.assertTrue(any(good[k] != bad[k] for k in good if k != "accepted"))
        self.assertTrue(OBSERVED["weight-sync"][2]["servedMatch"])
        self.assertEqual(OBSERVED["kv-cache"][2]["logitChanges"], 0)
        self.assertTrue(OBSERVED["cctp"][2]["balanced"])
        self.assertEqual(OBSERVED["stablecoin-ledger"][0]["lastPosted"],
                         OBSERVED["stablecoin-ledger"][2]["lastPosted"])

    def test_provenance_checked_before_compilation(self):
        case = PAIRS["weight-sync"].case
        path = Path("unused")
        for tag, final in ((sha(b"other"), b"input"), (sha(b"input"), b"different")):
            with patch("factory.joins.bound_file", side_effect=[b"input", final]), \
                    patch("factory.joins.issue") as emit:
                emit.return_value.read_bytes.return_value = f"-- input-sha256 {tag}\n".encode()
                with self.assertRaisesRegex(Failure, "mismatched input"):
                    issue_record(path, case, path, "WeightsGood")

    def test_imports_and_keys(self):
        for name, domains in JOINS.items():
            proofs = {prefix + suffix: f"import {STUDIES[PAIRS[label].project].library}\n".encode()
                      for prefix, label in domains.items() for suffix, _ in cases(label)}
            self.assertEqual(assemble(name, proofs).count("namespace "), len(proofs))
            with self.assertRaisesRegex(Failure, "extra inputs"):
                assemble(name, dict(proofs, foreign=b""))
            key = next(iter(proofs))
            with self.assertRaisesRegex(Failure, "unexpected import"):
                assemble(name, {**proofs, key: proofs[key] + b"import Other\n"})
            proofs.pop(key)
            with self.assertRaisesRegex(Failure, "missing"):
                assemble(name, proofs)
