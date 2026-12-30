"""Record a columnar export, convert it, or verify two exports against an Iceberg snapshot."""

import argparse
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

from factory.projects import Failure

from ..formats import MAX_DOCUMENT, PENDING, check_result, digest, new_directory, read, require, write
from ..pack import package
from ..run import EXIT, process
from . import AUDIT
from .importer import Importer, describe


def verify(args, importer, snapshot, dest):
    require(not args.waiting or args.candidate_sha256 is None, "a waiting reader cannot provide a digest")
    baseline = importer.convert(args.baseline, snapshot, pin=args.baseline_sha256)
    if args.waiting:
        engine, version = args.waiting
        notice = dict(format=PENDING, binding=snapshot["binding"], engine=engine,
                      version=version, reason="not-exported")
        candidate = check_result(notice, snapshot, pending=True), dict(kind="waiting")
    else:
        candidate = importer.convert(args.candidate, snapshot, allow_pending=True, pin=args.candidate_sha256)
    with TemporaryDirectory() as tmp:
        files = [Path(tmp) / f"{key}.json" for key in ("snapshot", "baseline", "candidate")]
        for file, data in zip(files, (snapshot, baseline[0], candidate[0]), strict=True):
            write(file, data, limit=MAX_DOCUMENT)
        package(dest / "input", [(args.id, *files)])
    report = process(dest / "input", dest / "report", args.root)
    check, = report["details"]["checks"]
    audit = dict(format=AUDIT, id=args.id, status=report["status"], binding=snapshot["binding"])
    for role, (data, provenance) in (("baseline", baseline), ("candidate", candidate)):
        file = "pending" if data["format"] == PENDING else role
        path = dest / "input" / args.id / (file + ".json")
        audit[role] = describe(data, provenance, path, check[role].get("witness"))
    write(dest / "imports.json", audit)
    return EXIT[report["status"]], report["summary"]


def execute(args):
    importer = Importer(args.root, decoder_python=args.decoder_python)
    with new_directory(args.out) as dest:
        if args.operation == "record":
            importer.record(args.execution, args.files, dest)
            pin = digest(read(dest / "manifest.json"))
            answer = 0, f"Recorded manifest SHA-256 {pin}. No result was certified."
        else:
            frozen = importer.snapshot(args.snapshot)
            if args.operation == "convert":
                data, origin = importer.convert(args.source, frozen, pin=args.source_sha256)
                file = dest / "result.json"
                write(file, data, limit=MAX_DOCUMENT)
                write(dest / "import.json", dict(format=AUDIT, binding=frozen["binding"],
                                                 observation=describe(data, origin, file)))
                answer = 0, f"Converted {len(data['rows'])} rows. No result was certified."
            else:
                answer = verify(args, importer, frozen, dest)
        importer.recheck()
    return answer


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    commands = parser.add_subparsers(dest="operation", required=True)
    for command in ("record", "convert", "verify"):
        p = commands.add_parser(command, allow_abbrev=False)
        p.add_argument("--root", type=Path, required=True, help="trusted workspace containing lean-iceberg")
        p.add_argument("--decoder-python", type=Path, metavar="PATH",
                       help="trusted Python with pinned PyArrow (default ROOT/lean-iceberg/.venv/bin/python)")
        p.add_argument("--out", type=Path, required=True, help="new directory")
        if command == "record":
            p.add_argument("--execution", type=Path, required=True, help="independent execution summary")
            p.add_argument("--files", type=Path, nargs="+", required=True)
        else:
            p.add_argument("--snapshot", type=Path, required=True)
            if command == "convert":
                p.add_argument("--source", type=Path, required=True)
                p.add_argument("--source-sha256", help="trusted manifest or standalone file digest")
            else:
                p.add_argument("--id", default="table")
                p.add_argument("--baseline", type=Path, required=True)
                p.add_argument("--baseline-sha256", help="trusted baseline manifest or file digest")
                p.add_argument("--candidate-sha256", help="trusted candidate manifest or file digest")
                after = p.add_mutually_exclusive_group(required=True)
                after.add_argument("--candidate", type=Path)
                after.add_argument("--waiting", nargs=2, metavar=("ENGINE", "VERSION"))
    args = parser.parse_args()
    try:
        code, message = execute(args)
    except ValueError as exc:
        parser.error(str(exc))
    except (Failure, OSError, TypeError, KeyError, IndexError, ImportError, RecursionError, subprocess.SubprocessError):
        parser.error("invalid or missing export, unavailable decoder or failed verification")
    print(message)
    return code


if __name__ == "__main__":
    raise SystemExit(main())
