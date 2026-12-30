"""Prepare a read request or capture a fresh, offline credit input directory."""
from __future__ import annotations

import argparse
from pathlib import Path
import shutil
import sys

from factory.acceptance.protocol import encoded, require, sha
from factory.acceptance.trees import inventory, publication, read_document
from factory.projects import Failure, equal_json
from .capture import collect
from .provider import Endpoint, Pending, Replay, quantity


LIMIT = 32 << 20
STATIC = {"bridge/deployment.json", "bridge/journal.json", "merchant/policy.json",
          "merchant/balances.csv", "merchant/journal.csv"}
REQUEST = STATIC | {"transactions.json"}
EXPORT = STATIC | {"bridge/source.json", "bridge/destination.json"}


def read_export(folder):
    a = read_document(folder / "bridge/source.json", LIMIT)
    b = read_document(folder / "bridge/destination.json", LIMIT)
    views = folder / "merchant/views.json"
    if views.exists():
        full = read_document(views, LIMIT)
        require("views" not in full and equal_json(full["blocks"], b["blocks"])
                and equal_json(full["anchor"], b["anchor"]),
                "use a single merchant cut with the same blocks")
        Replay(b).check_merchant(full)
        b["receipts"] = full["receipts"]
    return a, b


def shape(files, restore=False):
    names = set(files) - {"bridge/", "merchant/"}
    expect = (EXPORT, EXPORT | {"merchant/views.json"}) if restore else (REQUEST,)
    require(names in expect and all(files[k]["bytes"] <= 4 << 20 for k in STATIC),
            "unexpected case or request file set")


def prepare(export):
    a = read_document(export / "bridge/source.json", LIMIT)
    b = read_document(export / "bridge/destination.json", LIMIT)
    spec = dict(schema=1, source=[t["hash"] for t in a["transactions"]],
                destination=[t["hash"] for t in b["transactions"]],
                sourceAnchor=dict(height=quantity(a["anchor"]["number"]), hash=a["anchor"]["hash"]),
                destinationTip=quantity(b["blocks"][-1]["number"]))
    return {"transactions.json": encoded(spec)}


def inputs(request, providers, bulk=False, canonical=False):
    spec = read_document(request / "transactions.json", 65536)
    deployment = read_document(request / "bridge/deployment.json")
    policy = read_document(request / "merchant/policy.json")
    source, destination, view = collect(spec, deployment, policy, providers, bulk, canonical)
    outputs = {"bridge/source.json": encoded(source), "bridge/destination.json": encoded(destination)}
    if view:
        outputs["merchant/views.json"] = encoded(view)
    require(all(len(data) <= LIMIT for data in outputs.values()), "captured response too large")
    return outputs


def run(args):
    is_plan = args.action == "plan"
    dest = args.out.resolve()
    src = args.directory.resolve()
    require(not dest.is_relative_to(src), "output must be outside the input")
    with publication(args.out, None, marker="transactions.json" if is_plan else "bridge/deployment.json") as pair:
        private, stage = pair
        frozen = private / "input"
        files = inventory(args.directory, frozen)
        shape(files, is_plan)
        if is_plan:
            generated = prepare(frozen)
        elif args.live:
            generated = inputs(frozen, (Endpoint("source"), Endpoint("destination")), args.bulk, args.canonical)
        else:
            require(not dest.is_relative_to(args.recorded.resolve()), "output inside recordings")
            archive = private / "rpc"
            shape(inventory(args.recorded, archive), True)
            generated = inputs(frozen, tuple(map(Replay, read_export(archive))), args.bulk, args.canonical)
        for name in ("bridge", "merchant"):
            (stage / name).mkdir()
        for name in STATIC:
            shutil.copyfile(frozen / name, stage / name)
        for name, data in generated.items():
            (stage / name).write_bytes(data)
        require(files == inventory(args.directory), "inputs changed while capturing")
        result = {"generated": {k: sha(b) for k, b in generated.items()}}
        if not is_plan:
            result.update(source="live" if args.live else "recorded", reads="hash" if args.canonical else "height",
                          selectionSHA256=files["transactions.json"]["sha256"])
    return result


def main(argv=None):
    cli = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    sub = cli.add_subparsers(dest="action", required=True)
    for name in ("plan", "capture"):
        p = sub.add_parser(name, allow_abbrev=False)
        p.add_argument("directory", type=Path, help="credit case" if name == "plan" else "request directory")
        p.add_argument("--out", type=Path, required=True, help="new directory")
        if name == "capture":
            src = p.add_mutually_exclusive_group(required=True)
            src.add_argument("--live", action="store_true", help="use LF_SOURCE_RPC and LF_DESTINATION_RPC")
            src.add_argument("--recorded", type=Path, help="read from an offline credit case")
            p.add_argument("--bulk", action="store_true", help="fetch full destination blocks with eth_getBlockReceipts")
            p.add_argument("--canonical", action="store_true", help="require EIP-1898 block hashes for token reads")
    try:
        sys.stdout.buffer.write(encoded(run(cli.parse_args(argv))))
        return 0
    except Pending as exc:
        print("pending:", str(exc), file=sys.stderr)
        return 3
    except (Failure, OSError, TypeError, ValueError, LookupError, AttributeError, ArithmeticError, RuntimeError) as exc:
        print("capture failed:", str(exc) if isinstance(exc, Failure) else type(exc).__name__, file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
