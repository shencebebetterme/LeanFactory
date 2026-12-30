"""Pair two credit cases or ask a second pair of read-only providers about the approved transactions."""
from __future__ import annotations

import argparse
from pathlib import Path
import sys

from factory.acceptance.protocol import digest, encoded, require, sha
from factory.acceptance.trees import inventory, publication, read_bytes, read_document
from factory.projects import Failure
from integrations.rpc.__main__ import inputs, prepare
from integrations.rpc.provider import Endpoint, Pending
from .run import VARIABLE, cases, order


def collect(args):
    for folder in (args.primary, args.peer):
        if folder:
            require(not args.out.resolve().is_relative_to(folder.resolve()), "put the output outside both captures")
    with publication(args.out, None, marker="nodes.json") as (work, stage):
        policy = read_bytes(args.nodes, 4096)
        require(args.expect_nodes is None or digest(args.expect_nodes) == sha(policy), "observer pin mismatch")
        (stage / "nodes.json").write_bytes(policy)
        order(read_document(stage / "nodes.json"))
        primary = stage / "primary"
        source = inventory(args.primary, primary, 128 << 20)
        require(args.expect_primary is None or digest(args.expect_primary) == sha(encoded(source)),
                "the first capture changed")
        cases(stage)
        peer = stage / "peer"
        if args.peer:
            require(not args.canonical and not args.bulk, "use --canonical and --bulk only with --live")
            require(not args.primary.samefile(args.peer), "supply two independently collected input directories")
            inventory(args.peer, peer, 128 << 20)
        else:
            # Rebuild the selection from the first cut. Do not derive any postings.
            spec = work / "request"
            inventory(primary, spec, 128 << 20)
            (spec / "transactions.json").write_bytes(prepare(primary)["transactions.json"])
            observed = inputs(spec, (Endpoint("source"), Endpoint("destination")), args.bulk, args.canonical)
            inventory(primary, peer, 128 << 20)
            for key in VARIABLE:
                target = peer / key
                if target.exists():
                    target.unlink()
            for key, data in observed.items():
                (peer / key).write_bytes(data)
        cases(stage)
        require(inventory(args.primary, limit=128 << 20) == source, "first capture changed while collecting")
        return dict(nodesSHA256=sha(policy), primarySHA256=sha(encoded(source)),
                    peerSHA256=sha(encoded(inventory(peer, limit=128 << 20))))


def main():
    p = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    p.add_argument("--nodes", type=Path, required=True, help="independently approved observer labels")
    p.add_argument("--primary", type=Path, required=True, help="original credit case")
    mode = p.add_mutually_exclusive_group(required=True)
    mode.add_argument("--peer", type=Path, help="peer credit case for the same merchant books")
    mode.add_argument("--live", action="store_true", help="re-query using the other LF_SOURCE_RPC and LF_DESTINATION_RPC")
    p.add_argument("--bulk", action="store_true")
    p.add_argument("--canonical", action="store_true")
    p.add_argument("--expect-nodes", help="SHA-256 of the observer order file")
    p.add_argument("--expect-primary", help="inputSHA256 for the original case in a sealed review plan")
    p.add_argument("--out", type=Path, required=True)
    try:
        sys.stdout.buffer.write(encoded(collect(p.parse_args())))
        return 0
    except Pending as exc:
        sys.stdout.buffer.write(encoded(dict(status="pending", reason=str(exc))))
        return 3
    except (Failure, OSError, TypeError, ValueError, LookupError, AttributeError, ArithmeticError, RuntimeError) as exc:
        p.error(str(exc) if isinstance(exc, Failure) else type(exc).__name__)


if __name__ == "__main__":
    sys.exit(main())
