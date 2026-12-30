"""Independently reconstruct typed inputs and verify their observed fields."""

from base64 import b64encode
from copy import deepcopy
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from factory.anchors import link
from factory.crosscheck import recordings
from factory.projects import HERE, Failure, command, read_json, read_lock
from factory.readback import (
    MODELS, batchnorm, continuation, custody, groups, intent_batch, kv_decode, lifetime, mixed, mxfp4_shards,
    narrow, nested, overlap, pixels, public_transfer, qdq_axis, receipt_window, request_fork, settlement_retry,
    ties, vectored, vnni, wallet_delivery, window, workers,
)
from factory.readback.literal import literal, distinguish
from factory.readback.proof import modules
from factory.readback.runner import compare_rows, inputs, scalar_count
from factory.scorecard import additional, reports
from factory.variants import GENERATORS, PAIRS, Change


class Projections(unittest.TestCase):
    def test_literals_are_closed_data(self):
        self.assertEqual(literal({"x": [True, 1, None, ("some", 0), (None, -1, "0x00")]}),
                         '{ «x» := [true, 1, none, (.«some» 0), ⟨(-1), "0x00"⟩] }')
        for value in [(), {}, 1.0, {"a\n": 1}, ("a»",), 'a" ++ b', (None,), "{v}", "\x00", b"1"]:
            with self.subTest(value=value), self.assertRaises(ValueError):
                literal(value)

    def test_alignment_observables(self):
        self.assertIn(".length", distinguish([1], [1, 2]))
        self.assertIn(".isSome", distinguish(None, ("some", 0)))
        self.assertIn(".2", distinguish((None, 1, 1), (None, 1, 2)))
        a = {"nodes": [("some", {"x": 42})]}
        b = {"nodes": [("some", {"x": 43})]}
        self.assertEqual(distinguish(a, b), "fun v => (v.«nodes»[0]?).map (fun v1 => v1.map (fun v2 => v2.«x»))")
        for left, right in [(a, a), ([0], [False]), (a, {"more": 1})]:
            with self.assertRaises(ValueError):
                distinguish(left, right)

    def test_types_array_order_and_unique_match(self):
        rows = [{"x": [True, 0]}, {"x": [None, 0]}, {"x": [2**512 - 1, ""]}]
        compare_rows(rows, deepcopy(rows))
        self.assertEqual(scalar_count(rows), 6)
        with self.assertRaises(Failure):
            scalar_count([1.0])
        for other in [[], rows[:1], rows[::-1], [{"x": [1, 0]}, *rows[1:]],
                      [{"x": [0, True]}, *rows[1:]], [*rows[:2], {"x": [2**512 - 2, ""]}]]:
            with self.assertRaises(Failure):
                compare_rows(rows, other)
        with self.assertRaises(Failure):
            compare_rows(rows * 2, rows * 2)

    def test_full_generator_and_patch(self):
        # Include a high bit in the final word and an interior change relative to the saved bytes.
        doc = dict(profile="cpu-dropout-steplr-v1", optimizer=dict(profile="adamw-f32-v1", saved=[], loaded=[]),
                   saved=dict(rng=[]), restored=dict(rng=[[0, 255], [5055, 128]]), rng_base="00" * 5056,
                   reference=[], resumed=[])
        fields = continuation.reconstruct(continuation.project(doc))
        self.assertEqual(fields["saved"]["rng"], dict(first=0, tail=[0] * 78))
        self.assertEqual(fields["restored"]["rng"], dict(first=255, tail=[0] * 77 + [2**511]))
        for patch in [[[0, 0]], [[0, 1], [0, 2]], [[5056, 7]], [[True, 1]]]:
            with self.assertRaises(ValueError):
                continuation.project(dict(doc, restored=dict(rng=patch)))

    def test_absent_parent_is_distinct_from_zero(self):
        trace = {"frames": [{"rows": [{"parent": None}, {"parent": 0}]}]}
        before = deepcopy(trace)
        result = kv_decode.reconstruct(kv_decode.project(trace))
        self.assertEqual(result["frames"][0]["rows"], [{"parent": None}, {"parent": ("some", 0)}])
        self.assertEqual(trace, before)

    def test_overlapping_groups_keep_axis_and_step_order(self):
        event = dict(op="broadcast", dtype="int64", input=[-5], output=[-5], root=0)
        record = dict(format="gloo-overlap-v1", groups=[dict(version=1, group=[0], ranks=[
            dict(rank=0, events=[event])])], streams=[[["timeout", 0, 1, 123]]])
        fields = overlap.reconstruct(overlap.project(record))
        self.assertEqual(fields["streams"][0], [(None, ("timeout", 123), (None, 0, 1))])
        self.assertEqual(fields["groups"][0]["ranks"][0]["events"][0]["root"], ("some", 0))
        event["root"] = False
        with self.assertRaises(ValueError):
            overlap.project(record)

    def test_receipt_representation(self):
        doc = dict(chainId="0x10000000000000001", blocks=[], observed=[],
                   query=dict(fromBlock="0x0", toBlock="0x1", address="0xAA", topics=[None, ["0xBB"]]))
        fields = receipt_window.reconstruct(receipt_window.project(doc))
        self.assertEqual(fields["query"]["addresses"], ("some", ["0xaa"]))
        self.assertEqual(fields["query"]["topics"], [None, ("some", ["0xbb"])])
        self.assertEqual(fields["chainId"], 2**64 + 1)
        with self.assertRaises(ValueError):
            receipt_window.project(dict(doc, observed=[{"removed": True}]))

    def test_groups_keep_independent_counters(self):
        def run(n, **fields):
            return dict(metric=f"10 total → {n} matched", outputRows=n, **fields)

        data = dict(format="parquet-groups-v1", query=dict(atUs=0, beforeUs=1, guard="time"), kept=[1], duck=[1],
                    groups=[dict(index=1, offset=0, rows=[[0, None], [1, 0]], bounds=[0, 0], nullCount=None)],
                    leaf=run(3, rows=[[1, 0]]), filtered=run(2, ids=[1]), unpruned=run(1, ids=[1]))
        fields = groups.reconstruct(groups.project(data))
        self.assertEqual([fields[k]["matched"] for k in ("leaf", "filtered", "unpruned")], [3, 2, 1])
        self.assertEqual(fields["groups"][0]["rows"], [(None, 0, None), (None, 1, ("some", 0))])
        self.assertIsNone(fields["groups"][0]["nullCount"])

    def test_wrap_uses_target_operands(self):
        graph = ("%9 = stablehlo.select %0, %1, %arg3 : tensor<i32>\n" +
                 "\n".join(f"stablehlo.maximum %{v}, %z" for v in ("arg2", "9", "arg4", "arg5")))
        self.assertEqual(window._wrap(graph), [False, True, False, False])
        with self.assertRaises(ValueError):
            window._wrap(graph.replace("arg5", "arg4"))

    def test_packet_boundaries_and_null_slot(self):
        row = {"slots": [None, {"offset": 0}]}
        worker = dict(back=dict(input=[[1, -1]], output=[[2, 0]]), rows=[row])
        new = workers.reconstruct(dict(workers=[worker]))["workers"][0]
        self.assertEqual(new["rows"][0]["slots"], [None, ("some", {"offset": 0})])
        self.assertEqual(new["back"]["output"], [(None, 2, 0)])
        with self.assertRaises(ValueError):
            list(workers._chunks([1, 2, 3], 2))

    def test_vault_abi_keeps_selector_and_word_width(self):
        reading = dict.fromkeys(("pending ready refund maxMint ownerAssets escrowAssets receiverAssets "
                                 "escrowShares receiverShares assetSupply shareSupply").split(), "0")
        reading["locked"] = False
        call = {"from": "0x" + "00" * 20, "to": "0x" + "ff" * 20, "logs": [],
                "data": "0x00000001" + "00" * 32, "returnData": "0x00000000"}
        record = dict(mode="custody-evm", initial=reading, steps=[
            dict(action=dict(op="cancel"), success=False, after=reading, call=call)])
        out = custody.reconstruct(custody.project(record))["steps"][0]["call"]
        self.assertEqual((out["selector"], out["args"], out["output"]), (1, [0], ("revert", 0)))
        call["data"] += "00"
        with self.assertRaises(ValueError):
            custody.reconstruct(custody.project(record))


