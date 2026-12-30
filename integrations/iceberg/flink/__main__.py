"""Measure a pinned Iceberg snapshot with a local Flink 1.20 bounded job."""

import argparse
import os
from pathlib import Path

from .driver import capture


def main():
    cli = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    for option in ("metadata", "snapshot", "cache", "java", "out"):
        cli.add_argument("--" + option, type=Path, required=True)
    cli.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[4],
                     help="trusted workspace containing lean-iceberg")
    cli.add_argument("--scratch", type=Path, default=Path(os.environ.get("TMPDIR", "/tmp")))
    cli.add_argument("--evolution", action="store_true", help="use the separate append-only field-ID profile")
    args = cli.parse_args()
    try:
        receipt = capture(**vars(args))
    except Exception as exc:
        cli.error(str(exc)[:1600])
    print(f"Flink job {receipt['jobId']} completed with {receipt['rows']} rows "
          f"on snapshot {receipt['snapshotId']}.")


if __name__ == "__main__":
    main()
