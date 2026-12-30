"""The export replay must preserve the boundary between two billing periods."""
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from factory import exports
from factory.projects import Failure


class ExportChecks(unittest.TestCase):
    def setUp(self):
        base = dict(schema="metered", retail=2, provider=1)
        self.first = dict(**base, attempts=[dict(id=13, request=101, delivered=True)],
                          ledger=[dict(attempt=13, request=101, amount=20)], statement=[13])
        self.second = dict(**base, attempts=[dict(id=14, request=101, delivered=True)],
                           ledger=[dict(attempt=14, request=101, amount=22)], statement=[14])
        self.together = {**base, **{k: self.first[k] + self.second[k]
                                    for k in ("attempts", "statement", "ledger")}}
        self.inputs = deepcopy(dict(good=self.first, reopened=self.second, combined=self.together))
        self.observed = dict(combined=dict(conflict=dict(
            earlierAttempt=13, earlierIndex=0, laterAttempt=14, laterIndex=1, rule="retryAfterDelivery")))

    def test_crossing_is_concrete(self):
        result = exports.check_windows(self.inputs, self.observed)
        self.assertEqual(result, dict(request=101, **self.observed["combined"]["conflict"]))
        self.observed["combined"]["conflict"]["earlierIndex"] = 1
        with self.assertRaisesRegex(Failure, "cross-window"):
            exports.check_windows(self.inputs, self.observed)

    def test_lost_or_reordered_rows(self):
        for key in ("statement", "attempts", "ledger"):
            changed = deepcopy(self.inputs)
            changed["combined"][key].reverse()
            with self.assertRaisesRegex(Failure, key):
                exports.check_windows(changed, self.observed)
        self.inputs["combined"]["provider"] += 1
        with self.assertRaisesRegex(Failure, "provider"):
            exports.check_windows(self.inputs, self.observed)

    def test_no_charge_in_second_period(self):
        self.inputs["reopened"]["ledger"][0]["amount"] = 0
        with self.assertRaisesRegex(Failure, "cross-window"):
            exports.check_windows(self.inputs, self.observed)

    def test_failed_run_leaves_no_partial_result(self):
        with TemporaryDirectory() as directory:
            dest = Path(directory) / "record"
            with patch("factory.exports.replay", side_effect=Failure("unavailable")), \
                    patch("sys.stderr"):
                self.assertEqual(exports.main(["--out", str(dest)]), 1)
            self.assertFalse(dest.exists())
