"""Check the compiled proof, its public statement and the published trace."""

from collections import Counter
from contextlib import redirect_stderr
from copy import deepcopy
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from factory.anchors import Anchor
from factory.certificates import audit_source, dependency_check, derivation
from factory.derivations import runner
from factory.derivations.__main__ import main
from factory.projects import HERE, Failure, command, read_json, read_lock


class CompiledPaths(unittest.TestCase):
    def test_compiled_paths(self):
        fixtures = HERE / "tests/derivations"
        with TemporaryDirectory() as tmp:
            env = ("env", "LEAN_PATH=" + tmp)
            flags = ("lean", "--trust=0", "--root=" + tmp, "-DwarningAsError=true")
            for module in ("Rule", "FactoryReplay"):
                source = Path(tmp) / (module + ".lean")
                source.write_bytes((fixtures / source.name).read_bytes())
                command(HERE, *env, *flags, "-o", str(source.with_suffix(".olean")), str(source))
                command(HERE, *env, "leanchecker", module)

            def check(anchor):
                script = Path(tmp) / "Audit.lean"
                script.write_text(audit_source("FactoryReplay", dependency_check(anchor)))
                log = command(HERE, *env, *flags, str(script))
                self.assertIn("LEANFACTORY_DEPENDENCY Rule\n", log)
                return derivation(log.encode())

            def simple(name, witness="accepted"):
                return Anchor(name, "sample", witness, "sound")

            # Every proof above checks in the kernel, including each negative control.
            for name in ("iteDead", "diteDead", "pairIgnored", "pairSelect", "feedDropped",
                         "feedInsidePair", "natZero", "wrongTarget", "wrongInput", "wrongPremise"):
                with self.subTest(name=name), self.assertRaisesRegex(Failure, "Unreviewed proof form"):
                    check(simple(name, "hiddenWitness" if name == "wrongPremise" else "accepted"))
            for name in ("pairLive", "feedLive"):
                with self.subTest(name=name):
                    self.assertEqual(check(simple(name)), dict(form="application", rulePath="/@2",
                                                              witnessPaths=["/sound[2:2]"]))
            route = check(Anchor("balanced", "observed", "matchesTotal", "Totals.reconcile"))
            self.assertEqual(route["form"], "rewrite")
            self.assertEqual(route["rulePath"], "/Eq.mpr[4:4]/@4")
            with self.assertRaisesRegex(Failure, "Unreviewed proof form"):
                check(Anchor("wrongTotal", "observed", "matchesTotal", "Totals.reconcile"))

    def test_markers(self):
        prefix = b"LEANFACTORY_DERIVATION "
        marker = prefix + b'["application","/@2",["/sound[2:2]"]]\n'
        self.assertEqual(derivation(marker)["rulePath"], "/@2")
        for log in (b"", marker * 2, prefix + b"[", prefix + b"null",
                    marker.replace(b"application", b"typo"), marker.replace(b"/@2", b"/@0"),
                    marker.replace(b'application"', b'application",null'),
                    marker.replace(b'"/sound[2:2]"', b"false"), marker.replace(b'"/sound[2:2]"', b""),
                    marker.replace(b'"/@2"', b"123")):
            with self.subTest(log=log), self.assertRaises(Failure):
                derivation(log)


class PublishedPaths(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = read_json(HERE / "evidence/derivations.json")
        cls.catalog = runner.bindings()
        cls.lock = {p.name: p for p in read_lock()}

    def test_coverage(self):
        groups = runner.selection(self.catalog)
        self.assertEqual(groups.keys(), self.lock.keys())
        self.assertEqual(set(self.data), {k for keys in groups.values() for k in keys})
        self.assertEqual(len(self.data), 123)
        self.assertEqual(sum(len(r["inputs"]) for r in self.data.values()), 138)
        forms = Counter(r["form"] for r in self.data.values())
        self.assertEqual(forms, dict(application=110, conjunct=4, equivalence=1, projection=1,
                                     membership=1, existential=1, decomposition=2, rewrite=3))
        for name, keys in groups.items():
            for key in keys:
                r = self.data[key]
                self.assertEqual((r["project"], r["revision"]), (name, self.lock[name].revision))
                self.assertIs(r["leanchecker"], True)
                self.assertGreater(r["theorems"], 0)
                self.assertEqual((r["issued"], r["verified"]), (int(key == "viem-blocked"), 0))
                label, _, number = key.partition("/")
                if number:
                    ref = self.catalog.readback[label]["inputs"][int(number[1:]) - 1]
                    self.assertEqual(ref["exit"], 0)
                    self.assertEqual(r["proofSHA256"], ref["proofSHA256"])
                    self.assertEqual(r["inputs"], [dict(location=ref["path"] or ref["tag"],
                                                        sha256=ref["inputSHA256"])])
                else:
                    ref = (self.catalog.primary[name] if key == name else self.catalog.profiles[key])
                    proof = ref["proof"]["sha256"] if key == name else ref["proofSHA256"]
                    self.assertEqual(r["proofSHA256"], proof)
                    self.assertEqual(r["inputs"], [dict(location=row["path"], sha256=row["sha256"])
                                                   for row in ref["inputs"]])
                report = self.catalog.primary[name] if key == name else self.catalog.profiles[label]
                for field in ("rule", "witness", "record", "result"):
                    self.assertEqual(r[field], report["dependency"][field])

    def test_status_and_baseline(self):
        catalog = deepcopy(self.catalog)
        rows = catalog.readback["workers"]["inputs"]
        for code in (False, 0.0, 1, 2):
            rows[0]["exit"] = code
            with self.subTest(code=code), self.assertRaises(Failure):
                runner.selection(catalog)
        del rows[2:]
        rows[0]["exit"] = 0
        with self.assertRaises(Failure):
            runner.selection(catalog)

    def test_check_fails_closed(self):
        name = "lean-reorg"
        keys = runner.selection(self.catalog)[name]
        original = {k: self.data[k] for k in keys}
        with patch.object(runner, "bindings", return_value=self.catalog), \
                patch.object(runner, "one", return_value=original):
            for change in (lambda d: d.pop("lean-seq-packing"),
                           lambda d: d[name].update(verified=False),
                           lambda d: d[name].update(proofSHA256="0" * 64),
                           lambda d: d[name].update(rulePath="/@999"),
                           lambda d: d[name]["inputs"][0].update(sha256="0" * 64),
                           lambda d: d[name].update(witnessPaths=[])):
                report = deepcopy(self.data)
                change(report)
                with self.subTest(line=change.__code__.co_firstlineno), \
                        patch.object(runner, "read_json", return_value=report), self.assertRaises(Failure):
                    runner.run(HERE, [self.lock[name]], 1, True)

    def test_cli(self):
        with TemporaryDirectory() as tmp, redirect_stderr(StringIO()):
            out = str(Path(tmp) / "routes.json")
            project = "lean-reorg"
            for args in (["--jobs", "0"], [project, project], ["unknown"]):
                with self.assertRaises(SystemExit) as err:
                    main(args)
                self.assertEqual(err.exception.code, 2)
            with patch("factory.derivations.__main__.run", side_effect=Failure("bad proof")):
                self.assertEqual(main(["--out", out, project]), 1)
                self.assertFalse(Path(out).exists())
            with patch("factory.derivations.__main__.run", return_value=self.data):
                self.assertEqual(main(["--out", out]), 0)
                with self.assertRaises(SystemExit) as err:
                    main(["--out", out])
                self.assertEqual(err.exception.code, 2)
                self.assertEqual(read_json(Path(out)), self.data)
