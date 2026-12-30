"""Check reissuance selection and input bindings without a sibling checkout."""

from copy import deepcopy
from dataclasses import replace
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from factory.certificates import CASES, sha
from factory.derivations import sources
from factory.profiles import PAIRS, PROFILES
from factory.projects import Failure
from factory.recompute.sources import compact


class Issuers(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = sources.bindings()

    def test_selection(self):
        paired = [row for ref in self.catalog.readback.values() for row in ref["inputs"] if row["exit"] == 0]
        self.assertEqual((len(self.catalog.primary), len(PROFILES.keys() - PAIRS.keys()), len(paired)),
                         (37, 16, 110))

    def test_metadata_links(self):
        changed = deepcopy(self.catalog.readback)
        changed["nested"]["context"] = []
        with patch.object(sources, "evidence", return_value=changed):
            with self.assertRaisesRegex(Failure, "nested"):
                sources.bindings()
        variants = deepcopy(self.catalog.variants)
        first = next(v for v in variants["workers"]["variants"] if not v["exit"])
        first["certificate"]["dependencyChecked"] = 1
        with patch.object(sources, "read_json", return_value=variants):
            with self.assertRaisesRegex(Failure, "workers"):
                sources.bindings()

    def test_policy_and_verification_are_independent(self):
        profile = PROFILES["viem-blocked"]
        path, = profile.case.files
        proof, raw = b"fresh proof", b"input"
        report = dict(inputs=[dict(path=path, sha256=sha(raw))], proofSHA256=sha(proof))
        calls = []

        def command(folder, argv, status):
            calls.append(status)
            if "--certificate" in argv:
                Path(argv[argv.index("--certificate") + 1]).write_bytes(proof)
            return b""

        with TemporaryDirectory() as tmp, patch("factory.paired.invoke", return_value=raw), \
                patch("factory.certificates.invoke", side_effect=command):
            folder = Path(tmp)
            (folder / path).parent.mkdir(parents=True)
            (folder / path).write_bytes(raw)
            result = sources._direct(folder, folder, "viem-blocked", profile.case, profile.anchor, report)
        self.assertEqual(calls, [1, 0])
        self.assertEqual((result.issued, result.verified, result.source), (1, 0, proof))
        self.assertEqual(result.inputs, {path: sha(raw)})

    def test_input_order_and_digest_before_issue(self):
        name = "lean-erc-vaults"
        case = CASES[name]
        rows = [dict(path=p, sha256=sha(p.encode())) for p in case.files]
        with patch.object(sources, "bound_file", side_effect=lambda _, p: p.encode()), \
                patch.object(sources, "issue") as cli:
            for inputs in (rows[::-1], [dict(rows[0], sha256="0" * 64), *rows[1:]]):
                with self.assertRaisesRegex(Failure, "input files or order"):
                    sources._direct(Path(name), Path("."), name, case, sources.ANCHORS[name],
                                    dict(inputs=inputs))
            cli.assert_not_called()

    def test_changed_proof_and_input(self):
        name = "lean-reorg"
        case = CASES[name]
        path, = case.files
        report = dict(inputs=[dict(path=path, sha256=sha(b"raw"))], proof=dict(sha256=sha(b"ok"), bytes=2))
        with TemporaryDirectory() as tmp, patch("factory.paired.invoke", return_value=b"raw"):
            folder = Path(tmp)
            (folder / path).parent.mkdir(parents=True)
            (folder / path).write_bytes(b"raw")
            proof = folder / "trial.lean"
            proof.write_bytes(b"no")
            with patch.object(sources, "issue", return_value=proof):
                with self.assertRaisesRegex(Failure, "different certificate"):
                    sources._direct(folder, folder, name, case, sources.ANCHORS[name], report)

            def changed(*args):
                (folder / path).write_bytes(b"modified")
                proof.write_bytes(b"ok")
                return proof

            with patch.object(sources, "issue", side_effect=changed):
                with self.assertRaisesRegex(Failure, "changed input"):
                    sources._direct(folder, folder, name, case, sources.ANCHORS[name], report)

    def test_pair_keeps_numbers_and_binds_even_skipped_rows(self):
        # The VNNI projection retains all fields except the fixed version marker.
        views = [dict(n=i) for i in range(3)]
        ref = dict(inputs=[], projectionsSHA256=sha((json.dumps(views, indent=2) + "\n").encode()))
        cases = []
        rows = [("FactoryReplay", 0, "one.json"), ("Refused", 1, "bad.json"), ("changed", 0, None)]
        for i, (tag, code, path) in enumerate(rows, 1):
            view = views[i - 1]
            raw = compact(dict(version=1, **view))
            digest = sha(b"proof" + raw)
            ref["inputs"].append(dict(tag=tag, path=path, exit=code, theorem=f"aligned{i}",
                                      proofSHA256=digest, inputSHA256=sha(raw),
                                      projectionSHA256=sha(compact(view)), scalars=1))
            cases.append((tag, raw, code, digest, path))
        catalog = replace(self.catalog, readback={"vnni": ref})

        def run(rows, prefix=b"proof"):
            def emit(folder, work, spec, raw, name, status):
                return raw, spec.case, prefix + raw

            with TemporaryDirectory() as tmp, patch.object(sources, "source_cases", return_value=rows), \
                    patch.object(sources, "emit", side_effect=emit):
                return list(sources._paired(Path("lean-quant-audit"), Path(tmp) / "vnni", "vnni", catalog))

        results = run(cases)
        self.assertEqual([r.key for r in results], ["vnni/R1", "vnni/R3"])
        self.assertEqual([r.inputs for r in results],
                         [{"one.json": sha(cases[0][1])}, {"changed": sha(cases[2][1])}])
        tag, raw, code, digest, path = cases[1]
        for altered in ((tag, raw + b" ", code, digest, path), (tag, raw, True, digest, path),
                        (tag, raw, code, "0" * 64, path), (tag, raw, code, digest, None)):
            with self.assertRaises(Failure):
                run([cases[0], altered, cases[2]])
        with self.assertRaises(Failure):
            run(cases[:-1])
        with self.assertRaisesRegex(Failure, "different certificate"):
            run(cases, b"stale")
