"""Cheap consistency checks. scripts/reproduce.sh replays the external projects."""
from __future__ import annotations

import json
import unittest

from factory.catalog import catalog
from factory.handoff import PROJECTS, row_value
from factory.projects import Failure, HERE, TOOLCHAIN, read_lock
from factory.render import render


def read(name: str):
    return json.loads((HERE / name).read_text())


class Records(unittest.TestCase):
    def test_report_is_pinned_and_complete(self):
        coverage = read("evidence/coverage.json")
        self.assertEqual(coverage["toolchain"], TOOLCHAIN)
        self.assertFalse(coverage["working_tree"])
        self.assertEqual(coverage["errors"], {})
        self.assertEqual([(p["name"], p["revision"]) for p in coverage["projects"]],
                         [(p.name, p.revision) for p in read_lock()])
        for p in coverage["projects"]:
            self.assertFalse(p["dirty"])
            self.assertGreater(p["modules"], 0)
            self.assertGreater(p["theorems"], 0)

    def test_scores_and_experts(self):
        report = read("evidence/handoff.json")
        pins = {p.name:p.revision for p in read_lock()}
        self.assertEqual(report["revisions"], {name:pins[name] for name in PROJECTS})
        inputs = read("examples/inputs.json")["x"]
        weights = read("examples/router.json")["sites"][0]["weights"]
        values = report["experts"]["responses_x32"]
        self.assertEqual(report["changed"], [1, 2])
        self.assertTrue(report["stale_dispatch_rejected"])
        hidden = report["unobserved"]
        self.assertTrue(hidden["dispatch_valid"])
        self.assertFalse(hidden["table_matches"])
        self.assertNotEqual(hidden["expert"], report["rows"][hidden["token"]]["reference_expert"])
        self.assertEqual(hidden["delta"], 1)
        self.assertEqual([r["input"] for r in report["rows"]], inputs)
        for i, (x, row) in enumerate(zip(inputs, report["rows"], strict=True)):
            wide, paired = [], []
            for w in zip(*weights, strict=True):
                dots = [a*b for a,b in zip(x, w, strict=True)]
                wide.append(sum(dots))
                paired.append(sum(max(-32768, min(32767, u+v))
                                  for u,v in zip(dots[::2], dots[1::2], strict=True)))
            self.assertEqual(wide, row["wide"])
            self.assertEqual(wide, row["fixed"])
            self.assertEqual(paired, row["paired"])
            ref, actual = wide.index(max(wide)), paired.index(max(paired))
            self.assertEqual(ref, row["reference_expert"])
            self.assertEqual(actual, row["paired_expert"])
            self.assertEqual(ref != actual, i in report["changed"])
            self.assertEqual(row["outputs_x32"], [values[ref], values[actual], values[ref]])

    def test_exact_probe(self):
        # First two lanes −125, −124. Packed byte 0xb2 gives +1 and −1.5,
        # and the BF16 bias below is +0.25. Scale 127 means no rescaling.
        self.assertEqual(row_value(bytes([0xb2]+[0]*15), [127], b"\x80\x3e"), 1960)
        self.assertEqual(row_value(bytes([0x88]*16), [126], b"\x80\xbf"), -32)
        for n, scale, bias in [(15,127,0), (16,255,0), (16,127,0x7f80)]:
            with self.assertRaises(Failure):
                row_value(bytes(n), [scale], bias.to_bytes(2,"little"))

    def test_catalog_matches_audit(self):
        self.assertEqual((HERE / "PROJECTS.md").read_text(), catalog())

    def test_page_matches_lean_and_example(self):
        self.assertEqual((HERE / "index.html").read_text(), render())


if __name__ == "__main__":
    unittest.main()
