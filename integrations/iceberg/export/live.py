"""Create real table commits, export native engine files and verify them with Lean."""

import argparse
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

from ..formats import canonical, decode, new_directory, read, require, write

HERE = Path(__file__).resolve().parent
HUB = HERE.parents[2]
COMMAND = [sys.executable, "-EBS", "-m", "integrations.iceberg.export"]


def invoke(cwd, command, expected=0):
    job = subprocess.run(command, cwd=cwd, capture_output=True, timeout=600)
    require(job.returncode == expected, f"expected {expected}, got {job.returncode}. {job.stderr[-1250:]!r}")
    return job.stdout


def capture(root, dest, work):
    repo = root / "lean-iceberg"

    def producer(mode, *args):
        python = repo / (".venv/legacy/bin/python" if mode == "multipart" else ".venv/bin/python")
        return invoke(repo, [python, "-IB", HERE / "producer.py", mode, *args])

    plans = decode(producer("setup", work))
    sample = dest / "sample"
    sample.mkdir()
    observations = {}
    for name in ("orders", "settlements", "later", "empty"):
        target = sample / name
        target.mkdir()
        meta = Path(plans[name]["metadata"])
        require(meta.is_relative_to(work), "fixture metadata outside workspace")
        query = work / f"{name}.json"
        write(query, plans[name]["query"])
        freeze = [repo / ".venv/bin/python", "-EB", "scripts/upgrade.py", "--metadata", meta, "--query", query]
        raw = work / (name + "-snapshot")
        invoke(repo, [*freeze, "--freeze-only", "--out", raw])
        frozen = target / "snapshot.json"
        shutil.copyfile(raw / "snapshot.json", frozen)
        duck = work / (name + "-duckdb")
        producer("parquet", meta, frozen, query, duck)
        invoke(HUB, [*COMMAND, "record", "--root", root, "--execution", duck / "execution.json",
                     "--files", duck / "query.parquet", "--out", target / "duckdb"])
        python = work / (name + "-pyiceberg")
        stream = name == "empty"
        producer("stream" if stream else "file", meta, frozen, query, python)
        suffix = ".arrows" if stream else ".arrow"
        candidate = target / ("pyiceberg" + suffix)
        shutil.copyfile(python / ("query" + suffix), candidate)
        compare = [*COMMAND, "verify", "--root", root, "--snapshot", frozen, "--id", name,
                   "--baseline", target / "duckdb", "--candidate"]
        invoke(HUB, [*compare, candidate, "--out", dest / name])
        item, = decode(read(dest / name / "report/result.json"))["details"]["checks"]
        observations[name] = dict(expected=item["expectedRows"], rowsSHA256=item["candidate"]["rowsSHA256"],
                                  status=item["status"])
        if name == "orders":
            old = work / "orders-old"
            producer("multipart", meta, frozen, query, old)
            invoke(HUB, [*COMMAND, "record", "--root", root, "--execution", old / "execution.json",
                         "--files", old / "part-0.arrows", old / "part-1.arrows", "--out", target / "legacy"])
            invoke(HUB, [*compare, target / "legacy", "--out", dest / "regression"], 1)
            bad, = decode(read(dest / "regression/report/result.json"))["details"]["checks"]
            observations["legacy"] = dict(observed=bad["candidate"]["observedRows"],
                                          status=bad["status"], decision=bad["decision"])
        invoke(repo, [*freeze, "--recheck", frozen])
    a, b = observations["settlements"], observations["later"]
    require(a == b and a["expected"] == 4 and observations["orders"]["expected"] == 9
            and observations["empty"]["expected"] == 0 and observations["legacy"]["observed"] == 10,
            "unexpected native results")
    base = sample / "settlements"
    invalid = dest / "mismatch"
    invoke(HUB, [*COMMAND, "verify", "--root", root, "--snapshot", base / "snapshot.json",
                 "--baseline", base / "duckdb", "--candidate", sample / "later/pyiceberg.arrow",
                 "--out", invalid], 2)
    require(not invalid.exists(), "different snapshots with equal results were accepted")
    observations["crossSnapshot"] = "invalid"
    write(sample / "measurement.json", observations)
    return observations


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    with new_directory(args.out) as dest, TemporaryDirectory() as tmp:
        report = capture(args.root.resolve(strict=True), dest, Path(tmp).resolve())
    print(canonical(report).decode())


if __name__ == "__main__":
    main()
