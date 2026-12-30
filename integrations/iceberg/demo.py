"""Build an offline review case from archived reader observations."""

import argparse
from pathlib import Path

from .formats import decode, read, write
from .pack import package

HERE = Path(__file__).resolve().parent
EQUALITY = {"equality": "spark", "equality-regression": "duckdb-legacy", "equality-pending": "pyiceberg"}
EXITS = {"accepted": 0, "cross": 0, "regression": 1, "repair": 1, "pending": 3, "invalid": 2,
         "equality": 0, "equality-regression": 1, "equality-pending": 3}


def build(folder, scenario, out, catalog=HERE / "catalog_cases"):
    if scenario in EQUALITY:
        package(out, [("returns", catalog / "snapshot.json", catalog / "duckdb.json",
                       catalog / (EQUALITY[scenario] + ".json"))])
        return
    sample = folder / "sample"
    recordings = folder / "recordings"
    checks = []
    for name in ("orders", "settlements"):
        source = sample / name
        before, after = source / "baseline.json", source / "candidate.json"
        if scenario == "cross":
            before, after = recordings / f"{name}-duckdb.json", recordings / f"{name}-pyiceberg.json"
        if name == "orders":
            if scenario == "regression":
                after = recordings / "orders-legacy.json"
            if scenario == "repair":
                before = recordings / "orders-legacy.json"
            if scenario == "pending":
                after = recordings / "orders-vectorized.json"
        checks.append((name, source / "snapshot.json", before, after))
    package(out, checks)
    if scenario == "invalid":
        # A real observation of the next snapshot, paired with the wrong frozen one.
        later = decode(read(recordings / "settlements-latest.json"))
        target = out / "settlements/candidate.json"
        target.unlink()
        write(target, later)


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--scenario", choices=EXITS, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    try:
        build(HERE, args.scenario, args.out)
    except (OSError, TypeError, KeyError, ValueError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
