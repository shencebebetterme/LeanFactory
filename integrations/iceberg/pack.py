"""Package complete results or a missing-candidate notice into a portable batch."""

import argparse
from pathlib import Path

from .formats import (BATCH, PENDING, MAX_BATCH_BYTES, MAX_CHECK_BYTES, MAX_DOCUMENT, MAX_CASES,
                      check_batch, check_result, check_snapshot, decode, label, new_directory,
                      read, require, write)


def package(out, complete, waiting=()):
    checks = []
    entries = [*complete, *waiting]
    require(1 <= len(entries) <= MAX_CASES, f"expected 1..{MAX_CASES} cases")
    with new_directory(out) as directory:
        size = 0
        for entry in entries:
            name, frozen, before, *after = entry
            snapshot = check_snapshot(decode(read(Path(frozen))))
            baseline = check_result(decode(read(Path(before))), snapshot)
            if len(after) == 1:
                candidate = decode(read(Path(after[0])))
            else:
                engine, version = after
                candidate = dict(format=PENDING, engine=engine, version=version,
                                 binding=snapshot["binding"], reason="not-exported")
            pending = candidate.get("format") == PENDING
            check_result(candidate, snapshot, pending=pending)
            checks.append(dict(id=name, binding=snapshot["binding"],
                               baseline=label(baseline), candidate=label(candidate)))
            batch = dict(format=BATCH, checks=checks)
            check_batch(batch)  # Validate the identifier before it becomes a path component.
            folder = directory / name
            folder.mkdir()
            count = write(folder / "snapshot.json", snapshot, limit=MAX_DOCUMENT)
            count += write(folder / "baseline.json", baseline, limit=MAX_DOCUMENT)
            count += write(folder / ("pending.json" if pending else "candidate.json"), candidate, limit=MAX_DOCUMENT)
            require(count <= MAX_CHECK_BYTES, f"inputs for {name} exceed per-check byte limit")
            size += count
            require(size <= MAX_BATCH_BYTES, "batch too large")
        size += write(directory / "batch.json", batch)
        require(size <= MAX_BATCH_BYTES, "batch too large")


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--case", nargs=4, metavar=("ID", "SNAPSHOT", "BASELINE", "CANDIDATE"),
                        action="append", default=[])
    parser.add_argument("--waiting", nargs=5, metavar=("ID", "SNAPSHOT", "BASELINE", "ENGINE", "VERSION"),
                        action="append", default=[])
    args = parser.parse_args()
    try:
        package(args.out, args.case, args.waiting)
    except (ValueError, OSError, TypeError, KeyError, RecursionError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
