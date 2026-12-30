"""An offline reader packages checked bytes without trusting commands in a run."""
import base64
from contextlib import redirect_stderr, redirect_stdout
from io import BytesIO, StringIO
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile

from factory.bundle import RECORDS, archive, checked, collect, forwarding_assets, main, modules, render, sha, verify_zip, write
from factory.projects import HERE, Failure
from factory.pair_cases import PAIRS
from factory.observations import OBSERVATIONS
from factory.scorecard import additional, reports


class Bundle(unittest.TestCase):
    def test_pinned_modules(self):
        main, live = reports()
        paths = [(name, "primary", row) for name, row in main.items()]
        paths += [(row["project"], label, row) for label, row in additional(live).items()]
        self.assertEqual(len(paths), 53 + len(PAIRS))
        count = 0
        for name, label, evidence in paths:
            expected = dict(modules(name, label, evidence))
            self.assertEqual(expected["FactoryControl.lean"], evidence["control"]["sha256"])
            self.assertNotEqual(expected["Audit.lean"], expected["ControlAudit.lean"])
            if evidence.get("rejection"):
                self.assertEqual(expected["Rejected.lean"], sha(evidence["rejection"]["source"].encode()))
            if label in PAIRS:
                related = evidence["pair"].get("related")
                n = len(related["items"]) if related else 0
                self.assertEqual(len(expected), 11 + n + 2 * bool(n))
                if related:
                    self.assertEqual(expected["FactoryRelated.lean"], related["audit"]["sha256"])
                    self.assertNotEqual(expected["RelatedAudit.lean"], expected["ContrastAudit.lean"])
                    for x in related["items"]:
                        self.assertEqual(expected[x["proof"]], x["proofSHA256"])
                for key, i in [("Compact", 4), ("Reordered", 8)]:
                    row = evidence["pair"]["encodings"]["replays"][i]
                    self.assertEqual(expected[key + ".lean"], row["proofSHA256"])
                self.assertEqual(expected["Refused.lean"], evidence["pair"]["fault"]["proofSHA256"])
                self.assertEqual(expected["FactoryContrast.lean"], evidence["pair"]["contrast"]["sha256"])
                self.assertEqual(expected["Peer.lean"], evidence["pair"]["proofSHA256"])
                self.assertEqual(expected["Formatted.lean"], evidence["inputs"][0]["alternateProofSHA256"])
            count += len(expected)
        self.assertEqual(count, 219 + 11 * len(PAIRS) + len(OBSERVATIONS) +
                         2 * len({k for k, path in OBSERVATIONS}))

    def test_symlinks_and_mismatches(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            sub = root / "set"
            sub.mkdir()
            file = sub / "Proof.lean"
            blob = b"example : True := True.intro\n"
            file.write_bytes(blob)
            (root / "file").symlink_to(file)
            (root / "directory").symlink_to(sub, target_is_directory=True)
            self.assertEqual(checked(root, "set/Proof.lean", sha(blob)), blob)
            for path in ["directory/Proof.lean", "file", "missing", str(file), "set/../set/Proof.lean"]:
                with self.subTest(path=path), self.assertRaises(Failure):
                    checked(root, path, sha(blob))
            file.write_bytes(blob[:-1])
            with self.assertRaisesRegex(Failure, "bytes differ"):
                checked(root, "set/Proof.lean", sha(blob))

    def test_changed_report_cannot_supply_instructions(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.assertEqual(len(RECORDS), 14)
            for record in RECORDS:
                name = record + ".json"
                raw = (HERE / "evidence" / name).read_bytes()
                (root / name).write_bytes(raw + b" ")
                with self.subTest(name=name), self.assertRaisesRegex(Failure, "bytes differ"):
                    collect(root, root, "a" * 40)
                (root / name).write_bytes(raw)

    def test_forwarding_rejects_changed_or_extra_evidence(self):
        report = json.loads((HERE / "evidence/credit.json").read_text())
        files = {}
        manifest = forwarding_assets(report, files)
        self.assertEqual(set(files), set(manifest["files"].values()) | set(manifest["proofs"].values()))
        extra = report["forwarding"]
        extra["proofs"]["unrelated"] = "stale proof"
        with self.assertRaisesRegex(Failure, "incomplete merchant evidence"):
            forwarding_assets(report, {})
        del extra["proofs"]["unrelated"]
        extra["proofs"]["MerchantForward"] += " "
        with self.assertRaisesRegex(Failure, "changed joint certificate"):
            forwarding_assets(report, {})
        extra["files"]["forward.json"] = "0" * 64
        with self.assertRaisesRegex(Failure, "bytes differ"):
            forwarding_assets(report, {})

    def test_inert_html(self):
        term = "</script><script>window.unwanted = true</script>"
        key = "proofs/a/FactoryReplay.lean"
        raw = bytes(range(256))
        html = render("b" * 40, [dict(zh=term)], {key: raw}).decode()
        self.assertNotIn(term, html)
        data = json.loads(html.split('id="data">')[1].split("</script>")[0])
        self.assertEqual(data["entries"][0]["zh"], term)
        self.assertEqual(base64.b64decode(data["files"][key]["data"]), raw)

    def test_compare_received_archive(self):
        files = {"proofs/Note.lean": b"example : True := trivial\n", "index.html": b"original"}
        authentic = archive(files)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            path = root / "received.zip"
            path.write_bytes(authentic)
            self.assertTrue(verify_zip(path, files))
            link = root / "link"
            link.symlink_to(path)
            for invalid in (root, link, root / "missing"):
                with self.subTest(path=invalid), self.assertRaisesRegex(Failure, "regular archive"):
                    verify_zip(invalid, files)
            for bad in (authentic[:-1], authentic + b"\x00", b"X" + authentic[1:],
                        archive({**files, "index.html": b"modified"}), b""):
                path.write_bytes(bad)
                # Even a consistent sidecar from the sender is irrelevant.
                (root / "received.zip.sha256").write_text(f"{sha(bad)}  received.zip\n")
                self.assertFalse(verify_zip(path, files))
                self.assertEqual(path.read_bytes(), bad)

    def test_zip_statuses(self):
        with tempfile.TemporaryDirectory() as tmp, redirect_stderr(StringIO()), redirect_stdout(StringIO()):
            root = Path(tmp)
            (root / ".git").mkdir()
            candidate = root / "reader.zip"
            args = ["--run", tmp, "--verify", str(candidate)]
            payload = {"index.html": b"local"}
            with patch("factory.bundle.HERE", root), patch("factory.bundle.collect", return_value=payload), \
                    patch("factory.bundle.command", side_effect=["", "a" * 40] * 3):
                self.assertEqual(main(args), 2)
                candidate.write_bytes(archive(payload))
                self.assertEqual(main(args), 0)
                candidate.write_bytes(archive({"index.html": b"other"}))
                self.assertEqual(main(args), 1)
                with self.assertRaises(SystemExit) as result:
                    main(args + ["--out", str(root / "unused")])
                self.assertEqual(result.exception.code, 2)

    def test_reproducible_archive_and_fresh_output(self):
        payload = {"inputs/example.json": b"{}\n", "index.html": b"html"}
        raw = archive(payload)
        self.assertEqual(archive(dict(reversed(list(payload.items())))), raw)
        for path in ("../file", "/path", "a/./file", "dir\\file"):
            with self.subTest(path=path), self.assertRaises(Failure):
                archive({path: b"test"})
        with ZipFile(BytesIO(raw)) as zf:
            self.assertIsNone(zf.testzip())
            for path, blob in payload.items():
                self.assertEqual(zf.read("lean-proofs/" + path), blob)
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "result"
            write(out, payload)
            with self.assertRaises(FileExistsError):
                write(out, {})
            self.assertEqual((out / "lean-proofs.zip").read_bytes(), raw)
            self.assertEqual((out / "lean-proofs.zip.sha256").read_text(), sha(raw) + "  lean-proofs.zip\n")
