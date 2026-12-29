"""Reconcile an EIP-5792 trace with the paid delivery in a specific ERC-7683 profile."""
from __future__ import annotations

import argparse
from copy import deepcopy
import json
from pathlib import Path
import re
import tempfile

from .projects import HERE, TOOLCHAIN, Failure, check_revision, command, read_lock

NAMES = ("lean-wallet-calls", "lean-erc7683")


def batch(trace: dict) -> dict:
    return trace["send"]["request"]["params"][0]


def variants(trace: dict):
    """Each case supplies an independent expectation for the two readers and the join."""
    yield "delivery", trace, "filled", True, True, [1], 1
    for key in ("implicit-zero", "uppercase", "different-receipt", "same-receipt-twice",
                "different-receipts-twice", "sender", "chain", "target", "native-value",
                "missing-data", "pending", "reversed-receipts"):
        t = deepcopy(trace)
        b = batch(t)
        calls = b["calls"]
        delivery = calls[1]
        hits, selected, confirmed = [], None, True
        if key == "implicit-zero":
            del delivery["value"]
            hits, selected = [1], 1
        elif key == "uppercase":
            delivery["data"] = "0x" + delivery["data"][2:].upper()
            hits, selected = [1], 1
        elif key == "different-receipt":
            calls[1], calls[2] = calls[2], calls[1]
            hits, selected = [2], 2
        elif key == "same-receipt-twice":
            calls[0] = delivery
            hits = [0, 1]
        elif key == "different-receipts-twice":
            calls[2] = delivery
            hits = [1, 2]
        elif key == "sender":
            b["from"] = "0x" + "ef" * 20
            t["capabilities"]["request"]["params"][0] = b["from"]
        elif key == "chain":
            b["chainId"] = "0x1"
            t["capabilities"]["request"]["params"][1] = ["0x1"]
            ads = t["capabilities"]["response"]["result"]
            ads["0x1"] = ads.pop("0xa")
            for pair in t["polls"]:
                pair["response"]["result"]["chainId"] = "0x1"
        elif key == "target":
            delivery["to"] = "0x" + "aa" * 20
        elif key == "native-value":
            delivery["value"] = "0x1"
        elif key == "missing-data":
            del delivery["data"]
        elif key == "pending":
            t["polls"].pop()
            confirmed, hits = False, [1]
        elif key == "reversed-receipts":
            t["polls"][-1]["response"]["result"]["receipts"].reverse()
            confirmed, hits = False, [1]
        yield key, t, "filled", confirmed, True, hits, selected

    for order, ok, hits in (("wrong-recipient", False, [1]), ("double-refund", False, []),
                            ("expired", True, []), ("aborted", True, [])):
        yield order, trace, order, True, ok, hits, None

    original = bytes.fromhex(batch(trace)["calls"][1]["data"][2:])
    if len(original) != 132:
        raise Failure("expected the four-word delivery call")
    for i in range(len(original)):
        t = deepcopy(trace)
        edited = bytearray(original)
        edited[i] ^= 1
        batch(t)["calls"][1]["data"] = "0x" + edited.hex()
        yield f"byte-{i}", t, "filled", True, True, [], None


def generate(root: Path) -> dict:
    root = root.resolve()
    pins = {p.name: p for p in read_lock()}
    for name in NAMES:
        check_revision(root / name, pins[name])
        command(root / name, "lake", "build")
    trace = json.loads((HERE / "examples/delivery-wallet.json").read_text())
    journal = trace["evidence"]["journal"]
    hashes = {i: row["receipt"]["transactionHash"] for row in journal for i in row["callIndices"]}
    expected = {}
    with tempfile.TemporaryDirectory() as tmp:
        args = []
        for key, t, order, confirmed, accepted, hits, index in variants(trace):
            wallet = Path(tmp) / f"{key}.json"
            wallet.write_text(json.dumps(t))
            args.extend([str(wallet), str(root / "lean-erc7683/examples" / f"{order}.json")])
            expected[key] = dict(confirmed=confirmed, accepted=accepted, candidates=hits,
                                 match=None if index is None else dict(call=index, hash=hashes[index]))
        log = command(HERE, "./scripts/settlement.sh", str(root), *args)
    for name in NAMES:
        check_revision(root / name, pins[name])
    audit = re.findall(r"^LEANFACTORY_AUDIT 1 (\d+)$", log, re.M)
    if len(audit) != 1 or int(audit[0]) <= 0:
        raise Failure("missing settlement audit")
    rows = [json.loads(line) for line in log.splitlines() if line.startswith("{")]
    if len(rows) != len(expected):
        raise Failure("wrong number of settlement results")
    for (key, target), observed in zip(expected.items(), rows, strict=True):
        if json.dumps(target, sort_keys=True) != json.dumps(observed, sort_keys=True):
            raise Failure(f"{key}: expected {target}, got {observed}")
    compact = {k: v for k, v in zip(expected, rows, strict=True) if not k.startswith("byte-")}
    return dict(toolchain=TOOLCHAIN, revisions={n: pins[n].revision for n in NAMES},
                audit=dict(modules=1, theorems=int(audit[0])), cases=compact,
                rejectedCalldataMutations=len(rows) - len(compact))


def observations() -> dict:
    """Check saved results against the click-through examples before publishing."""
    result = json.loads((HERE / "evidence/settlement.json").read_text())
    pins = {p.name: p.revision for p in read_lock()}
    if (result["revisions"] != {name: pins[name] for name in NAMES} or result["toolchain"] != TOOLCHAIN
            or result["audit"]["modules"] != 1 or result["audit"]["theorems"] <= 0
            or result["rejectedCalldataMutations"] != 132):
        raise Failure("stale settlement evidence")
    trace = json.loads((HERE / "examples/delivery-wallet.json").read_text())
    hashes = {i: row["receipt"]["transactionHash"] for row in trace["evidence"]["journal"]
              for i in row["callIndices"]}
    cases = {}
    for key, _, _, confirmed, accepted, hits, index in variants(trace):
        if key.startswith("byte-"):
            break
        cases[key] = dict(confirmed=confirmed, accepted=accepted, candidates=hits,
                          match=None if index is None else dict(call=index, hash=hashes[index]))
    if json.dumps(cases, sort_keys=True) != json.dumps(result["cases"], sort_keys=True):
        raise Failure("unexpected settlement examples")
    return {key: result["cases"][key] for key in cases}


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--root", type=Path, default=HERE.parent)
    cli.add_argument("--out", type=Path, required=True, help="fresh report path")
    opts = cli.parse_args()
    if opts.out.exists():
        cli.error("choose a fresh report path")
    report = generate(opts.root)
    with opts.out.open("x") as dest:
        print(json.dumps(report, indent=2, sort_keys=True), file=dest)
    print(f"Checked {len(report['cases'])} record pairs and rejected "
          f"{report['rejectedCalldataMutations']} single-byte changes.")
