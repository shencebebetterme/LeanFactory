"""Construct the joint replay cases from local contracts and isolated SQLite databases."""

from __future__ import annotations

import argparse
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

from .runtime import BRIDGE, HERE, command, decode, directory, encode, projects, require

CASES = (
    "accepted", "fiat", "reassigned", "transaction", "block", "chain", "token",
    "partial", "unconfirmed", "rollback", "restored", "receded", "wrong-sql", "iris", "iris-swapped",
)
LIVE_ONLY = ("busy", "busy-offset", "busy-local")


def sqlite_export(repo):
    # Only the trusted, installed fixture code is loaded here. The customer
    # command does not import this module, create a database or read executable input.
    sys.path.insert(0, str(repo / "scripts"))
    try:
        from rpc_fixtures import export
    finally:
        sys.path.pop(0)
    return export


def inputs(bridge, output, sources, export, *, confirmations=2, swap=False, faulty=False):
    """Use the fixed checkout registry, independent of the two arriving messages."""
    recipients = ["0x22d491bde2303f2f43325b2108d26f1eaba1e32b",
                  "0xe11ba2b4d45eaed5996cd0823791e0c93114882d"]
    if swap:
        recipients.reverse()
    orders = [dict(id=i, payer="0x" + "00"*20, deposit=addr, due=1_000_000, refundCap=0)
              for i, addr in enumerate(recipients, 4101)]
    output.mkdir()
    (output / "bridge").mkdir()
    for name in BRIDGE:
        (output / "bridge" / name).write_bytes((bridge / name).read_bytes())
    raw = [source.read_bytes() for source in sources]
    views = list(map(decode, raw))
    ledger = output / "merchant"
    export(ledger, views, orders, "mint", confirmations, by_amount=faulty,
           original=raw[0] if len(raw) == 1 else None)
    if (ledger / "views.json").read_bytes() == (output / "bridge/destination.json").read_bytes():
        # Use the shared destination once. An independent view is never overwritten.
        (ledger / "views.json").unlink()


def busy_inputs(main, out, export):
    """Match unchanged synthetic bridge orders to two independent node queries."""
    for name, origin, views in zip(LIVE_ONLY, ("entire", "direct", "entire"),
                                   ("entire", "entire", "direct"), strict=True):
        case = out / name
        inputs(main, case, [main / (views + ".json")], export)
        bridge = case / "bridge"
        journal = decode((bridge / "journal.json").read_bytes())
        selected = {row["key"]["transactionHash"] for row in journal}
        source = decode((main / (origin + ".json")).read_bytes())
        source["transactions"] = [t for t in source["transactions"] if t["hash"] in selected]
        source["receipts"] = [r for r in source["receipts"] if r["transactionHash"] in selected]
        for row in journal:
            key, posting = row["key"], row["posting"]
            beneficiary = "0x" + "00"*12 + posting["beneficiary"][2:]
            [paid] = [log for receipt in source["receipts"] for log in receipt["logs"]
                      if log["transactionHash"] == key["transactionHash"] and log["address"] == posting["token"]
                      and log["topics"] == ["0xddf252ad1be2c89b69c2b068fc378daa952ba7f163c4a11628f55a4df523b3ef",
                                            "0x" + "00"*32, beneficiary]]
            key.update(blockNumber=int(paid["blockNumber"], 16), blockHash=paid["blockHash"],
                       transactionIndex=int(paid["transactionIndex"], 16), logIndex=int(paid["logIndex"], 16))
        (bridge / "destination.json").write_bytes(encode(source))
        (bridge / "journal.json").write_bytes(encode(journal))


def capture(root, out, live):
    require(not out.exists() and not out.is_symlink(), "choose a new directory")
    out = directory(out.parent) / out.name
    cctp, ledger = projects(root)
    export = sqlite_export(ledger)
    with TemporaryDirectory(prefix="credit-demo-") as work:
        archive = cctp / "examples/iris"
        if live:
            main, fiat = Path(work) / "bridge", Path(work) / "fiat"
            command(cctp, ["node", HERE / "capture.mjs", main])
            command(cctp, ["node", "scripts/capture_rpc.mjs", fiat, "--plain"])
            responses = Path(work) / "responses"
            command(cctp, ["node", "scripts/iris_fixture.mjs", fiat, responses])
            variants = main
        else:
            main, fiat = cctp / "examples/rpc", cctp / "examples/rpc-plain"
            variants = HERE / "branches"
            responses = archive / "responses"

        out.mkdir(mode=0o700)
        dst, rollback = main / "destination.json", main / "rollback.json"
        inputs(main, out / "accepted", [dst], export)
        inputs(fiat, out / "fiat", [fiat / "destination.json"], export)
        inputs(main, out / "reassigned", [dst], export, swap=True)
        for variant in ("transaction", "block", "chain"):
            inputs(main, out / variant, [variants / (variant + ".json")], export)
        inputs(main, out / "token", [fiat / "destination.json"], export)
        inputs(main, out / "partial", [dst], export, confirmations=4)
        inputs(main, out / "unconfirmed", [dst], export, confirmations=5)
        inputs(main, out / "rollback", [dst, rollback], export)
        inputs(main, out / "restored", [dst, rollback, dst], export)
        # Keep the actual receipts and ledger unchanged. Both local verifiers
        # still accept after the merchant node loses the last empty block.
        earlier = decode(dst.read_bytes())
        removed = earlier["blocks"].pop()
        require(removed["transactions"] == [], "expected an empty successor")
        earlier["balances"] = [b for b in earlier["balances"] if b["blockHash"] != removed["hash"]]
        previous = Path(work) / "earlier.json"
        previous.write_bytes(encode(earlier))
        inputs(main, out / "receded", [dst, previous], export)
        inputs(main, out / "wrong-sql", [dst], export, faulty=True)
        for case, orders in (("iris", "orders.json"), ("iris-swapped", "orders-swapped.json")):
            inputs(fiat, out / case, [fiat / "destination.json"], export)
            feed = out / case / "iris"
            feed.mkdir()
            shutil.copyfile(archive / "registration.json", feed / "registration.json")
            shutil.copyfile(archive / orders, feed / "orders.json")
            shutil.copytree(responses, feed / "responses")
        if live:
            busy_inputs(main, out, export)


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--root", type=Path, required=True, help="trusted workspace with both child projects")
    parser.add_argument("--out", type=Path, required=True, help="new directory containing the inputs for each case")
    parser.add_argument("--live", action="store_true", help="deploy the local contracts again")
    args = parser.parse_args()
    try:
        capture(args.root, args.out, args.live)
        print("Created", ", ".join(CASES + (LIVE_ONLY if args.live else ())))
    except (ValueError, OSError, ImportError, KeyError, TypeError, subprocess.TimeoutExpired) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
