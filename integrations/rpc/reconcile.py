"""Join independent books, a transaction selection, two read-only providers and an optional Iris archive."""
from __future__ import annotations

import argparse
from pathlib import Path
import shutil
import subprocess
import sys

from factory.acceptance.plan import Bundle, Input, intent, snapshot
from factory.acceptance.protocol import digest, encoded, require, sha
from factory.acceptance.runner import execute, prepare as build, projects
from factory.acceptance.trees import inventory, publication, read_bytes, read_document
from factory.projects import HERE, Failure, check_revision, parse_json
from .__main__ import STATIC, inputs, read_export
from .capture import selection
from .provider import Endpoint, Pending, Replay, word

BOOKS = STATIC - {"bridge/deployment.json"}


def collect_request(args, folder):
    files = inventory(args.books, folder, 32 << 20)
    require(set(files) == BOOKS | {"bridge/", "merchant/"}, "expected the four independent merchant book files")
    for name in BOOKS:
        require(0 < files[name]["bytes"] <= 4 << 20, "oversized or empty book file")
    raw = read_bytes(args.transactions, 65536)
    spec = selection(parse_json(raw.decode(), "transactions.json"))
    if args.iris:
        evidence = inventory(args.iris, folder / "iris", 64 << 20)
        for name in ("registration.json", "orders.json", "responses/", "responses/manifest.json"):
            require(name in evidence, "incomplete Iris directory")
        burns = read_document(folder / "iris/orders.json")
        known = {word(r["transactionHash"]) for r in burns}
        require(len(known) == len(burns) and known == {word(h) for h in spec["source"]},
                "Iris orders and selected source transactions differ")
        route = read_document(folder / "iris/registration.json")
        require("links" not in route, "Iris requires an independent registration without nonce links")
        shutil.copyfile(folder / "iris/registration.json", folder / "bridge/deployment.json")
    else:
        (folder / "bridge/deployment.json").write_bytes(read_bytes(args.deployment, 4 << 20))
    bundle = Bundle([Input("credit", "credit", folder)])
    owner = sha(intent(snapshot(bundle, None)))
    if args.expect_intent is not None:
        require(digest(args.expect_intent) == owner, "independent order or policy differs")
    if args.expect_selection is not None:
        require(digest(args.expect_selection) == sha(raw), "transaction selection differs")
    return raw, owner


def derive(root, case, stage):
    """Obtain direct-burn links only after a successful replay of the received message."""
    selection = projects(["credit"])
    build(root, selection, jobs=2)
    iris, bridge = case / "iris", case / "bridge"
    proof = stage / "iris-proof"
    cmd = [sys.executable, "-EBS", "scripts/iris.py", iris / "registration.json", iris / "orders.json",
           bridge / "source.json", bridge / "destination.json", bridge / "journal.json", iris / "responses",
           "--write", proof]
    result = subprocess.run(cmd, cwd=root / "lean-cctp", capture_output=True, stdin=subprocess.DEVNULL, timeout=600)
    for repo in selection:
        check_revision(root / repo.name, repo)
    if result.returncode == 3:
        raise Pending("missing final Iris response or chain evidence")
    require(result.returncode in (0, 1), "Iris importer failed, check registration, orders, archive and RPC data")
    report = parse_json(result.stdout, "Iris")
    require(report["verified"] is True and report["accepted"] is (result.returncode == 0),
            "invalid Iris importer status")
    if not report["accepted"]:
        return False
    shutil.copyfile(proof / "deployment.json", bridge / "deployment.json")
    return True


def run(args):
    output = args.out.resolve()
    root = args.root.resolve()
    for source in (args.books, args.recorded, args.iris):
        if source:
            require(not output.is_relative_to(source.resolve()), "keep outputs outside all input trees")
    with publication(args.out, None, marker="collection.json") as (work, stage):
        case = work / "request"
        tx, owner = collect_request(args, case)
        (case / "transactions.json").write_bytes(tx)
        if args.recorded:
            saved = work / "recording"
            inventory(args.recorded, saved, 128 << 20)
            providers = tuple(map(Replay, read_export(saved)))
        else:
            providers = (Endpoint("source"), Endpoint("destination"))
        observed = inputs(case, providers, args.bulk, args.canonical)
        for name, data in observed.items():
            (case / name).write_bytes(data)
        (case / "transactions.json").rename(stage / "transactions.json")
        summary = dict(schema=1, transport="live" if args.live else "recorded",
                       tokenReads="hash" if args.canonical else "height", bulk=args.bulk,
                       selectionSHA256=sha(tx), intentSHA256=owner)
        if args.iris and not derive(root, case, stage):
            # Without verified direct-burn links this is not a full credit case.
            (case / "bridge/deployment.json").unlink()
            case.rename(stage / "unmatched")
            summary.update(status="refuted", exit=1, stage="iris", proof="iris-proof/Proof.lean")
        else:
            folders = stage / "inputs"
            folders.mkdir()
            case.rename(folders / "credit")
            bundle = Bundle([Input("credit", "credit", folders / "credit")], folders)
            report = execute(root, bundle, stage / "review", None, 2, None, owner)
            shutil.copyfile(stage / "review/plan.json", stage / "plan.json")
            summary.update(status=report["status"], exit=report["exit"], stage="review",
                           planSHA256=report["planSHA256"], reportSHA256=sha((stage / "review/report.json").read_bytes()))
        (stage / "collection.json").write_bytes(encoded(summary))
    return summary


def main():
    p = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    p.add_argument("--root", type=Path, default=HERE.parent)
    p.add_argument("--books", type=Path, required=True, help="four accounting files from a single merchant cut")
    p.add_argument("--transactions", type=Path, required=True, help="transaction hashes and branch bounds")
    route = p.add_mutually_exclusive_group(required=True)
    route.add_argument("--deployment", type=Path, help="independent deployment or approved links")
    route.add_argument("--iris", type=Path, help="plain burns with original source orders and Circle responses")
    mode = p.add_mutually_exclusive_group(required=True)
    mode.add_argument("--recorded", type=Path, help="read only the RPC branch data from this previous capture")
    mode.add_argument("--live", action="store_true", help="read LF_SOURCE_RPC and LF_DESTINATION_RPC")
    p.add_argument("--bulk", action="store_true")
    p.add_argument("--canonical", action="store_true")
    p.add_argument("--expect-intent", help="expected owner-file digest")
    p.add_argument("--expect-selection", help="expected SHA-256 of transactions.json")
    p.add_argument("--out", type=Path, required=True)
    try:
        summary = run(p.parse_args())
    except Pending as exc:
        summary = {"status": "pending", "exit": 3, "reason": str(exc)}
    except (Failure, OSError, LookupError, ValueError, TypeError, AttributeError, ArithmeticError, RuntimeError,
            subprocess.TimeoutExpired) as exc:
        summary = {"status": "invalid", "exit": 2, "reason": str(exc) if isinstance(exc, Failure) else type(exc).__name__}
    sys.stdout.buffer.write(encoded(summary))
    return summary["exit"]


if __name__ == "__main__":
    sys.exit(main())
