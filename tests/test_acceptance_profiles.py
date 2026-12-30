"""Approval and evidence boundaries for native, field-ID and joint observations."""
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory
import unittest

from factory.acceptance.plan import Bundle, Input, canonical, intent, snapshot
from factory.acceptance.protocol import encoded, sha
from factory.acceptance.runner import implementation, module_for
from factory.acceptance.trees import inventory, read_document
from factory.projects import Failure
from integrations.corroborate.demo import stage as observers
from integrations.corroborate.run import cases
from integrations.iceberg.flink import mixed
from integrations.iceberg.run import load_case
from integrations.replicas.demo import stage
from integrations.replicas.policy import missing_key, order
from integrations.replicas.run import selection


class Profiles(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)

    def identify(self, source, family):
        task = Input("test", family, source)
        frozen = snapshot(Bundle([task]), None)
        return module_for(task, source), sha(intent(frozen)), sha(canonical([frozen[0][0]]))

    def test_runtime_owner(self):
        (self.root / "scheduler").mkdir()
        owner = self.root / "scheduler/vllm.json"
        owner.write_bytes(b"{}")
        mod, pin, seal = self.identify(self.root, "rollout")
        self.assertEqual(mod, "integrations.engine.run")
        (self.root / "cold.json").write_bytes(b"{}")
        _, pin2, seal2 = self.identify(self.root, "rollout")
        self.assertEqual(pin, pin2)
        self.assertNotEqual(seal, seal2)
        owner.write_bytes(b"{}\n")
        self.assertNotEqual(pin, self.identify(self.root, "rollout")[1])
        (self.root / "release.json").write_bytes(b"{}")
        with self.assertRaises(Failure):
            self.identify(self.root, "rollout")

    def test_required_flink_reader_cannot_be_replaced_by_successful_spark(self):
        data = self.root / "required"
        mixed.stage(data)
        _, approval, seal = self.identify(data, "iceberg")
        doc = read_document(data / "batch.json")
        self.assertEqual(len(doc["checks"]), 5)
        item = doc["checks"][-1]
        self.assertEqual(item["id"], "flink-mixed")
        self.assertEqual(load_case(item, data).missing, "not-exported")
        target = data / item["id"]
        (target / "pending.json").unlink()
        source = data / doc["checks"][0]["id"] / "candidate.json"
        (target / "candidate.json").write_bytes(source.read_bytes())
        with self.assertRaisesRegex(ValueError, "candidate reader mismatch"):
            load_case(item, data)
        _, updated, changed_seal = self.identify(data, "iceberg")
        self.assertEqual(approval, updated)
        self.assertNotEqual(seal, changed_seal)

        # Removing the pending item and retaining four successful observations changes the order.
        doc["checks"].pop()
        shutil.rmtree(target)
        (data / "batch.json").write_bytes(encoded(doc))
        self.assertNotEqual(approval, self.identify(data, "iceberg")[1])

    def test_column_owner_and_code(self):
        req = self.root / "evolution.json"
        req.write_bytes(b"{}")
        mod, pin, _ = self.identify(self.root, "iceberg")
        self.assertEqual(mod, "integrations.iceberg.columns")
        req.write_bytes(b"{}\n")
        self.assertNotEqual(pin, self.identify(self.root, "iceberg")[1])
        (self.root / "batch.json").write_bytes(b"{}")
        with self.assertRaises(Failure):
            self.identify(self.root, "iceberg")
        ids = implementation(iter([mod]))
        for name in ("run.py", "formats.py", "columns.py", "pack.py", "Batch.lean", "approval.py",
                     "evolution/Mapping.lean", "evolution/proof.py"):
            self.assertIn("integrations/iceberg/" + name, ids)
        self.assertNotIn("integrations/iceberg/evolution/source.py", ids)

    def test_provider_orders(self):
        for mode in ("agree", "fork", "iris"):
            folder = self.root / mode
            folder.mkdir()
            observers(folder, mode)
        mod, pin, seal = self.identify(self.root / "agree", "credit")
        self.assertEqual(mod, "integrations.corroborate.run")
        _, fork_pin, fork_seal = self.identify(self.root / "fork", "credit")
        self.assertEqual(pin, fork_pin)
        self.assertNotEqual(seal, fork_seal)
        folder = self.root / "iris"
        raw = intent(snapshot(Bundle([Input("paired", "credit", folder)]), None))
        for name in ("nodes.json", "primary/iris/orders.json", "primary/iris/registration.json",
                     "primary/merchant/policy.json"):
            self.assertIn(name.encode(), raw)
        self.assertNotIn(b"deployment.json", raw)
        nodes = folder / "nodes.json"
        names = read_document(nodes)
        names["peer"] = names["primary"].upper()
        nodes.write_bytes(encoded(names))
        with self.assertRaises(Failure):
            cases(folder)
        ids = implementation([mod])
        self.assertIn("integrations/corroborate/Agreement.lean", ids)
        self.assertIn("integrations/credit/Binding.lean", ids)

    def test_replica_selection(self):
        folder = self.root / "pair"
        stage("matched", folder)
        mod, pin, seal = self.identify(folder, "rollout")
        self.assertEqual(mod, "integrations.replicas.run")
        ids = implementation([mod])
        for src in ("engine/Engine.lean", "replicas/Replicas.lean", "fleet/Fleet.lean",
                    "vllm/Prefix.lean", "serving/Serving.lean"):
            self.assertIn("integrations/" + src, ids)
        spec = order(read_document(folder / "replicas.json"))
        self.assertEqual(len(snapshot(selection(folder, inventory(folder), spec), None)), 2)
        rogue = folder / "runs/tp2/replicas.json"
        rogue.write_bytes(b"{}")
        with self.assertRaises(Failure):
            selection(folder, inventory(folder), spec)
        rogue.unlink()
        fleet = folder / "runs/tp2/fleet.json"
        fleet.write_bytes(fleet.read_bytes() + b"\n")
        with self.assertRaises(Failure):
            selection(folder, inventory(folder), spec)
        _, new_pin, new_seal = self.identify(folder, "rollout")
        self.assertEqual(pin, new_pin)
        self.assertNotEqual(seal, new_seal)
        for profiles in (["native"], ["native", "NATIVE"], ["native", "tp2", "TP2"], ["native", "../a"]):
            with self.assertRaises(Failure):
                order(dict(spec, profiles=profiles))
        with self.assertRaises(Failure):
            order(dict(spec, layers=True))

    def test_first_missing_release(self):
        model = "local/experiment"
        spec = dict(model=model, layers=2, versions=[1, 2], profiles=["native", "tp"])
        ids = [dict(model=model, layer=i, version=v) for v in [1, 2] for i in range(2)]
        report = dict(cases=[dict(id=n, status="accepted", identities=ids.copy()) for n in spec["profiles"]])
        self.assertIsNone(missing_key(spec, report))
        report["cases"][1]["identities"].pop()
        self.assertEqual(missing_key(spec, report), dict(kind="coverage", backend=1, profile="tp",
                                                        index=3, expected=ids[-1], observed=None))
        report["cases"].reverse()
        with self.assertRaises(Failure):
            missing_key(spec, report)
