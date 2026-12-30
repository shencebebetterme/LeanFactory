"""Offline regression cases for selection, peer cuts and partial RPC results."""

from argparse import Namespace
from copy import deepcopy
import json
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from factory.acceptance.protocol import encoded, sha
from factory.acceptance.trees import inventory, read_document
from factory.projects import Failure, HERE
from integrations.corroborate import pack
from integrations.corroborate.run import first_header
from integrations.credit.runtime import snapshot

from .__main__ import prepare, read_export
from .capture import collect
from .provider import Pending, Replay

CASES = HERE / "integrations/credit"
HOOK, PLAIN = CASES / "sample", CASES / "sample-iris"


class SelectionTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.work = Path(tmp.name).resolve()
        self.a, self.b = read_export(HOOK)
        self.deployment = read_document(HOOK / "bridge/deployment.json")
        self.policy = read_document(HOOK / "merchant/policy.json")

    def command(self, action, source, output, code=0):
        p = subprocess.run([sys.executable, "-EBS", "-m", "integrations.rpc", action, source,
                            "--out", output], cwd=HERE, capture_output=True, timeout=30)
        self.assertEqual(p.returncode, code, p.stderr)
        self.assertEqual(output.exists(), not code)
        return json.loads(p.stdout) if not code else p.stderr.decode()

    def archive(self, full=None):
        (self.work / "bridge").mkdir(exist_ok=True)
        for key, data in (("source", self.a), ("destination", self.b)):
            (self.work / f"bridge/{key}.json").write_bytes(encoded(data))
        if full is not None:
            (self.work / "merchant").mkdir(exist_ok=True)
            (self.work / "merchant/views.json").write_bytes(encoded(full))
        return read_export(self.work)

    def test_minimum_depth_and_iris(self):
        for case, digest in ((HOOK, "87906a520fb8c77cb818896c186cba368f92d6dcd838a0e399fd331cc246bee6"),
                             (PLAIN, "6fc1bf2d1f9727b49f59d96deea21b3d57a1a24d04fc9fe712d26b06bee5d1a1")):
            before = inventory(case)
            target = self.work / case.name
            result = self.command("selection", case, target)
            self.assertEqual(result, dict(iris=case == PLAIN, selectionOnly=True,
                                          inputSHA256=sha(encoded(before)), selectionSHA256=digest))
            self.assertEqual(set(inventory(target)), {"transactions.json"})
            self.assertEqual(sha((target / "transactions.json").read_bytes()), digest)
            self.assertEqual(inventory(case), before)
        self.assertIn("--iris", self.command("plan", PLAIN, self.work / "request", 2))
        incomplete = shutil.copytree(PLAIN, self.work / "incomplete")
        (incomplete / "iris/orders.json").unlink()
        self.command("selection", incomplete, self.work / "partial", 2)

    def test_raw_branches_have_an_explicit_source_tip(self):
        self.archive()
        with TemporaryDirectory() as tmp:
            dest = Path(tmp) / "selection"
            self.command("selection", self.work, dest)
            spec = read_document(dest / "transactions.json")
            self.assertEqual(spec.pop("sourceTip"), 14)
            self.assertEqual(spec, json.loads(prepare(HOOK)["transactions.json"]))
            (self.work / "extra.json").write_text("{}")
            self.command("selection", self.work, Path(tmp) / "extra", 2)

    def test_exact_peer_height_and_distinct_header(self):
        # The approved window extends one block beyond the minimum. Query the
        # identical archived node, then a different hash at that SAME height.
        primary = shutil.copytree(HOOK, self.work / "primary")
        self.deployment["sourceDepth"] = 1
        (primary / "bridge/deployment.json").write_bytes(encoded(self.deployment))
        self.assertEqual(json.loads(prepare(primary)["transactions.json"])["sourceTip"], 14)
        for which in ("identical", "different"):
            if which == "different":
                self.a["blocks"][-1]["hash"] = "0x" + "ef" * 32
            args = Namespace(primary=primary, peer=None, nodes=HERE / "integrations/corroborate/nodes.json",
                             expect_nodes=None, expect_primary=sha(encoded(inventory(primary))),
                             out=self.work / which, canonical=True, bulk=True)
            with patch.object(pack, "Endpoint", side_effect=[Replay(self.a), Replay(self.b)]):
                pack.collect(args)
            peer = args.out / "peer"
            self.assertEqual(read_document(peer / "bridge/source.json"), self.a)
            where = first_header("bridge.source", snapshot(primary), snapshot(peer))
            if which == "identical":
                self.assertIsNone(where)
            else:
                self.assertEqual((where["primary"]["height"], where["peer"]["height"]), (14, 14))
                self.assertNotEqual(where["primary"]["hash"], where["peer"]["hash"])

    def test_source_tip_validation(self):
        original = json.loads(prepare(HOOK)["transactions.json"])
        for tip, error in ((True, Failure), ("14", Failure), (-1, Failure), (11, Failure),
                           (13, Pending), (15, Pending), (75, Failure)):
            with self.subTest(tip=tip), self.assertRaises(error):
                collect(dict(original, sourceTip=tip), self.deployment, self.policy,
                        (Replay(self.a), Replay(self.b)))

    def test_single_wrapper_is_exact(self):
        self.assertEqual(self.archive({"views": [self.b]}), (self.a, self.b))
        for malformed in ({"views": []}, {"views": [None]}, {"views": [self.b, self.b]},
                          {"views": self.b}, {"views": [self.b], "extra": 1},
                          {"views": [{"views": [self.b]}]}):
            with self.assertRaises(Failure):
                self.archive(malformed)

    def test_partial_raw_responses(self):
        for branch in (self.a, self.b):
            for key in ("transactions", "receipts"):
                original = branch[key][0]
                branch[key][0] = None
                with self.assertRaises(Pending):
                    self.archive()
                with self.assertRaises(Pending):
                    Replay(branch)
                branch[key][0] = original
        for key in ("transactions", "receipts"):
            full = deepcopy(self.b)
            full[key][0] = None
            with self.assertRaises(Pending):
                self.archive({"views": [full]})
            for malformed in (False, 0, {}, "null"):
                full[key][0] = malformed
                with self.assertRaises(Failure):
                    self.archive(full)

    def test_missing_does_not_override_conflicts(self):
        full = deepcopy(self.b)
        full["receipts"][0] = None
        full["receipts"][1]["status"] = "0x0"
        with self.assertRaisesRegex(Failure, "conflicting recorded receipt"):
            self.archive(full)
        full = deepcopy(self.b)
        self.b["receipts"][0] = None
        with self.assertRaises(Pending):
            self.archive(full)
        full["receipts"][1]["logs"][0]["data"] = "0x"
        with self.assertRaisesRegex(Failure, "conflicting recorded receipt"):
            self.archive(full)
        self.a["transactions"][0]["transactionIndex"] = "0x2"
        with self.assertRaisesRegex(Failure, "block slot"):
            self.archive(full)

    def test_capture_publishes_no_partial_packet(self):
        request = self.work / "request"
        self.command("plan", HOOK, request)
        archive = shutil.copytree(HOOK, self.work / "recorded")
        direct = archive / "bridge/destination.json"
        full = archive / "merchant/views.json"
        full.write_bytes(encoded({"views": [self.b]}))
        partial = deepcopy(self.b)
        partial["receipts"][0] = None
        for name, code in (("missing", 3), ("conflicting", 2), ("duplicate", 2)):
            if name == "conflicting":
                partial["receipts"][1]["status"] = "0x0"
            elif name == "duplicate":
                partial["receipts"][1] = self.b["receipts"][1]
                partial["receipts"].append(self.b["receipts"][1])
            direct.write_bytes(encoded(partial))
            target = self.work / name
            p = subprocess.run([sys.executable, "-EBS", "-m", "integrations.rpc", "capture", request,
                                "--recorded", archive, "--bulk", "--canonical", "--out", target],
                               cwd=HERE, capture_output=True, timeout=30)
            self.assertEqual(p.returncode, code, p.stderr)
            self.assertFalse(target.exists())


if __name__ == "__main__":
    unittest.main()