class Replays(unittest.TestCase):
    def test_published_readbacks(self):
        signed = read_json(HERE / "evidence/readback.json")
        variants = read_json(HERE / "evidence/variants.json")
        _, live = reports()
        profiles = additional(live)
        pins = {p.name: p.revision for p in read_lock()}
        self.assertEqual(set(MODELS), set(PAIRS))
        self.assertEqual(set(variants), set(GENERATORS))
        self.assertEqual(set(signed), set(MODELS))
        originals, derived, distinctions, leaves = [], [], 0, 0
        for label, item in signed.items():
            spec = PAIRS[label]
            self.assertEqual(item["record"], spec.anchor.record)
            self.assertEqual(item["project"], spec.project)
            self.assertEqual(item["revision"], pins[spec.project])
            context = list(getattr(MODELS[label], "EXTRAS", []))
            self.assertEqual(item["context"], context)
            self.assertEqual(item["equalities"], len(item["inputs"]) * (len(context) + 1))
            dependencies = ["Classical.choice", "Quot.sound", "propext"] if label == "mixed" else []
            names = {f"aligned{i}" + (f"_{j}" if j else ""): dependencies
                     for i in range(1, len(item["inputs"]) + 1) for j in range(1 + len(context))}
            self.assertEqual(item["equalityAxioms"], names)
            self.assertEqual(set(item["modules"]), {"Samples", "Alignment", "Inspect", "Readback"})
            records = item["inputs"]
            n = len(records)
            self.assertEqual([r["theorem"] for r in records], [f"aligned{i+1}" for i in range(n)])
            for field in ("projectionSHA256", "inputSHA256", "proofSHA256"):
                self.assertEqual(len({r[field] for r in records}), n)
            self.assertEqual(item["separations"], n * (n - 1) // 2)
            distinctions += item["separations"]
            leaves += sum(r["scalars"] for r in records)
            before = list(recordings(label, spec))
            primary = profiles[label]
            for (name, path, case, _), row in zip(before, records[:len(before)], strict=True):
                self.assertEqual((row["tag"], row["path"], row["exit"]), (name, path, case.emit_status))
                self.assertEqual(row["inputSHA256"], live[spec.project]["compared"][path])
                digest = (primary["proofSHA256"] if name == "FactoryReplay"
                          else primary["standalone"][name + ".lean"]["sha256"])
                self.assertEqual(row["proofSHA256"], digest)
                originals.append(row["exit"])
            for src, row in zip(variants.get(label, {}).get("variants", []), records[len(before):], strict=True):
                self.assertIsNone(row["path"])
                for field in ("inputSHA256", "tag", "exit"):
                    self.assertEqual(row[field], src[field])
                self.assertEqual(row["proofSHA256"], src["certificate"]["sha256"])
                derived.append(row["exit"])
        self.assertEqual((len(originals), sum(originals), len(derived), sum(derived)), (142, 64, 64, 32))
        self.assertEqual((distinctions, leaves), (756, 190588))
        self.assertEqual(sum(r["equalities"] for r in signed.values()), 218)

    def test_bilingual_readback_tables(self):
        data = read_json(HERE / "evidence/readback.json")
        for path in ("READBACK.md", "READBACK.zh-CN.md"):
            rows = [s for s in (HERE / "evidence" / path).read_text().splitlines() if s.startswith("| [")]
            self.assertEqual(len(rows), len(data))
            for label, proof in data.items():
                matches = [row for row in rows if row.startswith(f"| [{label}](")]
                self.assertEqual(len(matches), 1, label)
                stem = "../factory/readback/" + label.replace("-", "_")
                self.assertIn(stem + ".py)", matches[0])
                self.assertIn(stem + ".lean.in)", matches[0])
                counts = list(map(int, matches[0].split("|")[3:7]))
                inputs = proof["inputs"]
                self.assertEqual(counts, [len(inputs), proof["equalities"], proof["separations"],
                                          sum(x["scalars"] for x in inputs)])

    def test_reject_detached_sources(self):
        spec = PAIRS["groups"]
        # This check must fail before a project can be asked to issue any proof.
        with self.assertRaisesRegex(Failure, "different original sources"):
            list(inputs("groups", spec, {"x": b"{}"}, [Change("a", 0, "test", b"{}")], {}, {"sources": {}}))

    def test_cli_refuses_to_overwrite_or_verify_a_link(self):
        with TemporaryDirectory() as tmp:
            old, link = Path(tmp) / "old", Path(tmp) / "link"
            old.mkdir()
            link.symlink_to(old)
            for args in [["--out", str(old)], ["--verify", str(link)], ["--out", tmp + "/new", "unknown"],
                         ["--verify", str(old), "groups", "groups"]]:
                p = subprocess.run([sys.executable, "-m", "factory.readback", *args], cwd=HERE, capture_output=True)
                self.assertEqual(p.returncode, 2, p.stderr)
            self.assertFalse(list(old.iterdir()))
            self.assertFalse((Path(tmp) / "new").exists())

    def test_kernel_and_compiled_declaration_checks(self):
        anchor = link("", "result", "sample", "checked", "rule")
        samples = [(f"import Schema\ndef sample : Input := ⟨[{n}], true⟩\n".encode(),
                    {"words": [n], "flag": True}) for n in (0, 1)]
        code = modules("groups", anchor, samples)
        with TemporaryDirectory() as tmp:
            def build(name, text):
                path = Path(tmp) / (name + ".lean")
                path.write_text(text)
                return command(HERE, "env", "LEAN_PATH=" + tmp, "lean", "--trust=0", "--root=" + tmp,
                               "-o", str(path.with_suffix(".olean")), str(path))

            build("Schema", "structure Input where\n  words : List Nat\n  flag : Bool\n")
            build("Samples", code["Samples"])
            body = code["Alignment"]

            def inspect(src):
                build("Alignment", src)
                return build("Inspect", code["Inspect"])

            self.assertIn("LEANFACTORY_READBACK 2 1", inspect(body))
            # The kernel rejects a single changed word on the independently reconstructed side.
            with self.assertRaisesRegex(Failure, "mismatch|definitional equality"):
                build("Alignment", body.replace("«words» := [0]", "«words» := [9]"))
            with self.assertRaisesRegex(Failure, "extra axiom"):
                inspect(body.replace(" := rfl", " := Classical.choice ⟨rfl⟩", 1))
            # The next two replacements are *true* statements. Both compile.
            with self.assertRaisesRegex(Failure, "dependent reconstruction"):
                inspect(body.replace(literal(samples[0][1]), "R1.sample"))
            with self.assertRaisesRegex(Failure, "wrong separation"):
                inspect(body.replace("R1.sample ≠ R2.sample", "R2.sample ≠ R1.sample")
                        .replace("distinguish R1.sample R2.sample", "distinguish R2.sample R1.sample"))


class OtherRecordings(unittest.TestCase):
    def test_exact_finite_vectors_and_large_integers(self):
        self.assertEqual(literal(("@mat", [[("@rat", -1, 3)]])), "(Lora.matOf #v[#v[(mkRat (-1) 3)]])")
        self.assertEqual(literal(("@vec", [0])), "(Lora.vecOf #v[0])")
        self.assertEqual(literal(("@get", [None])), "(Vector.get #v[none])")
        self.assertEqual(literal(2**32000), hex(2**32000))
        self.assertEqual(literal(("@decide",)), "(of_decide_eq_true rfl)")
        for bad in [("@decide", 0), ("@get", 1), ("@rat", 1, 0), ("@rat", False, 1), ("@mat", [1])]:
            with self.assertRaises(ValueError):
                literal(bad)
        self.assertEqual(mixed.observable({"activeNames": ["a"]}, {"activeNames": ["b"]}), "fun v => v.activeNames")

    def test_strict_load_and_alias_events(self):
        opt = dict(name="SGD", learning_rate="1/8", weight_decay="1/16", momentum=0, foreach=False, fused=False)
        trace = dict(schema="lean-safetensors/tied-step-v1", optimizer=opt, strict=True, missing=[], unexpected=[])
        with self.assertRaises(ValueError):
            ties.project(dict(trace, optimizer=dict(opt, momentum=False)))
        states = {"sessions": [dict(dtype="uint16", words=[1], events=[
            ["alias", [0, 0], [1, 0]], ["copy", [1, 0], [2, 2]], ["destroy", "used_dltensor_versioned"]])]}
        events = lifetime.reconstruct(states)[0]["events"]
        self.assertEqual(events[0][2], {"id": 1, "storage": 0})
        self.assertEqual(events[1][2], {"id": 2, "storage": 2})
        self.assertEqual(events[2], ("destroy", True))

    def test_tensor_header_and_little_endian_word(self):
        def envelope(header):
            return b64encode(len(header).to_bytes(8, "little") + header + bytes([241, 0]))

        with self.assertRaisesRegex(Failure, "duplicate member"):
            mxfp4_shards._file(envelope(b'{"x":0,"x":1}'))
        data = mxfp4_shards._file(envelope(b'{"x":{"dtype":"BF16","shape":[1],"data_offsets":[0,2]}}'))
        row = mxfp4_shards._bytes(data, "x", "BF16", [1])
        self.assertEqual(row, [241, 0])
        trace = mxfp4_shards.reconstruct({"source": {"bias": row}, "shards": []})
        self.assertEqual(trace["source"]["bias"], 241)

    def test_quantized_layout_controls(self):
        for model in (narrow, vnni):
            with self.assertRaises(ValueError):
                model.project({"version": True})
        seen = {"states": [[[1, 2, 3, 4], [5, 6, 7, 8]]], "merged": [6, 8, 10, 12]}
        result = vnni.reconstruct(vnni.project(dict(version=1, seen=seen)))["seen"]
        self.assertEqual((result["states"][0]["even"]["a"], result["states"][0]["odd"]["d"]), (1, 8))
        q = {"axis": None, "steps": [2], "zeros": [0]}
        plan = dict(shape=[1], perm=[0], source=q, target=dict(q, axis=0))
        run = dict(input=[], source={}, target={})
        frame = dict(q=[], dq=[])
        for name in ("source", "target"):
            run[name] = dict.fromkeys(("reference", "ORT_DISABLE_ALL", "ORT_ENABLE_ALL"), frame)
        fields = qdq_axis.reconstruct(dict(plan=plan, probe=run, calibration=run))["plan"]
        self.assertIsNone(fields["source"]["axis"])
        self.assertEqual(fields["target"]["axis"], ("some", 0))

    def test_cumulative_average_and_fixed_zero(self):
        state = dict(num_batches_tracked=1, running_mean=1, running_var=2)
        base = dict(schema="batchnorm1d-f64-cpu-q16-v1", initial=state, frozen=state, steps=[])
        for value, encoded in [(None, None), (0, ("some", 0))]:
            x = batchnorm.reconstruct(batchnorm.project(dict(base, momentum=value)))
            self.assertEqual(x["momentum"], encoded)
            self.assertEqual(x["frozen"]["variance"], 2)

    def test_masks_and_distinct_stores(self):
        doc = dict(format="arrow-nested-v1", source={"sha256": "f" * 64}, groups=[],
                   query={"beforeUs": 2, "atUs": 1}, selected=[], owners=[], lists=[], flat=[], filtered=[])
        doc["mask"] = [dict(valid=b, offset=0, length=0, bits="") for b in (None, "")]
        view = nested.project(doc)
        self.assertEqual(nested.extra_values(view), ["f" * 64])
        self.assertEqual([m["present"] for m in nested.reconstruct(view)["masks"]],
                         [None, ("some", {"data": {"toList": []}})])
        code = ["define void @pack(%0,%1,%2,%3,%4,%5,%6,%7) {"] + [
            f"store <16 x i8> %{i}, ptr %{7-i}, align 4" for i in range(4)] + ["ret void"]
        self.assertEqual(pixels._program(code, "pack")["outputs"], [3, 2, 1, 0])
        with self.assertRaises(ValueError):
            pixels._program([*code[:-1], code[2], "ret void"], "pack")

    def test_transport_width_and_empty_buffer(self):
        row = dict(hex="010000", level=44, testId=1)
        transfer = public_transfer.project({"format": "public-transfer-v1", "source": [row], "stream": []})
        data = public_transfer.reconstruct(transfer)["source"][0]["data"]
        self.assertEqual((data["width"], data["word"]), (3, 1))
        calls = [dict(offset=0, count=1, buffers=["", "ff00"])]
        fields = vectored.project(dict(schema="vectored-v1", payload="ff", file="0001ff", writes=calls, reads=[]))
        self.assertEqual(fields["writes"][0]["buffers"], [[], [255, 0]])

    def test_wire_location_and_return_width(self):
        doc = wallet_delivery.project(dict(profile="wallet-delivery/1", probes=[
            dict(hash="0x00", result=None), dict(hash="0xff", result="0x00")]))
        self.assertEqual(doc["probes"], [dict(hash=0, result=None), dict(hash=255, result=0)])
        live = [dict(entry="0x" + "00" * 75 + "02", source=[1, 2, 3])]
        fork = dict(kind="withdrawal", common=[], replacement=[], abandoned=[], restored=dict(tip=0, head=0, tail=1, live=live))
        self.assertEqual(request_fork.project(fork)["restored"]["live"][0]["entry"], 2)
        with self.assertRaises(ValueError):
            request_fork.project(dict(fork, kind="consolidation"))

    def test_independent_request_arguments(self):
        data = "0x3c6bda31" + "".join(f"{n:064x}" for n in range(1, 7))
        doc = dict(format="interleaved-v1", rows=[dict(event="fill", call={"data": data})])
        self.assertEqual(intent_batch.project(doc)["rows"][0]["call"]["arguments"], list("123456"))
        with self.assertRaises(ValueError):
            settlement_retry.project(dict(mode="settlement", requests=[dict(order={"terms": {"extra": {"x": 1}}})]))
        self.assertEqual(settlement_retry.EXTRAS,
                         ("SettlementReplay.limits", "SettlementReplay.prior", "SettlementReplay.requests"))
