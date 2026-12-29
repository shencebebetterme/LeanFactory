"""Connect verified SFT and payment records to real CPU and local EVM observations."""
from __future__ import annotations

import argparse
from copy import deepcopy
from hashlib import sha256
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import re
import shutil
from tempfile import TemporaryDirectory

from .observed import HEAD, KINDS, ddp, expect, measurements, movements, read, word
from .projects import HERE, TOOLCHAIN, check_revision, command, read_lock

NAMES = ("lean-lora", "lean-safetensors", "lean-resharding", "lean-seq-packing",
         "lean-wallet-calls", "lean-erc7683")
TRAIN = HERE / "integrations/training/fixtures"
WALLET = HERE / "integrations/wallet/fixtures"
SHARD = "model-00001-of-00002.safetensors"


def tool(project, cli, *args):
    return json.loads(command(project, ".lake/build/bin/" + cli, *map(str, args)))


def same(actual, expected):
    dump = lambda x: json.dumps(x, sort_keys=True, allow_nan=False)
    expect(dump(actual) == dump(expected), f"expected {expected}, observed {actual}")


def training(root, tmp, folder):
    lora = root / "lean-lora"
    spec = spec_from_file_location("peft_export", lora / "scripts/export.py")
    exporter = module_from_spec(spec)
    spec.loader.exec_module(exporter)
    packing = root / "lean-seq-packing"
    sft = packing / "examples/sft/trl.json"
    order = tool(packing, "packing", "--sft", sft)
    expect(order["valid"] and order["bin_supervised"] == [4, 3, 0], "invalid SFT capture")
    observed = measurements(folder, read(sft), exporter)
    batch = packing / "examples/sft/llama-batch.json"
    window = tool(packing, "window", "--sft", batch, packing / "examples/sft/llama-window.json")
    observed["ddp"] = ddp(folder, read(batch), window, exporter)
    copies, probes = [], []
    for name in KINDS:
        path = folder / name
        manifest = path / "hf/model.safetensors.index.json"
        index = tool(root / "lean-safetensors", "safetensors-check", "--index", "--json", manifest)
        restored = tool(root / "lean-resharding", "reshard", "restore", path / "restore.json", manifest)
        expect(index["ok"] and restored["valid"] and restored["skipped"] == ["optimizer.step"] and
               index["data_bytes"] == restored["indexed_bytes"] == 280 and
               index["tensor_count"] == restored["indexed_tensors"] == 3 and
               index["shard_count"] == restored["shards"] == 2, "inconsistent checkpoint")
        copies.append(restored)
        model = exporter.normalize(path)
        same(model, exporter.normalize(path, path / "hf" / SHARD))
        case = tmp / (name + ".json")
        case.write_text(exporter.dump(model))
        verified = tool(lora, "lora", case)
        expect(verified["ok"] and verified["scale"] == "3/2", "bad adapter")
        probes.append(verified["output"])
    same(copies[0], copies[1])
    same(probes[0], probes[1])
    # Local controls to distinguish a copy failure from a bad merge.
    flipped = tmp / "flipped"
    shutil.copytree(folder / "expected", flipped)
    altered = read(flipped / "restore.json")
    altered["ranks"][1][HEAD]["bits"][0] ^= 1
    (flipped / "restore.json").write_text(json.dumps(altered))
    wrong = exporter.normalize(folder / "expected", folder / "other/hf" / SHARD)
    (tmp / "swapped.json").write_text(exporter.dump(wrong))
    return dict(**observed, packing=order, copyPerCheckpoint=copies[0], sharedProbe=probes[0])


def mutations(capture):
    """Synthetic evidence edits. Only full and short are actual Anvil executions."""
    for kind in ("argument", "amount", "owner", "log"):
        edited = deepcopy(capture)
        [tx] = edited["execution"]["transactions"]
        a, b = tx["frame"]["calls"]
        [nested] = b["calls"]
        if kind == "argument":
            nested["input"] = nested["input"][:-64] + word("999")
        elif kind == "owner":
            a["calls"], b["calls"] = b["calls"], []
            b["logs"][0]["position"] = "0x0"
        else:
            nested["logs"][0]["data"] = "0x" + word("999")
            if kind == "amount":
                t = edited["trace"]
                for row in (tx, t["evidence"]["journal"][0]):
                    row["receipt"]["logs"][1]["data"] = nested["logs"][0]["data"]
                t["polls"][-1]["response"]["result"]["receipts"][0]["logs"][1]["data"] = (
                    nested["logs"][0]["data"])
        yield kind, edited


