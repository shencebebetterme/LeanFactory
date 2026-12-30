"""Prepare a read request or capture a fresh, offline credit input directory."""
from __future__ import annotations

import argparse
from pathlib import Path
import shutil
import sys

from factory.acceptance.protocol import encoded, natural, require, sha
from factory.acceptance.trees import inventory, publication, read_document
from factory.projects import Failure, equal_json
from integrations.credit.runtime import snapshot as credit_snapshot
from .capture import collect, selection
from .provider import Endpoint, Pending, Replay, quantity


LIMIT = 32 << 20
STATIC = {"bridge/deployment.json", "bridge/journal.json", "merchant/policy.json",
          "merchant/balances.csv", "merchant/journal.csv"}
REQUEST = STATIC | {"transactions.json"}
BRANCHES = {"bridge/source.json", "bridge/destination.json"}
EXPORT = STATIC | BRANCHES


def read_export(folder):
    a = read_document(folder / "bridge/source.json", LIMIT)
    b = read_document(folder / "bridge/destination.json", LIMIT)
    missing = any(None in branch[k] for branch in (a, b) for k in ("transactions", "receipts"))
    if missing:
        # Validate both sides before classifying a partial raw response.
        for branch in (a, b):
            Replay(branch, defer_missing=True).check_slots()
    views = folder / "merchant/views.json"
    if views.exists():
        full = read_document(views, LIMIT)
        if type(full) is dict and "views" in full:
            require(full.keys() == {"views"} and type(full["views"]) is list and len(full["views"]) == 1,
                    "use a single merchant cut without extra fields")
            full = full["views"][0]
        require(type(full) is dict and "views" not in full and equal_json(full["blocks"], b["blocks"])
                and equal_json(full["anchor"], b["anchor"]),
                "use a single merchant cut with the same blocks")
        Replay(b, defer_missing=True).check_merchant(full)
        b["receipts"] = full["receipts"]
    if missing:
        raise Pending("missing recorded transaction or receipt")
    return a, b


def shape(files, restore=False):
    require("iris/" not in files,
            "use rpc selection for the transaction list and rpc.reconcile --iris to verify the archive")
    names = set(files) - {"bridge/", "merchant/"}
    expect = (EXPORT, EXPORT | {"merchant/views.json"}) if restore else (REQUEST,)
    require(names in expect and all(files[k]["bytes"] <= 4 << 20 for k in STATIC),
            "unexpected case or request file set")


def prepare(export):
    a, b = read_export(export)
    spec = dict(schema=1, source=[t["hash"] for t in a["transactions"]],
                destination=[t["hash"] for t in b["transactions"]],
                sourceAnchor=dict(height=quantity(a["anchor"]["number"]), hash=a["anchor"]["hash"]),
                destinationTip=quantity(b["blocks"][-1]["number"]))
    selection(spec)
    # Retain extra confirmation blocks for peer comparison. On the historical
    # minimum-depth path leave the schema-1 bytes and approved digest unchanged.
    end = quantity(a["blocks"][-1]["number"])
    deployment = export / "bridge/deployment.json"
    if deployment.exists():
        depth = natural(read_document(deployment, 4 << 20)["sourceDepth"], 16, minimum=1)
        minimum = max(quantity(t["blockNumber"]) for t in a["transactions"]) + depth
    else:
        minimum = None
    if end != minimum:
        spec["sourceTip"] = end
    return {"transactions.json": encoded(spec)}


def extract(folder, files):
    """Explicitly export just the selection. Never turn an Iris case into a bare plan."""
    names = set(files) - {"bridge/", "merchant/"}
    if names not in (BRANCHES, BRANCHES | {"merchant/views.json"}):
        credit_snapshot(folder)  # Exact complete credit packet, including Iris when present.
    return prepare(folder)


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
    is_plan = args.action in {"plan", "selection"}
    dest = args.out.resolve()
    src = args.directory.resolve()
    require(not dest.is_relative_to(src), "output must be outside the input")
    with publication(args.out, None, marker="transactions.json" if is_plan else "bridge/deployment.json") as pair:
        private, stage = pair
        frozen = private / "input"
        files = inventory(args.directory, frozen)
        if args.action == "selection":
            generated = extract(frozen, files)
            require(files == inventory(args.directory), "inputs changed while extracting")
            body = generated["transactions.json"]
            (stage / "transactions.json").write_bytes(body)
            return dict(selectionSHA256=sha(body), inputSHA256=sha(encoded(files)),
                        selectionOnly=True, iris="iris/" in files)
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
    modes = {"plan": "credit case without an Iris archive",
             "selection": "credit case including optional Iris, or only the archived RPC branches",
             "capture": "request directory"}
    for name, source in modes.items():
        p = sub.add_parser(name, allow_abbrev=False, help=(
            "extract only transactions.json, retaining the original archive for separate verification"
            if name == "selection" else source))
        p.add_argument("directory", type=Path, help=source)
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
