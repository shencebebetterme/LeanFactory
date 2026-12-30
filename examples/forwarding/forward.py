"""Record or replay two CCTP-funded merchant payments using the existing child projects."""
from __future__ import annotations

import argparse
from collections import Counter
from copy import deepcopy
from hashlib import sha256
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
CCTP = "916e4856c402afbc9e358824a4958af91d1acc14"
LEDGER = "2bdce568e025b35701201ef26a9be06e42b82b1c"
TRANSFER = "0xddf252ad1be2c89b69c2b068fc378daa952ba7f163c4a11628f55a4df523b3ef"
# The application registration exists independently of the bridge receipt order.
ORDERS = (
    (4101, "0x22d491bde2303f2f43325b2108d26f1eaba1e32b", "0x" + "66" * 20),
    (4102, "0xe11ba2b4d45eaed5996cd0823791e0c93114882d", "0x" + "77" * 20),
)
DUE = 1_000_000
PYTHON = [sys.executable, "-E", "-B", "-S"]


def need(ok, message):
    if not ok:
        raise ValueError(message)


def encode(value):
    return (json.dumps(value, indent=2, allow_nan=False) + "\n").encode("utf-8")


def run(root, *cmd, data=None):
    env = dict(os.environ, LEAN_NUM_THREADS="4", GIT_OPTIONAL_LOCKS="0",
               PYTHONDONTWRITEBYTECODE="1", GIT_NO_LAZY_FETCH="1")
    return subprocess.run(cmd, input=data, cwd=root, env=env, check=True,
                          stdout=subprocess.PIPE, timeout=240).stdout


def pin(root, commit):
    current = run(root, "git", "rev-parse", "HEAD").decode("ascii").strip()
    need(current == commit, f"{root} expected {commit}, found {current}")
    # Check tracked inputs only. Use the already installed dependencies read-only.
    run(root, "git", "diff", "--no-ext-diff", "--quiet", commit, "--")


def verify(root, trace, proof):
    args = [*PYTHON, "scripts/verify.py", trace]
    issued = run(root, *args, "--write", proof)
    checked = run(root, *args, "--verify", proof)
    result = json.loads(checked)
    need(issued == checked and result["accepted"] and result["verified"], f"failed replay: {trace}")
    return result


def capture(root, temp):
    # Preserve the full upstream capture, including its independent SQLite
    # journal and all revert checks. The second process retains dst.token.
    reference = temp / "reference"
    run(root, "node", "scripts/capture.mjs", reference, "--raw")
    for name in ("good.json", "raw/good.calls.json", "raw/good.journal.json"):
        need((reference / name).read_bytes() == (root / "examples" / name).read_bytes(),
             f"upstream capture differs: {name}")
    result = json.loads(run(root, "node", "--input-type=module", data=(HERE / "forward.mjs").read_bytes()))
    calls = encode(result["bridge"])
    need(calls == (reference / "raw/good.calls.json").read_bytes(), "bridge call bytes changed")
    return calls, (reference / "raw/good.journal.json").read_bytes(), result["forward"]


