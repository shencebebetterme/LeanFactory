"""A missing Flink cut cannot be discharged by four successful reads of the same query."""

from pathlib import Path
import subprocess

from ..formats import PENDING, decode, label, read, require, rows_digest
from ..pack import package
from ..run import process
from ..runtimes import SPARK
from .driver import ENGINE, VERSION


SAMPLE = Path(__file__).resolve().parent / "sample" / "mixed"
SPARK_READS = [(mode, v) for mode in ("row", "vectorized") for v in ("1.9.2", "1.10.2")]
EXPECTED_ROWS = "83225e4e3d699b02b986f6c7034f07f6ef6b857b42b1b9a495b7f5925e5ff6ea"


def spark_file(folder, mode, version):
    return folder / f"{mode}-{version}.json"


def capture_spark(python, metadata, folder):
    # Each connector gets a new JVM. Keep the venv entry point even if it is a symlink.
    for mode, version in SPARK_READS:
        subprocess.run([python.absolute(), "-EB", "-m", "integrations.iceberg.spark_export",
                        "--runtime", version, "--mode", mode, "--metadata", metadata,
                        "--snapshot", folder / "snapshot.json", "--out", spark_file(folder, mode, version)],
                       cwd=Path(__file__).resolve().parents[3], timeout=450, check=True)


def stage(out, folder=SAMPLE):
    snapshot = folder / "snapshot.json"
    duck = folder / "duckdb.json"
    jobs = []
    for mode, version in SPARK_READS:
        result = spark_file(folder, mode, version)
        require(label(decode(read(result))) == dict(engine=f"spark-iceberg-{mode}", version=f"{SPARK}+{version}"),
                "unexpected Spark identity for " + result.name)
        jobs.append(("spark-" + result.stem.replace(".", "-"), snapshot, duck, result))
    notice = folder / "flink.json"
    job = decode(read(notice))
    require(job["format"] == PENDING and label(job) == dict(engine=ENGINE, version=VERSION)
            and job["reason"] == "not-exported", "expected the missing Flink cut")
    package(out, [*jobs, ("flink-mixed", snapshot, duck, notice)])


def check(root, folder, work):
    stage(work / "required", folder)
    report = process(work / "required", work / "required-proof", root)
    checks = report["details"]["checks"]
    physical = decode(read(folder / "snapshot.json"))["inventory"]
    require(len(checks) == 5 and sum(len(f["rows"]) for f in physical["files"]) == 27
            and physical["specId"] == 0 and {d["specId"] for d in physical["equalityDeletes"]} == {0, 1},
            "expected the mixed-spec query")
    require(rows_digest(decode(read(folder / "duckdb.json"))["rows"]) == EXPECTED_ROWS,
            "unexpected mixed-spec result")
    for c in checks:
        require(c["binding"] == checks[0]["binding"] and c["expectedRows"] == 17
                and c["baseline"]["engine"] == "duckdb" and c["baseline"]["rowsSHA256"] == EXPECTED_ROWS
                and c["baseline"]["accepted"], "DuckDB baseline changed")
    require(all(c["status"] == "accepted" and c["candidate"]["rowsSHA256"] == EXPECTED_ROWS for c in checks[:-1])
            and checks[-1]["status"] == report["status"] == "pending"
            and checks[-1]["candidate"]["accepted"] is None and "snapshots" not in report,
            "required Flink result was omitted or substituted")
    print(report["summary"], "The Spark results all match DuckDB. The Flink cut is still required.")
