"""Check a single committed PostgreSQL cut against two independent read-only RPC providers."""
from __future__ import annotations

from argparse import Namespace
import os
from pathlib import Path
import subprocess
import sys

from factory.acceptance.protocol import encoded, sha
from factory.acceptance.trees import inventory, publication, read_bytes
from factory.projects import HERE, Failure
from integrations.credit.runtime import decode, directory
from integrations.rpc.__main__ import inputs, read_export
from integrations.rpc.provider import Endpoint, Pending, Replay, word
from integrations.rpc.reconcile import collect_request
from .__main__ import Parser
from .package import bind, check_route, sql_manifest, write_files
from .records import Invalid, require
from .source import fetch


def tool_environment():
    """Keep database settings and HTTP access tokens out of the offline review."""
    keys = {"HOME", "USER", "LOGNAME", "PATH", "TMPDIR", "LANG", "TZ",
            "ELAN_HOME", "LEAN_NUM_THREADS", "LAKE_HOME", "XDG_CACHE_HOME"}
    return {k: v for k, v in os.environ.items() if k in keys}


def acquire(args, work, saved):
    books, request = work / "books", work / "request"
    books.mkdir()
    write_files(books, saved.files)
    raw, owner = collect_request(Namespace(**vars(args), books=books), request)
    spec = decode(raw)
    height, _ = saved.heads[0]
    require(spec.get("destinationTip", height) == height, "selected tip differs from committed SQL height")
    expected = {row["key"]["transactionHash"] for row in decode(saved.files["bridge/journal.json"])}
    require({word(tx) for tx in spec["destination"]} == expected,
            "selected destination transactions differ from the bridge journal")
    route = "bridge/deployment.json"
    policy = (request / route).read_bytes()
    check_route(decode(policy), saved)
    (request / "transactions.json").write_bytes(raw)
    if args.live:
        providers = (Endpoint("source"), Endpoint("destination"))
    else:
        archive = work / "archive"
        inventory(args.recorded, archive, 128 << 20)
        providers = tuple(map(Replay, read_export(archive)))
    observed = inputs(request, providers, args.bulk, args.canonical)
    bind({route: policy, **observed}, saved)
    # Do not recontact either provider. Only the captured bytes and the frozen
    # request are available to the locked RPC replay and its proof subprocesses.
    recording = work / "recording"
    recording.mkdir()
    write_files(recording, observed)
    return raw, owner, observed


def review(args, work, tx, owner):
    out, request = work / "verified", work / "request"
    cmd = [sys.executable, "-EBS", "-m", "integrations.rpc.reconcile",
           "--root", args.root.resolve(), "--books", work / "books",
           "--transactions", request / "transactions.json",
           "--expect-intent", owner, "--expect-selection", sha(tx),
           "--recorded", work / "recording", "--out", out]
    cmd.extend(["--iris", request / "iris"] if args.iris else
               ["--deployment", request / "bridge/deployment.json"])
    if args.canonical:
        cmd.append("--canonical")
    if args.bulk:
        cmd.append("--bulk")
    result = subprocess.run(cmd, cwd=HERE, env=tool_environment(), stdin=subprocess.DEVNULL,
                            capture_output=True, timeout=2400)
    if result.returncode == 3 and not out.exists():
        raise Pending("incomplete Iris or chain evidence")
    if result.returncode == 2 and decode(result.stdout).get("reason") == "review implementation changed during run":
        raise Invalid("review implementation changed during run, retry with a stable checkout")
    require(result.returncode in (0, 1, 3), "offline review failed, check the pinned workspace and evidence")
    raw = read_bytes(out / "collection.json", 65536)
    report = decode(raw)
    require(raw == result.stdout and report["exit"] == result.returncode
            and report["status"] == {0: "accepted", 1: "refuted", 3: "pending"}[result.returncode]
            and report["intentSHA256"] == owner and report["selectionSHA256"] == sha(tx)
            and read_bytes(out / "transactions.json", 65536) == tx, "review receipt differs from request")
    if report["stage"] == "iris":
        require(args.iris and result.returncode == 1 and (out / "iris-proof/Proof.lean").is_file(),
                "missing Iris refutation")
    else:
        gate = read_bytes(out / "review/report.json", 16 << 20)
        require(report["stage"] == "review" and sha(gate) == report["reportSHA256"]
                and decode(gate)["gate"]["leanchecker"] is True, "joint proof did not replay")
    return out, report, sha(raw)


