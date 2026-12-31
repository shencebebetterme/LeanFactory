"""Keep the public directory, runnable cases and locked proof links in sync."""
from __future__ import annotations

import json
from dataclasses import replace
from fractions import Fraction
from pathlib import Path
import shlex
import sys
import tempfile
import unittest
from unittest.mock import patch

from factory.catalog import cards, case_for, first_replay, outputs
from factory.gallery import gallery, verify_inputs
from factory.guide import COUNTERS, ENTRIES, INTEGRATIONS, ROUTES, TOPICS, select, validate_entries
from factory.pair_cases import PAIRS
from factory.projects import HERE, Failure, command, read_lock
from factory.tour import format_demo, proof_line, record, run_example


class Directory(unittest.TestCase):
    def test_generated_content(self):
        for name, text in outputs().items():
            with self.subTest(document=name):
                self.assertEqual((HERE / name).read_text(), text)
        listings = cards()
        for p in read_lock():
            row = listings[p.name]
            for key in ("url", "zhUrl", "proofUrl", "exampleUrl"):
                self.assertTrue(row[key].startswith(p.url + "/"))
                self.assertIn("/" + p.revision, row[key])
            self.assertRegex(row["proofUrl"], r"\.lean#L[1-9]\d*$")
            cert = row["certificate"]
            self.assertRegex(cert["proofUrl"], r"\.lean#L[1-9]\d*$")
            for url in [cert["proofUrl"], *(i["url"] for i in cert["inputs"])]:
                self.assertTrue(url.startswith(f"{p.url}/blob/{p.revision}/"))
            self.assertIn(cert["fault"]["edit"], (HERE / "PROJECTS.md").read_text())
            for lang in ("README.md", "README.zh-CN.md"):
                doc = (HERE / lang).read_text()
                self.assertEqual(doc.count(f"(PROJECTS.md#{p.name})"), 1)
                shown = row.get("integration", row)
                self.assertEqual(doc.count(f"({shown['proofUrl']})"), 1)
                if "integration" in row:
                    self.assertIn("/" + p.revision, shown["exampleUrl"])
                    self.assertIn("/" + p.revision, shown["counter"]["url"])
                    self.assertRegex(shown["proofUrl"], r"\.lean#L[1-9]\d*$")

    def test_featured_rows_bind_the_rejection_and_its_own_scope(self):
        listings = cards()
        for lang in ("en", "zh"):
            suffix = ".zh-CN" if lang == "zh" else ""
            doc = (HERE / f"README{suffix}.md").read_text()
            for label, spec in PAIRS.items():
                with self.subTest(label=label, lang=lang):
                    row = listings[spec.project]
                    line, = (line for line in doc.splitlines() if f"(PROJECTS.md#{spec.project})" in line)
                    self.assertIn(f"/blob/{row['revision']}/{spec.bad})", line)
                    self.assertIn(f"(evidence/PREMISES{suffix}.md#{label})", line)
                    self.assertIn(getattr(spec, lang), line.replace("**<br>", "" if suffix else " "))
            self.assertIn("certify lean-parquet --profile groups", doc)
            self.assertIn("| 1, 3, 5 | 11 | 3, 9, 10, 16 |", doc)
            self.assertIn("| 3, 4, 5 | 11 | 9, 10, 16 |", doc)

    def test_reordered_or_changed_featured_recordings_require_review(self):
        item = cards()["lean-parquet"]
        case = case_for(item)
        case["inputs"][1], case["inputs"][2] = case["inputs"][2], case["inputs"][1]
        with self.assertRaisesRegex(Failure, "unexpected comparison inputs"):
            case_for(item)
        case["pair"]["observations"][-1]["lost"] = []
        with self.assertRaisesRegex(Failure, "midnight example"):
            first_replay(case, False)

    def test_first_command_at_each_run_link_replays_the_featured_profile(self):
        manual = (HERE / "PROJECTS.md").read_text()
        for label, spec in PAIRS.items():
            with self.subTest(project=spec.project):
                section = manual.split(f"### {spec.project}\n", 1)[1].split("\n### ", 1)[0]
                intro, commands, _ = section.split("```", 2)
                self.assertIn(f"/{spec.bad})", intro)
                self.assertIn(f"(evidence/PREMISES.md#{label})", intro)
                self.assertIn(f"(evidence/PREMISES.zh-CN.md#{label})", intro)
                self.assertEqual(commands.replace("\\\n  ", "").splitlines(), [
                    "sh",
                    f"python3 factory.py --root ../one-checkout clone {spec.project} --https",
                    f"python3 factory.py --root ../one-checkout certify {spec.project} --profile {label}",
                ])

    def test_publications_link_the_same_papers_to_pinned_libraries(self):
        papers = {
            "2612.12386v1": ("lean-microscaling",),
            "2612.12388v1": ("lean-quantization", "lean-quant-audit"),
            "2612.12390v1": ("lean-moe-routing",),
            "2612.12391v1": ("lean-ml-kem-ntt",),
            "2612.12392v1": ("lean-parquet", "lean-apache-arrow"),
            "2612.12393v1": ("lean-stablehlo",),
        }
        rows = cards()
        for file, heading, key in (("README.md", "Publications", "url"),
                                   ("README.zh-CN.md", "论文", "zhUrl")):
            doc = (HERE / file).read_text()
            self.assertIn(f"[{heading}](#{heading.lower()})", doc)
            section = doc.split(f"## {heading}\n", 1)[1].split("<!-- end generated directory -->", 1)[0]
            links = [line for line in section.splitlines() if "https://hexagonmath.org/" in line]
            self.assertEqual(len(links), len(papers))
            for identifier, names in papers.items():
                with self.subTest(file=file, paper=identifier):
                    line, = (s for s in links if f"(https://hexagonmath.org/{identifier})" in s)
                    self.assertEqual(line.count("https://github.com/"), len(names))
                    for name in names:
                        self.assertIn(f"[{name}]({rows[name][key]})", line)

    def test_routes_and_topics(self):
        pins = read_lock()
        validate_entries(pins)
        for key, route in ROUTES.items():
            self.assertEqual([p.name for p in select(pins, [key])], list(route.projects))
        for key in TOPICS:
            self.assertEqual({p.name for p in select(pins, [key])},
                             {n for n, e in ENTRIES.items() if e.topic == key})
        mix = select(pins, ["finetune", "training", "lean-seq-packing", "extended", "new"])
        self.assertEqual(len(mix),len(set(mix)))
        self.assertTrue(set(select(pins, ["new", "extended"])) <= set(mix))
        self.assertLessEqual({p.name for p in select(pins, ["new", "extended"])}, set(COUNTERS))
        with self.assertRaisesRegex(Failure, "unknown selection"):
            select(pins, ["finetune", "missing-repository"])
        with self.assertRaisesRegex(Failure, "same repositories"):
            validate_entries(pins[:-1])

    def test_integration_checks_cover_both_commands(self):
        pins = read_lock()
        key = "lean-resharding"
        entry, bad = INTEGRATIONS[key]
        for pair in [(replace(entry, topic="web3"), bad), (replace(entry, proof="../x.lean"), bad),
                     (entry, replace(bad, command="check examples/../wrong.json")),
                     (entry, replace(bad, signal=""))]:
            with self.subTest(pair=pair), patch.dict(INTEGRATIONS, {key: pair}), self.assertRaises(Failure):
                validate_entries(pins)

    def test_demo_keeps_output_with_its_command(self):
        project = next(p for p in read_lock() if p.name == "lean-resharding")
        main = ENTRIES[project.name]
        entry, bad = INTEGRATIONS[project.name]
        result = record(project, main, 11, 22)
        outputs = ["first output", "x" * 1000 + entry.signal]
        shown = format_demo(result, outputs, show_output=True)
        positions = [shown.index(value) for value in
                     [main.command, "first output", entry.command, entry.signal, bad.command]]
        self.assertEqual(positions, sorted(positions))
        self.assertNotIn("x" * 801, shown)
        self.assertNotIn("first output", format_demo(result, outputs, show_output=False))

    def test_damage_to_evidence_is_rejected(self):
        row = read_lock()[0]
        with self.assertRaisesRegex(Failure, "invalid proof line"):
            record(row, ENTRIES[row.name], 0)
        original = Path.read_text
        for field, value in [("line", -2), ("theorem", "absent"), ("revision", "a"*40),
                             ("exit", 255), ("counterexample", {})]:
            def edited(path, *args, **kwargs):
                text = original(path, *args, **kwargs)
                if path.name == "examples.json":
                    doc = json.loads(text)
                    doc["projects"][0][field] = value
                    return json.dumps(doc)
                return text
            with self.subTest(field=field), patch.object(Path, "read_text", edited):
                with self.assertRaises(Failure):
                    cards()

    def test_duplicate_theorem_and_missing_example(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            command(folder, "git", "init", "-q")
            (folder/"lakefile.toml").write_text('name = "tiny"\n[[lean_lib]]\nname = "Tiny"\n')
            proof = folder/"Tiny.lean"
            proof.write_text("namespace One\ntheorem chosen : True := trivial\nend One\n")
            (folder/"input.json").write_text("{}")
            command(folder,"git","add","Tiny.lean","input.json")
            e = replace(ENTRIES["lean-seq-packing"], proof="Tiny.lean", theorem="chosen", example="input.json")
            self.assertEqual(proof_line(folder,e),2)
            proof.write_text(proof.read_text()+"theorem chosen : True := trivial\n")
            with self.assertRaisesRegex(Failure,"expected one declaration"):
                proof_line(folder,e)
            (folder/"input.json").unlink()
            with self.assertRaisesRegex(Failure,"missing file"):
                proof_line(folder,e)

    def test_wrong_failure_is_not_a_success(self):
        def case(text, status):
            cmd = shlex.join([sys.executable, "-c", f"print({text!r})\nraise SystemExit({status})"])
            return replace(COUNTERS["lean-wallet-calls"], command=cmd, signal="serial_fallback")
        self.assertEqual(run_example(HERE, case("serial_fallback",1)), "serial_fallback")
        for text, code in [("file missing",1),("serial_fallback",0),("serial_fallback",2)]:
            with self.assertRaises(Failure):
                run_example(HERE, case(text,code))


class Illustrations(unittest.TestCase):
    def test_named_positions(self):
        tables = gallery()
        self.assertEqual(tables["calls"], [5,5,6])
        self.assertEqual(tables["attention"], [[q//7,q%2] for q in range(14)])
        self.assertEqual(tables["quantized"], [[round(x/2),(x+1)//2] for x in range(-128,128)])
        self.assertEqual(sum(a != b for a,b in tables["quantized"]),64)
        self.assertEqual(tables["samples"], [[11,12,13],[21],[31,32]])
        events = [(p,row[:p+1],row[p+1] if p+1 < len(row) else -100)
                  for row in tables["samples"] for p in range(len(row))]
        self.assertEqual([(e["position"],e["prefix"],e["target"]) for e in tables["training"]], events)

    def test_project_separately_and_after_a_bad_read(self):
        tables = gallery()
        case = tables["conv1d"]
        dot = lambda xs, ys: sum(Fraction(x)*Fraction(y) for x,y in zip(xs,ys,strict=True))
        scale = Fraction(case["lora_alpha"])/case["r"]
        self.assertEqual(scale,Fraction(case["claimed_scale"]))
        observed = []
        for event in tables["training"]:
            x = [2,-1,event["position"]]
            base = list(zip(*case["base"]))
            down = [dot(row,x) for row in case["lora_A"]]
            separate = [dot(w,x)+scale*dot(b,down)+Fraction(z)
                        for w,b,z in zip(base,case["lora_B"],case["bias"],strict=True)]
            merged = list(zip(*case["claimed_merged"]))
            self.assertEqual(separate, [dot(w,x)+Fraction(z) for w,z in zip(merged,case["bias"],strict=True)])
            shifted = dot([merged[0][k] for k in (0,1,1)],x)+Fraction(case["bias"][0])
            self.assertEqual(separate[0], Fraction(event["good"]))
            self.assertEqual(shifted, Fraction(event["shifted"]))
            if event["target"] != -100:
                observed.append(shifted != separate[0])
        self.assertEqual(observed, [False, True, False])

    def test_mismatched_input_record(self):
        with tempfile.TemporaryDirectory() as tmp:
            f = Path(tmp)/"lean-lora/examples/conv1d/case.json"
            f.parent.mkdir(parents=True)
            f.write_text(json.dumps(dict(gallery()["conv1d"],schema="lean-lora/v1",fan_in_fan_out=False)))
            with self.assertRaisesRegex(Failure,"PEFT projection"):
                verify_inputs(Path(tmp),gallery())


if __name__ == "__main__":
    unittest.main()
