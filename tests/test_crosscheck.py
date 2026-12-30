"""Keep the optional matrix strict on refusals, source equivalence and CLI failures."""
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from factory.certificates import sha
from factory.crosscheck import check_body, check_distinct_bodies, escape_key, matrix, recordings
from factory.json_forms import encodings
from factory.pair_cases import PAIRS
from factory.projects import HERE, Failure, equal_json, parse_json, read_json


class CrosscheckTests(unittest.TestCase):
    def test_escaped_key_is_a_duplicate_after_decoding(self):
        raw = b'  {"a\\"b": [true, {"x":1.0}], "same":"a\\"b", "flag":true}'
        variant, duplicate = escape_key(raw)
        self.assertIn(b'\r\n\t"\\u0061\\"b"', variant)
        self.assertIn(b'"same": "a\\"b"', variant)
        self.assertTrue(equal_json(json.loads(raw), parse_json(variant, "test")))
        self.assertTrue(equal_json(json.loads(raw), json.loads(duplicate)))
        # A type error on the first occurrence must not preempt duplicate detection.
        pairs = json.loads(duplicate, object_pairs_hook=list)
        self.assertEqual(pairs[0], pairs[1])
        with self.assertRaisesRegex(Failure, "duplicate"):
            parse_json(duplicate, "reject")
        for invalid in (b"[]", b"{}", b'{"":1}', b'{"a":0,"a":0}'):
            with self.assertRaises(Failure):
                escape_key(invalid)

    def test_body_comparison_rejects_stale_proofs_and_edited_results(self):
        a, b = b'{"v":1}', b'{ "v":1}'
        first = b"-- " + sha(a).encode() + b"\nexample : True := trivial\n"
        second = first.replace(sha(a).encode(), sha(b).encode())
        check_body(first, a, second, b)
        for before, after in ((first, first), (first, second+b"\n"), (first*2, second*2),
                              (first, second.replace(b"True", b"False")), (b"absent", b"absent")):
            with self.assertRaises(Failure):
                check_body(before, a, after, b)

    def test_scope(self):
        total = width = cells = good = bodies = 0
        for key, spec in PAIRS.items():
            group = list(recordings(key, spec))
            self.assertEqual(len({p for _, p, _, _ in group}), len(group))
            self.assertTrue(all(c.files == (p,) and c.emit_status == c.verify_status for _, p, c, _ in group))
            total += len(group)
            bodies += len(group) * (len(group) - 1)
            good += sum(c.verify_status == 0 for _, _, c, _ in group)
            width += 2 * len(group) + 3
            cells += (2 * len(group) + 3) ** 2
        self.assertEqual((total, good, width, cells), (142, 78, 395, 4557))
        self.assertEqual(bodies, 488)

    def test_distinct_body_with_a_matching_digest(self):
        case = PAIRS["vnni"].case
        a, b = b"first", b"second"

        def code(raw, body):
            return b"-- input " + sha(raw).encode() + b"\n" + body

        base = {"A": (a, case, code(a, b"statement A")), "B": (b, case, code(b, b"statement B"))}
        with TemporaryDirectory() as tmp:
            def check(folder, argv, status, diagnostic):
                record = Path(argv[-3]).read_bytes()
                sample = Path(argv[-1]).read_bytes()
                self.assertIn(record, (a, b))
                self.assertEqual(sample, code(record, b"statement B" if record == a else b"statement A"))
                self.assertEqual((status, diagnostic), (2, "certificate mismatch"))
            with patch("factory.crosscheck.invoke", side_effect=check) as proc:
                result = check_distinct_bodies(Path("."), Path(tmp), base)
                self.assertEqual(proc.call_count, 2)
                self.assertEqual(result[0]["probeSHA256"], sha(code(a, b"statement B")))
                self.assertEqual(result[1]["probeSHA256"], sha(code(b, b"statement A")))
            with patch("factory.crosscheck.invoke", side_effect=Failure("unexpected success")):
                with self.assertRaisesRegex(Failure, "A with body for B"):
                    check_distinct_bodies(Path("."), Path(tmp), base)
            base["B"] = (b, case, code(b, b"statement A"))
            with self.assertRaisesRegex(Failure, "same proof body"):
                check_distinct_bodies(Path("."), Path(tmp), base)

    def test_all_pairs_including_cross_refusals(self):
        # Exercise the real ordering, digest matching and full input/proof grid
        # with a tiny issuer. The project-specific binaries run in crosscheck.
        label = "vnni"
        spec = PAIRS[label]
        samples, observations, codes = {}, {}, {}

        def proof(data):
            return b"-- " + sha(data).encode() + b"\n" + str(json.loads(data)["v"]).encode()

        def add(name, data, status, fields):
            observations[data] = status, fields
            codes[name + ".lean"] = {"sha256": sha(proof(data))}

        for i, (name, path, case, fields) in enumerate(recordings(label, spec)):
            raw = json.dumps(dict(v=i, w=0)).encode()
            samples[path] = raw
            add(name, raw, case.verify_status, fields)
            observations[escape_key(raw)[0]] = case.verify_status, fields
        original = samples[spec.first]
        for kind, data in {"Formatted": original + b"\n", **encodings(original)}.items():
            add(kind, data, 0, spec.expect)
        compared = {p: sha(data) for p, data in samples.items()}
        profile = dict(proofSHA256=codes.pop("FactoryReplay.lean")["sha256"], standalone=codes, dependency={})

        def issue(folder, case, files, scratch):
            scratch.mkdir()
            target = scratch / "Proof.lean"
            target.write_bytes(proof(files[0].read_bytes()))
            return target

        def verify(folder, args, status, signal=""):
            data = Path(args[-3]).read_bytes()
            if data not in observations:
                self.assertEqual(status, 2)
                self.assertEqual(signal, "duplicate")
                if "--verify" in args:
                    self.assertEqual(Path(args[-1]).read_bytes(), proof(data))
                return b""
            expected, fields = observations[data]
            correct = Path(args[-1]).read_bytes() == proof(data)
            self.assertEqual(status, expected if correct else 2)
            self.assertEqual(signal, "" if correct else "certificate mismatch")
            return json.dumps(fields).encode()

        def run():
            with TemporaryDirectory() as tmp:
                return matrix(Path("."), Path(tmp), label, spec, profile, compared)

        with (patch("factory.crosscheck.bound_file", side_effect=lambda _, path: samples[path]),
              patch("factory.crosscheck.issue", side_effect=issue),
              patch("factory.crosscheck.audit_one", return_value={}) as audit,
              patch("factory.crosscheck.invoke", side_effect=verify),
              patch("factory.paired.invoke", side_effect=verify)):
            result = run()
            self.assertEqual([len(call.args) for call in audit.call_args_list], [6, 6, 4, 4, 4])
            self.assertEqual(len(result["duplicateKeys"]), 5)
            self.assertEqual(len(result["bodyChecks"]), 20)
            for original, probe in result["duplicateKeys"].items():
                self.assertEqual(probe["diagnostic"], "duplicate")
                number = [tag for tag, _, _, _ in recordings(label, spec)].index(original)
                expected = b"-- " + probe["sha256"].encode() + b"\n" + str(number).encode()
                self.assertEqual(probe["probeSHA256"], sha(expected))
            grid = result["exitsByInputAndProof"]
            self.assertEqual(len(grid), 13)
            for i, row in enumerate(grid):
                self.assertEqual(row[i], int(4 <= i < 10))
                self.assertEqual(row.count(2), 12)
            codes["Peer.lean"]["sha256"] = "0" * 64
            with self.assertRaisesRegex(Failure, "fresh Peer"):
                run()
            compared[spec.first] = "0" * 64
            with self.assertRaisesRegex(Failure, "capture manifest"):
                run()

    def test_cli_report_and_no_overwrite(self):
        with TemporaryDirectory() as temp:
            report = Path(temp) / "result.json"
            cmd = [sys.executable, str(HERE / "factory.py"), "--root", temp,
                   "crosscheck", "lean-collectives", "--report", str(report)]
            self.assertEqual(subprocess.run(cmd, capture_output=True).returncode, 1)
            before = report.read_bytes()
            self.assertIn("missing checkout", read_json(report)["errors"]["lean-collectives"])
            self.assertEqual(subprocess.run(cmd, capture_output=True).returncode, 2)
            self.assertEqual(report.read_bytes(), before)
            for option, code in (("lean-typo", 1), ("--bad-option", 2)):
                bad = subprocess.run([*cmd[:5], option], capture_output=True, text=True)
                self.assertEqual(bad.returncode, code)
                self.assertNotIn("Traceback", bad.stderr)