def wallet(root, tmp, folder):
    actual = movements(folder)
    order = tool(root / "lean-erc7683", "intents", folder / "order.json")
    expect(order["accepted"] and int(order["paid"]) == actual["paid"]
           and int(order["refunded"]) == actual["refunded"], "invalid order")
    # Recreate the child certificates against these exact Anvil inputs.
    # These verifiers compare the source to their own serialization before Lean runs.
    intent, calls = root / "lean-erc7683", root / "lean-wallet-calls"
    inputs = (str(folder / "order.json"), str(tmp / "Order.lean"))
    command(intent, "python3", "scripts/verify_intent.py", "--write", *inputs)
    command(intent, "python3", "scripts/verify_intent.py", *inputs)
    for name in ("full", "short"):
        raw, proof = folder / f"{name}.json", tmp / f"{name}.lean"
        result = tool(calls, "wallet", "--evm", raw)
        command(calls, ".lake/build/bin/wallet", "--evm", "--certificate", str(proof), str(raw))
        command(calls, "python3", "scripts/verify.py", str(raw), str(proof))
        expect(result["confirmed"] and result["transactionByCall"] == [actual["transaction"]] * 2,
               "wallet did not confirm both operations")
        same(result["logOwners"], [0, 1, 1])
        actual["worlds"][name]["logOwners"] = result["logOwners"]
    for name, data in mutations(read(folder / "full.json")):
        (tmp / f"{name}.json").write_text(json.dumps(data))
    return actual


def joint(root, tmp, train, evm, tx, *, envelope=False):
    options = ["--evm-envelope"] if envelope else []
    log = command(HERE, "./scripts/implementation.sh", str(root), str(tmp), str(train), str(evm), *options)
    counts = re.findall(r"^LEANFACTORY_AUDIT 9 (\d+)$", log, re.M)
    expect(len(counts) == 1 and int(counts[0]) > 0, "missing implementation audit")
    if envelope:
        expect("REJECTED_CHANGED_RESPONSE" in log, "missing resolver response control")
        print("Rejected a one-byte change in the resolver return.")
    rows = [json.loads(line) for line in log.splitlines() if line.startswith("{")]
    same(len(rows), 12)
    training_cases = dict(zip(("expected", "other", "expectedOnOther", "otherOnExpected", "flipped",
                               "swapped"), rows[:6], strict=True))
    for key, row in training_cases.items():
        witness = None
        if key in ("expectedOnOther", "otherOnExpected"):
            pair = ["-17/32", "19/32"]
            if key == "otherOnExpected":
                pair.reverse()
            witness = dict(row=0, column=2, input=["0", "0", "1", "0"], expected=pair[0], observed=pair[1])
        same(row, dict(accepted=key in KINDS, bind=witness is None, witness=witness,
                       merge=key != "swapped", restore=key != "flipped", packing=True))
    wallet_cases = dict(zip(("full", "short", "argument", "amount", "owner", "log"),
                            rows[6:], strict=True))
    for key, row in wallet_cases.items():
        same(row, dict(accepted=key == "full", confirmed=key != "log", call_match=1,
                       effect_match=1 if key == "full" else None, transaction=tx if key == "full" else None))
    return dict(modules=9, theorems=int(counts[0])), training_cases, wallet_cases


def digests(train, evm):
    return {key + "/" + file.relative_to(base).as_posix(): sha256(file.read_bytes()).hexdigest()
            for key, base in (("training", train), ("wallet", evm))
            for file in sorted(base.rglob("*")) if file.is_file()}


def replay(root, train, evm, *, envelope=False):
    with TemporaryDirectory() as path:
        tmp = Path(path)
        cpu = training(root, tmp, train)
        local = wallet(root, tmp, evm)
        audit, cpu["cases"], local["cases"] = joint(root, tmp, train, evm, local["transaction"],
                                                     envelope=envelope)
    return dict(audit=audit, training=cpu, wallet=local, sha256=digests(train, evm))


def generate(root: Path, train: Path = TRAIN, evm: Path = WALLET, *, envelope=False) -> dict:
    root = root.resolve()
    pins = {p.name: p for p in read_lock()}
    for name in NAMES:
        check_revision(root / name, pins[name])
        command(root / name, "lake", "build")
    report = replay(root, train.resolve(), evm.resolve(), envelope=envelope)
    for name in NAMES:
        check_revision(root / name, pins[name])
    return dict(toolchain=TOOLCHAIN, revisions={n: pins[n].revision for n in NAMES}, **report)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--root", type=Path, default=HERE.parent)
    cli.add_argument("--training", type=Path, default=TRAIN, help="CPU capture directory")
    cli.add_argument("--wallet", type=Path, default=WALLET, help="Anvil capture directory")
    cli.add_argument("--evm-envelope", action="store_true",
                     help="also test that a changed return value fails the kernel proof")
    cli.add_argument("--out", type=Path, required=True, help="fresh report path")
    opts = cli.parse_args()
    if opts.out.exists():
        cli.error("choose a fresh report path")
    result = generate(opts.root, opts.training, opts.wallet, envelope=opts.evm_envelope)
    with opts.out.open("x") as dest:
        print(json.dumps(result, indent=2, sort_keys=True, allow_nan=False), file=dest)
    print("Verified both joint proofs, six training cases and six wallet cases.")