def run(args):
    target = directory(args.out.parent) / args.out.name
    for src in (args.recorded, args.iris):
        if src:
            require(not target.is_relative_to(src.resolve()), "keep output outside the supplied evidence")
    with publication(target, None, marker="postgres.json") as (work, stage):
        # Read once, then release the snapshot and close the connection before any network reads.
        saved = fetch(args.batch)
        require(len(saved.heads) == 1, "multiple SQL cuts require complete history via --evidence")
        manifest = sql_manifest(saved)
        require(args.expect_snapshot is None or args.expect_snapshot == sha(manifest),
                "SQL snapshot differs from approval")
        tx, owner, observed = acquire(args, work, saved)
        out, report, collection = review(args, work, tx, owner)
        case = out / ("inputs/credit" if report["stage"] == "review" else "unmatched")
        for name, data in {**saved.files, **observed}.items():
            require(read_bytes(case / name, 32 << 20) == data, "review changed a SQL record or RPC observation")
        for item in list(out.iterdir()):
            item.rename(stage / item.name)
        (stage / "snapshot.json").write_bytes(manifest)
        summary = dict(schema=1, acquisition="live" if args.live else "recorded",
                       snapshotSHA256=sha(manifest), collectionSHA256=collection,
                       **{k: report[k] for k in ("stage", "status", "exit", "intentSHA256", "selectionSHA256",
                                                 "planSHA256", "reportSHA256") if k in report})
        (stage / "postgres.json").write_bytes(encoded(summary))
    return summary


def main(argv=None):
    parser = Parser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--batch", required=True, help="registered PostgreSQL batch")
    parser.add_argument("--transactions", type=Path, required=True, help="independent transaction selection")
    route = parser.add_mutually_exclusive_group(required=True)
    route.add_argument("--deployment", type=Path, help="independent deployment and approved links")
    route.add_argument("--iris", type=Path, help="original order register and Iris responses")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--recorded", type=Path, help="offline RPC observations")
    mode.add_argument("--live", action="store_true", help="read LF_SOURCE_RPC and LF_DESTINATION_RPC")
    parser.add_argument("--bulk", action="store_true", help="use eth_getBlockReceipts on the destination")
    parser.add_argument("--canonical", action="store_true", help="require canonical hashes for token reads")
    parser.add_argument("--expect-intent", help="approved owner files digest")
    parser.add_argument("--expect-selection", help="approved transactions.json digest")
    parser.add_argument("--expect-snapshot", help="approved PostgreSQL manifest digest")
    parser.add_argument("--root", type=Path, default=HERE.parent, help="pinned child project workspace")
    parser.add_argument("--out", type=Path, required=True, help="fresh directory for the review")
    try:
        summary = run(parser.parse_args(argv))
    except Pending:
        summary = dict(status="pending", exit=3, reason="missing RPC, confirmation or Iris evidence")
    except Invalid as exc:
        summary = dict(status="invalid", exit=2, reason=str(exc))
    except (Failure, OSError, ValueError, TypeError, LookupError, ArithmeticError, AttributeError,
            RuntimeError, subprocess.TimeoutExpired):
        summary = dict(status="invalid", exit=2, reason="check files, approvals, providers and project setup")
    sys.stdout.buffer.write(encoded(summary))
    return summary["exit"]


if __name__ == "__main__":
    sys.exit(main())