def load_merchant(root):
    spec = importlib.util.spec_from_file_location("merchant", root / "scripts/merchant.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def label(text):
    # Human-readable fixture labels in hash-shaped fields, never signed or mined.
    return "0x" + ("LOCAL-CCTP-" + text).encode("ascii").ljust(32, b"\0").hex()


def snapshots(capture, bridge):
    route = bridge["route"]
    need(set(capture) == {"chainId", "token", "anchor", "opening", "calls", "closing"}, "capture fields")
    need(capture["chainId"] == route["destinationChainId"] == 31337, "chain")
    need(capture["token"] == route["mintToken"], "asset")
    need(capture["anchor"] == 101 and [r["block"] for r in bridge["receipts"]] == [101, 101], "anchor")
    expected = dict(payers=[DUE, DUE], merchants=[0, 0], fees=27, supply=2 * DUE + 27)
    need(capture["opening"] == expected, "opening balances")
    views, blocks = [], []
    for i, (call, (_, payer, merchant)) in enumerate(zip(capture["calls"], ORDERS, strict=True)):
        need(set(call) == {"number", "caller", "recipient", "amount", "before", "after", "logs"},
             "unexpected transfer fields")
        h = 102 + i
        need(call["number"] == h and call["caller"] == payer and call["recipient"] == merchant
             and call["amount"] == DUE and call["before"] == expected, "transfer inputs")
        log, = call["logs"]
        # Decode the raw ERC-20 event independently of the ethers ABI decoder.
        topics = [TRANSFER, "0x" + "00" * 12 + payer[2:], "0x" + "00" * 12 + merchant[2:]]
        need(log == dict(address=route["mintToken"], topics=topics, data=f"0x{DUE:064x}"),
             "incorrect token, emitter, sender, recipient or units")
        expected["payers"][i] -= DUE
        expected["merchants"][i] += DUE
        need(call["after"] == expected, "independent balance check failed")
        row = dict(log, txHash=label(f"CALL-{i+1}"), logIndex=0)
        blocks.append(dict(height=h, hash=label(f"BLOCK-{h}"), parent=label(f"BLOCK-{h-1}"),
                           transfers=[row]))
        views.append(dict(blocks=blocks.copy(), wallet=call["after"]["merchants"], notices=[]))
    need(capture["closing"] == expected, "unexpected trailing write")
    blocks.append(dict(height=104, hash=label("BLOCK-104"), parent=label("BLOCK-103"), transfers=[]))
    views.append(dict(blocks=blocks, wallet=capture["closing"]["merchants"], notices=[]))
    return views


def record(db, path, capture, views, swap):
    # Change order registration before initializing the database. Both runs
    # use the unmodified exact merchant lookup, trigger, refresh and readback.
    orders = [dict(id=ORDERS[1-i][0] if swap else order, payer=payer, deposit=recipient,
                   due=DUE, refundCap=0) for i, (order, payer, recipient) in enumerate(ORDERS)]
    policy = dict(chainId=capture["chainId"], token=capture["token"], confirmations=2,
                  anchorHeight=101, anchorHash=label("BLOCK-101"), orders=orders)
    db.initialize(path, orders)
    prior, frames = [], []
    for view in views:
        db.refresh(path, policy, view)
        committed = db.readback(path, orders)
        db.refresh(path, policy, view)
        need(committed == db.readback(path, orders), "repeated refresh changed postings")
        journal, balances, active = committed
        need(journal[:len(prior)] == prior and len(active) == len(journal), "lost or reversed credit")
        frames.append(dict(view, batch=journal[len(prior):], posted=balances))
        prior = journal
    return dict(profile="stablecoin-ledger/1", policy=policy, frames=frames)


def compare(bridge, merchant):
    """Join each actual committed journal row to its eligible event and its raw payer."""
    chain = merchant["policy"]["chainId"]
    blocks = merchant["frames"][-1]["blocks"]
    eligible = blocks[:len(blocks) + 1 - merchant["policy"]["confirmations"]]
    events = {(e["address"], b["hash"], e["txHash"], e["logIndex"]): e
              for b in eligible for e in b["transfers"]}
    actual = []
    for frame in merchant["frames"]:
        for line in frame["batch"]:
            k = line["key"]
            e = events.pop((k["token"], k["blockHash"], k["txHash"], k["logIndex"]))
            need(k["chainId"] == chain and int(e["data"], 16) == line["delta"] > 0, "wrong journal key")
            actual.append((chain, e["address"], line["orderId"], "0x" + e["topics"][1][-40:], line["delta"]))
    expected = [(p["chainId"], p["token"], p["order"], p["beneficiary"], p["net"])
                for p in bridge["journal"]]
    need(not events and len(actual) == len(expected) == 2, "incomplete coverage")
    need(Counter((c, t, a, n) for c, t, _, a, n in expected) ==
         Counter((c, t, a, n) for c, t, _, a, n in actual), "asset or payer changed")
    due = {(c, t, i, n): a for c, t, i, a, n in expected}
    paid = {(c, t, i, n): a for c, t, i, a, n in actual}
    need(len(due) == 2 and due.keys() == paid.keys(), "invoice, token or quantity changed")
    return [dict(order=k[2], expectedPayer=due[k], actualPayer=paid[k])
            for k in sorted(due) if due[k] != paid[k]]


def generate(cctp, ledger, output, recorded=None):
    need(not output.exists(), "output directory must be new")
    need(__debug__, "Python assertions must be enabled")
    sys.dont_write_bytecode = True
    pin(cctp, CCTP)
    pin(ledger, LEDGER)
    with TemporaryDirectory(prefix="forward-", dir=output.parent) as work:
        temp = Path(work)
        if recorded is None:
            calls, journal, forward = capture(cctp, temp)
        else:
            calls = (cctp / "examples/raw/good.calls.json").read_bytes()
            journal = (cctp / "examples/raw/good.journal.json").read_bytes()
            forward = json.loads((recorded / "forward.json").read_bytes())
        (temp / "calls.json").write_bytes(calls)
        (temp / "journal.json").write_bytes(journal)
        run(cctp, *PYTHON, "scripts/from_logs.py", temp / "calls.json",
            temp / "journal.json", temp / "bridge.json")
        raw = (temp / "bridge.json").read_bytes()
        need(raw == (cctp / "examples/good.json").read_bytes(), "not the pinned CCTP good recording")
        bridge = json.loads(raw)
        settled = verify(cctp, temp / "bridge.json", temp / "Bridge.lean")
        views = snapshots(forward, bridge)
        db = load_merchant(ledger)
        summary = dict(cctp=CCTP, ledger=LEDGER, bridgeSha256=sha256(raw).hexdigest(),
                       callsSha256=sha256(calls).hexdigest(), journalSha256=sha256(journal).hexdigest(),
                       burned=settled["burned"], fees=settled["fees"], credited=settled["posted"],
                       synthetic=["block grouping", "block and transaction identifiers", "log index",
                                  "empty successor at height 104", "two-confirmation policy"])
        export = {"forward.json": encode(forward)}
        traces = []
        for name in ("good", "bad"):
            t = record(db, temp / f"{name}.db", forward, views, name == "bad")
            traces.append(t)
            path = temp / f"{name}.json"
            export[path.name] = encode(t)
            path.write_bytes(export[path.name])
            report = verify(ledger, path, temp / f"{name}.lean")
            need(report["qualified"] == [0, 1, 2] and report["lastPosted"] == [DUE, DUE], "final coverage")
            mismatches = compare(bridge, t)
            need([r["order"] for r in mismatches] == ([] if name == "good" else [4101, 4102]),
                 "unexpected cross-ledger result")
            summary[name] = dict(merchantAccepted=report["accepted"], posted=report["lastPosted"],
                                 mismatches=mismatches)
        # Exhaustively compare every other field. These edits are only applied
        # to a scratch copy, never to an exported trace.
        control = deepcopy(traces[0])
        swapped = {4101: 4102, 4102: 4101}
        for order in control["policy"]["orders"]:
            order["id"] = swapped[order["id"]]
        for frame in control["frames"]:
            for row in frame["batch"]:
                row["orderId"] = swapped[row["orderId"]]
        need(traces[1] == control, "unexpected variation besides order IDs")
        export["comparison.json"] = encode(summary)
        if recorded is not None:
            for name, data in export.items():
                need(data == (recorded / name).read_bytes(), f"replayed bytes differ: {name}")
        output.mkdir()
        for name, data in export.items():
            (output / name).write_bytes(data)
        print(json.dumps(summary, indent=2))


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("cctp", type=Path)
    cli.add_argument("ledger", type=Path)
    cli.add_argument("output", type=Path)
    cli.add_argument("--recorded", type=Path, help="replay archived observations without Node")
    args = cli.parse_args()
    generate(args.cctp.resolve(), args.ledger.resolve(), args.output.absolute(), args.recorded)


if __name__ == "__main__":
    main()
