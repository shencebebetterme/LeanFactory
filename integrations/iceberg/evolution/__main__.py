"""Capture and verify Iceberg field-ID projection across schema changes."""

import argparse
import json
from pathlib import Path

from .layout import use_repository
from .run import EXIT, replay


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    commands = parser.add_subparsers(dest="operation", required=True)
    fixture = commands.add_parser("fixture", help="create a new local demonstration table", allow_abbrev=False)
    fixture.add_argument("--out", type=Path, required=True)
    fixture.add_argument("--repeat", type=int, default=1)
    spark = commands.add_parser("spark-fixture", help="create a local Spark SQL table", allow_abbrev=False)
    spark.add_argument("--out", type=Path, required=True)
    for name in ("capture", "replay"):
        cmd = commands.add_parser(name, allow_abbrev=False)
        cmd.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[4],
                         help="trusted workspace containing lean-iceberg")
        cmd.add_argument("--name-control", action="store_true",
                         help="include a deliberate name-only Parquet union")
        if name == "capture":
            for option in ("metadata", "query", "out"):
                cmd.add_argument("--" + option, type=Path, required=True)
            cmd.add_argument("--spark-python", type=Path, help="trusted LeanFactory Spark interpreter")
        else:
            cmd.add_argument("--input", type=Path, required=True)
            cmd.add_argument("--metadata", type=Path, help="also rescan and rehash the original local table")
            dest = cmd.add_mutually_exclusive_group(required=True)
            dest.add_argument("--out", type=Path, help="publish a new certificate directory")
            dest.add_argument("--verify", type=Path, help="regenerate and compare an existing directory")
    args = parser.parse_args()
    try:
        if args.operation == "fixture":
            from .fixture import build
            print(build(args.out, args.repeat))
            return 0
        if args.operation == "spark-fixture":
            from .spark_fixture import build
            print(build(args.out))
            return 0
        repo = use_repository(args.root)
        if args.operation == "capture":
            from .readers import capture
            result = capture(args.metadata, args.query, args.out, control=args.name_control,
                             spark_python=args.spark_python)
            print(json.dumps(result, sort_keys=True))
            return 0
        result = replay(repo, args.input, control=args.name_control, out=args.out,
                        verify=args.verify, metadata=args.metadata)
        print(json.dumps(result, sort_keys=True, ensure_ascii=False))
        return EXIT[result["status"]]
    except Exception as exc:
        parser.error(str(exc)[:2200])


if __name__ == "__main__":
    raise SystemExit(main())
