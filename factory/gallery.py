"""Replay the three-project training proof and extract data for the offline directory."""
from __future__ import annotations

import argparse
from dataclasses import replace
import json
from pathlib import Path
import re

from .guide import ENTRIES
from .projects import HERE, TOOLCHAIN, Failure, check_revision, command, read_lock
from .tour import proof_line

NAMES = ("lean-resharding", "lean-seq-packing", "lean-lora", "lean-wallet-calls", "lean-quantization", "lean-stablehlo")
GQA = replace(ENTRIES["lean-stablehlo"], proof="StableHLO/GQA.lean", theorem="compatible_iff", example="tests/GQA.lean")
HALF = replace(ENTRIES["lean-quantization"], proof="Quantization/Half.lean", theorem="half_int8")


def require(ok: bool, reason: str) -> None:
    if not ok:
        raise Failure(reason)


def verify_inputs(root: Path, data: dict) -> None:
    """Bind the Lean instance to the two source fixtures independently of the UI."""
    peft = json.loads((root / "lean-lora/examples/conv1d/case.json").read_text())
    require(peft == dict(data["conv1d"], schema="lean-lora/v1"), "PEFT projection differs from the example")
    batch = json.loads((root / "lean-seq-packing/examples/transformers.json").read_text())
    trace = data["training"]
    require(batch["samples"] == data["samples"], "Transformers source samples differ")
    observed = batch["batch"]
    inputs, starts = observed["input_ids"][0], batch["trace"]["first_key"]
    require([e["position"] for e in trace] == observed["position_ids"][0], "wrong token positions")
    require([e["target"] for e in trace] == batch["trace"]["shifted_labels"], "wrong loss targets")
    require(len(trace) == len(inputs) == len(starts) and
            [e["prefix"] for e in trace] == [inputs[s:i+1] for i, s in enumerate(starts)],
            "wrong visible prefixes")
    wallet = json.loads((root / "lean-wallet-calls/examples/atomic.json").read_text())
    occurrences = [(i, int(row["transactionIndex"], 16))
                   for row in wallet["evidence"]["journal"] for i in row["callIndices"]]
    require(list(enumerate(data["calls"])) == occurrences, "wallet attribution differs from supplied journal")


def generate(root: Path) -> dict:
    root = root.resolve()
    pins = {p.name: p for p in read_lock()}
    for name in NAMES:
        check_revision(root / name, pins[name])
        command(root / name, "lake", "build")
    log = command(HERE, "./scripts/training.sh", str(root))
    for name in NAMES:
        check_revision(root / name, pins[name])
    audits = re.findall(r"^LEANFACTORY_AUDIT (\d+) (\d+)$", log, re.M)
    require(len(audits) == 1 and audits[0][0] == "2" and int(audits[0][1]) > 0, "incomplete training audit")
    data = json.loads(log.splitlines()[-1])
    verify_inputs(root, data)
    return dict(toolchain=TOOLCHAIN, revisions={n: pins[n].revision for n in NAMES},
                attention=dict(path=GQA.proof, theorem=GQA.theorem, line=proof_line(root / "lean-stablehlo", GQA)),
                rounding=dict(path=HALF.proof, theorem=HALF.theorem,
                              line=proof_line(root / "lean-quantization", HALF)),
                audit=dict(modules=int(audits[0][0]), theorems=int(audits[0][1])), tables=data)


def gallery() -> dict:
    data = json.loads((HERE / "evidence/gallery.json").read_text())
    pins = {p.name: p for p in read_lock()}
    require(data["toolchain"] == TOOLCHAIN and data["revisions"] == {n: pins[n].revision for n in NAMES},
            "stale gallery pins")
    require(data["audit"]["modules"] == 2 and data["audit"]["theorems"] > 0, "bad training audit")
    tables = dict(data["tables"])
    for key, name, entry in (("rounding", "lean-quantization", HALF), ("attention", "lean-stablehlo", GQA)):
        line = data[key]["line"]
        require(type(line) is int and line > 0 and
                data[key] == dict(path=entry.proof, theorem=entry.theorem, line=line),
                f"invalid proof for the {key} case")
        p = pins[name]
        tables[key + "Url"] = f"{p.url}/blob/{p.revision}/{entry.proof}#L{line}"
    return tables


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=HERE.parent)
    parser.add_argument("--out", type=Path, required=True, help="new report file")
    opts = parser.parse_args()
    if opts.out.exists():
        parser.error("choose a fresh output path")
    result = generate(opts.root)
    with opts.out.open("x") as dest:
        print(json.dumps(result, indent=2, sort_keys=True), file=dest)
    print("Checked training proof, PEFT projection, packed events, wallet attribution and reader tables.")
