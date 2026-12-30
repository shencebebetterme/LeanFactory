import json
import unittest

from factory.acceptance.protocol import encoded, sha
from factory.projects import Failure, HERE
from integrations.fleet.order import make
from integrations.fleet.policy import literal, plan


MANIFEST = "9e349b97b79e7b78c2ade7674474eff6773113dfa4f5774a73ab78691a50555f"
SCHEDULE = (HERE / "integrations/fleet/requests.jsonl").read_text()


class Order(unittest.TestCase):
    def test_approved_canary(self):
        order = make("demo/llama-cpu", MANIFEST, SCHEDULE)
        self.assertEqual(sha(encoded(order)), "cc8dbcae15aaf22cc0d7f881a7c6a65715b12b240eb5a01284d7bc6cb74dd491")
        self.assertIn("[1, 2, 3, 4, 6]", literal(order))
        self.assertNotIn("demo/llama-cpu", literal(order))

    def test_coverage(self):
        row = json.loads(SCHEDULE.splitlines()[1])
        for field, value in (("tokens", []), ("tokens", [0] * 257), ("tokens", [1, 2, 3, 4, False]),
                             ("request", True), ("total", 1), ("past", 5), ("version", -1)):
            with self.subTest(field=field), self.assertRaises(Failure):
                make("m", MANIFEST, json.dumps({**row, field: value}))
        for text in ("", SCHEDULE * 17, SCHEDULE + "\n", '{"request":1,"request":2}'):
            with self.assertRaises(Failure):
                make("m", MANIFEST, text)

    def test_length_only_orders_are_rejected(self):
        order = make("m", MANIFEST, SCHEDULE)
        order["requests"][-1].pop("tokens")
        with self.assertRaises(Failure):
            plan(order)
        with self.assertRaises(Failure):
            make("m\n", MANIFEST, SCHEDULE)
