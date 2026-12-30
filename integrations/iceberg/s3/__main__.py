"""Freeze an approved S3 Iceberg table and verify a pair of reader observations."""

import argparse
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import UUID

from ..formats import MAX_DOCUMENT, canonical, decode, digest, identical, label, new_directory, read, write
from ..pack import package
from ..run import EXIT, process
from .relay import observe
from .store import Objects, S3, Scope, StorageError, check, freeze

PAIRS = {
    "duckdb-pyiceberg": (("duckdb", False), ("pyiceberg", False)),
    "pyiceberg-legacy": (("pyiceberg", False), ("pyiceberg", True)),
    "duckdb-legacy": (("duckdb", False), ("duckdb", True)),
}


def capture(args):
    repo = args.root.resolve(strict=True) / "lean-iceberg"
    scope = Scope(args.table_root)
    scope.metadata(args.metadata)
    query = decode(read(args.query))
    check(str(UUID(args.table_uuid)) == args.table_uuid, "expected a canonical table UUID")
    check(0 < args.snapshot < 2**63 and identical(query["snapshotId"], args.snapshot),
          "query must name the approved snapshot")
    transport = S3(scope, args.endpoint, args.region, args.loopback_fixture)
    with new_directory(args.out) as dest, TemporaryDirectory() as tmp:
        work = Path(tmp).resolve()
        storage = Objects(transport, work / "cache", require_versioned=args.require_versioned)
        snap, head = freeze(args, query, storage, repo)
        origins = storage.receipt()
        pin = digest(canonical(origins))
        check(args.objects_sha256 in (None, pin), "S3 object set pin mismatch")
        readers = {}
        if args.freeze_only:
            mode, status = "freeze", "frozen"
            write(dest / "snapshot.json", snap, limit=MAX_DOCUMENT)
        else:
            write(work / "snapshot.json", snap, limit=MAX_DOCUMENT)
            if args.results:
                mode = "external"
                pair = args.results
            else:
                mode = args.compare or "duckdb-pyiceberg"
                pair = []
                for role, (engine, legacy) in zip(("baseline", "candidate"), PAIRS[mode], strict=True):
                    data, fetched = observe(repo, storage, snap, engine, legacy)
                    readers[role] = dict(**label(data), fetched=fetched)
                    pair.append(work / f"{role}.json")
                    write(pair[-1], data, limit=MAX_DOCUMENT)
            try:
                package(dest / "input", [("table", work / "snapshot.json", *pair)])
            except (ValueError, OSError, KeyError, TypeError) as exc:
                raise StorageError("missing, invalid or mismatched reader export") from exc
            status = process(dest / "input", dest / "report", args.root)["status"]
        storage.recheck()
        receipt = dict(format="iceberg-s3-v1", binding=snap["binding"], currentSnapshot=head, mode=mode,
                       status=status, objects=origins, objectsSHA256=pin, bytes=storage.size,
                       recheckedObjects=len(origins), versionedObjects=sum(x["versioned"] for x in origins),
                       readers=readers, physicalRows=sum(len(f["rows"]) for f in snap["inventory"]["files"]))
        write(dest / "storage.json", receipt)
    return receipt


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--endpoint", required=True, help="bare path-style S3 HTTPS endpoint")
    parser.add_argument("--region", required=True)
    parser.add_argument("--loopback-fixture", action="store_true", help="use only local synthetic credentials")
    parser.add_argument("--table-root", required=True, help="independently approved s3://bucket/prefix")
    parser.add_argument("--table-uuid", required=True)
    parser.add_argument("--metadata", required=True, help="exact s3://.../metadata/*.metadata.json object")
    parser.add_argument("--snapshot", type=int, required=True)
    parser.add_argument("--require-versioned", action="store_true", help="reject missing and null version IDs")
    parser.add_argument("--metadata-sha256", help="optional trusted metadata byte pin")
    parser.add_argument("--objects-sha256", help="optional prior storage.json objectsSHA256 pin")
    for key in ("root", "query", "out"):
        parser.add_argument("--" + key, type=Path, required=True)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--compare", choices=PAIRS.keys(), help="default duckdb-pyiceberg")
    mode.add_argument("--freeze-only", action="store_true")
    mode.add_argument("--results", type=Path, nargs=2, metavar=("BASELINE", "CANDIDATE"))
    args = parser.parse_args()
    try:
        receipt = capture(args)
    except StorageError as exc:
        parser.error(str(exc))
    except Exception:
        # Do not surface arbitrary S3 bodies, credentials, local paths or engine logs.
        parser.error("invalid capture, unavailable S3 object or incomplete verification")
    print(canonical({k: receipt[k] for k in ("status", "binding", "objectsSHA256", "recheckedObjects")}).decode())
    return 0 if args.freeze_only else EXIT[receipt["status"]]


if __name__ == "__main__":
    raise SystemExit(main())
