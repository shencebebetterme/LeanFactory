import itertools
from pathlib import Path
import random
import tempfile
import unittest

from factory.acceptance import CODES, FIELDS
from factory.acceptance.protocol import Requirement, evaluate, fact, observe
from factory.acceptance.proof import prove, source
from factory.projects import Failure


A = "1" * 64
B = "2" * 64
C = "3" * 64
RELEASE = dict(model="demo/llama", layer=0, version=7, weightsSHA256=A)
TABLE = dict(table="sales", snapshot=21, querySHA256=A, rowsSHA256=B)
MINT = dict(sourceDomain=0, nonce="0x" + A, chainId=11, transactionHash="0x" + B, logIndex=0)
ONE = {"rollout": RELEASE, "iceberg": TABLE, "credit": MINT}
FILES = {"Test.lean": {"bytes": 10}}


def result(kind, status="accepted", row=None):
    return {"schema": 1, "direction": kind, "status": status, "details": {},
            "summary": "one row", "proofs": ["Test.lean"],
            FIELDS[kind]: [] if status != "accepted" else [row or ONE[kind]]}


def record(name, kind, status="accepted", row=None):
    return observe(Requirement(name, kind, C), result(kind, status, row), CODES[status], FILES)


def decide(rows):
    return evaluate([row.req for row in rows], rows)


class Protocol(unittest.TestCase):
    def test_consistency(self):
        for family, field in [("rollout", "weightsSHA256"), ("iceberg", "rowsSHA256")]:
            first = record("a", family)
            self.assertEqual(decide([first, record("b", family)]), ("accepted", []))
            b = {**ONE[family], field: C}
            status, conflicts = decide([first, record("b", family, row=b)])
            self.assertEqual((status, conflicts[0]["kind"]), ("refuted", family))
            key = "version" if family == "rollout" else "snapshot"
            b[key] += 1
            self.assertEqual(decide([first, record("b", family, row=b)]), ("accepted", []))

    def test_duplicate_credit_keys(self):
        a = record("a", "credit")
        for extra, conflict in [({}, ["nonce", "transfer"]), ({"nonce": "0x" + C}, ["transfer"]),
                                ({"transactionHash": "0x" + C}, ["nonce"]),
                                ({"logIndex": 1}, ["nonce"]), ({"chainId": 2}, ["nonce"]),
                                ({"sourceDomain": 8, "logIndex": 2}, [])]:
            b = record("b", "credit", row={**MINT, **extra})
            status, findings = decide([a, record("s", "iceberg"), b])
            self.assertEqual([r["kind"] for r in findings], conflict)
            self.assertEqual(status, "refuted" if conflict else "accepted")

    def test_report_shape(self):
        req = Requirement("a", "rollout", C)
        for changes in [{"status": "refuted"}, {"direction": "credit"}, {"schema": True}, {"credits": []},
                        {"summary": ""}, {"proofs": []}, {"proofs": ["../Test.lean"]},
                        {"proofs": ["Test.lean"] * 2}, {"releases": []}, {"details": None}]:
            with self.assertRaises(Failure):
                observe(req, {**result(req.family), **changes}, 0, FILES)
        for row, drop in [(RELEASE, dict(layer=True)), (TABLE, dict(rowsSHA256="a")), (MINT, dict(chainId=0)),
                          (MINT, dict(sourceDomain=2**32)), (MINT, dict(logIndex=-1)),
                          (MINT, dict(transactionHash=A)), (RELEASE, {"unknown": A})]:
            family = next(k for k in ONE if ONE[k] is row)
            with self.assertRaises(Failure):
                fact(family, {**row, **drop})

    def test_review_order_and_missing(self):
        records = [record("a", "rollout"), record("b", "iceberg", "pending"), record("c", "credit", "refuted")]
        self.assertEqual(decide(records[:2]), ("pending", []))
        self.assertEqual(decide(records), ("refuted", []))
        plan = [o.req for o in records]
        for changed in (records[:2], records[::-1], records * 2):
            with self.assertRaises(Failure):
                evaluate(plan, changed)
        for rows in ([], records * 2):
            with self.assertRaises(Failure):
                decide(rows)

    def test_random_windows(self):
        rng = random.Random(306)
        for _ in range(200):
            rows = [record(f"c{i}", "rollout", row={**RELEASE, "version": rng.randrange(20),
                           "weightsSHA256": rng.choice([A, B])}) for i in range(rng.randrange(1, 20))]
            conflict = any(a.facts[0].fields[2] == b.facts[0].fields[2] and
                           a.facts[0].fields[3] != b.facts[0].fields[3] for a, b in itertools.combinations(rows, 2))
            self.assertEqual(decide(rows)[0], "refuted" if conflict else "accepted")

    def test_kernel(self):
        complete = [record(k, k) for k in ONE]
        missing = [record("hold", "iceberg", "pending")]
        extra = [record("reuse", "credit"), record("drift", "rollout", row={**RELEASE, "weightsSHA256": C}),
                 record("fork", "iceberg", row={**TABLE, "rowsSHA256": C})]
        for group in [complete, complete + missing, complete + extra + missing, [record("miss", "credit", "refuted")]]:
            state, conflicts = decide(group)
            body = source([r.req for r in group], group, state, conflicts)
            with tempfile.TemporaryDirectory() as tmp:
                self.assertTrue(prove(Path(tmp) / "proof", body)["leanchecker"])
            self.assertNotIn("demo/llama", body)
