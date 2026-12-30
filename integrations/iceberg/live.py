"""Re-record two local v2 tables and all Spark, DuckDB and PyIceberg observations."""

import argparse
from datetime import date
from decimal import Decimal
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

from .formats import (PENDING, canonical, check_result, check_snapshot, decode, new_directory, read,
                      require, rows_digest, write)
from .pack import package
from .spark_export import capture, local_session

HERE = Path(__file__).resolve().parent
HUB = HERE.parents[1]
OLD = "1.9.2"
NEW = "1.10.2"


def settlements(session, work):
    """Use a real Hadoop catalog and DataFrameWriterV2 for two commits."""
    from pyspark.sql import functions as F
    from pyspark.sql.types import DecimalType

    warehouse = work / "warehouse"
    session.conf.set("spark.sql.catalog.audit", "org.apache.iceberg.spark.SparkCatalog")
    session.conf.set("spark.sql.catalog.audit.type", "hadoop")
    session.conf.set("spark.sql.catalog.audit.warehouse", warehouse.as_uri())
    idx = F.col("id")
    data = session.range(8, numPartitions=1).select(
        F.when((idx % 2) == 0, F.lit("us")).otherwise(F.lit("eu")).alias("desk"),
        (idx + 9007199254740993).alias("batch_id"),
        F.when(idx < 5, F.lit(date(2025, 5, 25))).otherwise(F.lit(date(2025, 5, 26))).alias("trade_date"),
        F.when(idx != 4, F.lit(Decimal("1234567890123456.70"))).cast(DecimalType(20, 2)).alias("net"),
    )
    name = "audit.finance.settlements"
    (data.writeTo(name).using("iceberg").partitionedBy(F.col("desk"))
     .tableProperty("format-version", "2").create())
    data.writeTo(name).append()
    path = warehouse / "finance/settlements/metadata/v2.metadata.json"
    meta = decode(read(path))
    first, second = meta["snapshots"]
    require(first["snapshot-id"] == second["parent-snapshot-id"] and
            second["snapshot-id"] == meta["current-snapshot-id"], "unexpected settlement history")
    query = dict(columns=["batch_id", "trade_date", "net"], predicates=[
        dict(column="desk", op="eq", value="us"),
        dict(column="trade_date", op="ge", value="2025-05-25"),
        dict(column="net", op="ge", value="1000000000000000.00"),
    ])
    write(work / "settlements.json", dict(**query, snapshotId=first["snapshot-id"]))
    write(work / "latest.json", dict(**query, snapshotId=second["snapshot-id"]))
    return path


def invoke(cwd, command, expected=0):
    proc = subprocess.run(command, cwd=cwd, capture_output=True, timeout=600)
    if proc.returncode != expected:
        why = (proc.stderr or proc.stdout).decode("utf-8", "replace")[-1800:]
        name = command[3] if command[2] == "-m" else Path(command[2]).name
        raise ValueError(f"{name} expected {expected}, got {proc.returncode}. {why}")
    return proc.stdout


def freeze(repo, name, metadata, query, work):
    source = work / name
    args = [repo / ".venv/bin/python", "-B", "scripts/upgrade.py",
            "--metadata", metadata, "--query", query]
    extra = ["--reader", repo / ".venv/legacy/bin/python"] if name == "orders" else []
    invoke(repo, args + ["--out", source, *extra])
    return source, check_snapshot(decode(read(source / "snapshot.json"))), args


def candidate(metadata, source, mode="row"):
    path = source / f"spark-{mode}.json"
    invoke(HUB, [sys.executable, "-B", "-m", "integrations.iceberg.spark_export", "--runtime", NEW,
                 "--mode", mode, "--metadata", metadata, "--snapshot", source / "snapshot.json",
                 "--out", path], 3 if mode == "vectorized" else 0)
    return path


def recapture(root, out):
    repo = root.resolve(strict=True) / "lean-iceberg"
    with TemporaryDirectory() as scratch, new_directory(out) as dest:
        work = Path(scratch).resolve()
        records = dest / "recordings"
        records.mkdir()
        orders = work / "orders-table"
        invoke(repo, [repo / ".venv/bin/python", "-B", "scripts/upgrade_fixture.py", orders,
                      "--rows-per-file", "16"])
        recordings = {}
        with local_session(OLD) as session:
            warehouse = settlements(session, work)
            for name, metadata, q in [
                ("orders", orders / "metadata/v1.metadata.json", orders / "query.json"),
                ("settlements", warehouse, work / "settlements.json"),
                ("latest", warehouse, work / "latest.json"),
            ]:
                source, snapshot, recheck = freeze(repo, name, metadata, q, work)
                baseline = capture(session, metadata, snapshot, "row")
                require(len(baseline["rows"]) == {"orders": 9, "settlements": 3, "latest": 6}[name],
                        "unexpected Spark baseline row count")
                write(source / "baseline.json", baseline)
                for label in ("duckdb", "pyiceberg"):
                    other = check_result(decode(read(source / f"{label}.json")), snapshot)
                    require(rows_digest(other["rows"]) == rows_digest(baseline["rows"]),
                            "unexpected discrepancy in current readers")
                    if name != "latest":
                        write(records / f"{name}-{label}.json", other)
                if name == "orders":
                    legacy = check_result(decode(read(source / "candidate.json")), snapshot)
                    require(legacy["rows"].count(["tea", 5, True]) == 4 and len(legacy["rows"]) == 10,
                            "historical reader did not expose the expected extra tea order")
                    write(records / "orders-legacy.json", legacy)
                recordings[name] = metadata, source, recheck

        # Separate JVMs ensure Spark cannot reuse the earlier Iceberg class loader.
        checks = []
        for name, (metadata, source, recheck) in recordings.items():
            path = candidate(metadata, source)
            observation = decode(read(path))
            baseline = decode(read(source / "baseline.json"))
            require(rows_digest(observation["rows"]) == rows_digest(baseline["rows"]),
                    "Spark connector release changed the measured answer")
            if name == "latest":
                write(records / "settlements-latest.json", observation)
                write(records / "latest-snapshot.json", decode(read(source / "snapshot.json")))
            else:
                checks.append((name, source / "snapshot.json", source / "baseline.json", path))
            if name == "orders":
                pending = decode(read(candidate(metadata, source, "vectorized")))
                require(pending["format"] == PENDING and pending["reason"] == "vectorized-boolean-rle",
                        "expected the boolean RLE interruption")
                write(records / "orders-vectorized.json", pending)
            invoke(repo, recheck + ["--recheck", source / "snapshot.json"])
        package(dest / "sample", checks)


def lineitem(root, out):
    """Measure the same larger query through two independent reader pairs."""
    from .run import process

    repo = root.resolve(strict=True) / "lean-iceberg"
    with TemporaryDirectory() as scratch, new_directory(out) as dest:
        work = Path(scratch).resolve()
        table = work / "dbgen"
        output = invoke(repo, [repo / ".venv/bin/python", "-B", "scripts/lineitem.py", table])
        metadata = Path(output.decode("utf-8").strip()).resolve(strict=True)
        require(metadata.is_relative_to(table), "lineitem table outside the temporary warehouse")
        source, snapshot, recheck = freeze(repo, "lineitem", metadata, table / "query.json", work)
        with local_session(OLD) as session:
            baseline = capture(session, metadata, snapshot, "row")
        write(source / "baseline.json", baseline)
        new = candidate(metadata, source)
        frozen = source / "snapshot.json"
        package(dest / "input", [
            ("spark", frozen, source / "baseline.json", new),
            ("independent", frozen, source / "duckdb.json", source / "pyiceberg.json"),
        ])
        invoke(repo, recheck + ["--recheck", frozen])
        report = process(dest / "input", dest / "report", root)
        require(report["status"] == "accepted" and len(report["snapshots"]) == 1,
                "the two engine pairs disagree")
        physical = sum(len(f["rows"]) for f in snapshot["inventory"]["files"])
        rows = baseline["rows"]
        metrics = dict(physicalRows=physical, observedRows=len(rows), distinctRows=len(set(map(canonical, rows))),
                       rowsSHA256=report["snapshots"][0]["rowsSHA256"])
        write(dest / "measurement.json", metrics)
        return metrics


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--lineitem", action="store_true", help="run a larger four-reader comparison instead")
    args = parser.parse_args()
    try:
        if args.lineitem:
            print(canonical(lineitem(args.root, args.out)).decode())
            return
        recapture(args.root, args.out)
    except Exception as exc:
        parser.error(str(exc)[:2400])
    print("Recorded two connector versions, two PyIceberg versions, DuckDB and a vectorized read interruption.")


if __name__ == "__main__":
    main()
