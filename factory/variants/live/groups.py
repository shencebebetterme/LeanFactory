"""Compare full and manually selected PyArrow groups in DuckDB and DataFusion.

nativeIds comes from a separate DataFusion query on the original file.
nativeLeafGroups describes another execution of its scan leaf. Neither
execution receives the manual selection or the simulated missing statistics.
"""
from datetime import datetime, timedelta
from hashlib import sha256
from pathlib import Path

import datafusion as df
import duckdb
import pyarrow as pa
import pyarrow.parquet as pq


TAGS = {"keep-twins", "drop-twins", "keep-overnight", "drop-overnight",
        "keep-unknown", "drop-unknown", "at-cutoff", "past-cutoff"}

# Group, local row and replacement timestamp. The original file stays intact.
WITNESSES = {"drop-overnight": (1, 1, 86_400_000_000), "drop-unknown": (2, 0, 0)}


def _rows(table):
    ids = table["id"].to_pylist()
    stamps = table["ts"].cast(pa.int64()).to_pylist()
    return [[i, x] for i, x in zip(ids, stamps, strict=True)]


def _query(q):
    # Build SQL only from typed parameters. Never execute supplied SQL text.
    cutoff, target, guard = q["beforeUs"], q["atUs"], q["guard"]
    if (type(cutoff) is not int or not -(2**63) <= cutoff < 2**63 or
            type(target) is not int or not 0 <= target < 86_400_000_000 or guard not in ("raw", "time")):
        raise ValueError("Invalid timestamp query")
    clock = (datetime(1970, 1, 1) + timedelta(microseconds=target)).time()
    date = f"ts < arrow_cast({cutoff}, 'Timestamp(Microsecond, None)')"
    time = ("arrow_cast(ts, 'Time64(Nanosecond)') = "
            f"arrow_cast('{clock.isoformat(timespec='microseconds')}', 'Time64(Nanosecond)')")
    where = f"({date}) IS TRUE AND {time}" if guard == "raw" else f"{date} AND ({time}) IS TRUE"
    return f"SELECT id, ts FROM logs WHERE {where} ORDER BY id", [cutoff, clock]


def _native(path, sql, groups):
    config = (df.SessionConfig().with_target_partitions(1).with_parquet_pruning(True)
              .set("datafusion.execution.parquet.enable_page_index", "false")
              .set("datafusion.execution.parquet.pushdown_filters", "false")
              .set("datafusion.execution.collect_statistics", "false"))
    ctx = df.SessionContext(config)
    ctx.register_parquet("logs", str(path), parquet_pruning=True)
    leaf = ctx.sql(sql).execution_plan()
    while leaf.children():
        leaf, = leaf.children()
    if not leaf.display().startswith("DataSourceExec:") or leaf.partition_count != 1:
        raise ValueError("Unexpected DataFusion scan")
    ids = [i for b in ctx.execute(leaf, 0) for i in b.to_pyarrow().column("id").to_pylist()]
    kept = [i for i, group in enumerate(groups) if group["offset"] in ids]
    if ids != [r[0] for i in kept for r in groups[i]["rows"]]:
        raise ValueError("Native leaf did not emit complete ordered groups")
    return kept, ctx.sql(sql).to_arrow_table()["id"].to_pylist()


def _witness(table, doc, change, evaluate, full):
    group, local, value = change
    g = doc["groups"][group]
    row = g["rows"][local][0]
    if row != g["offset"] + local or group in doc["kept"] or row in full:
        raise ValueError("Witness must replace an unmatched row in a skipped group")
    stamps = table["ts"].cast(pa.int64()).to_pylist()
    stamps[row] = value
    changed = stamps[g["offset"]:g["offset"] + len(g["rows"])]
    values = [x for x in changed if x is not None]
    # Preserve every disclosed statistic. For the all-NULL group, both its
    # count and bounds were withheld from the hypothetical pruning decision.
    if ((g["bounds"] is not None and [min(values), max(values)] != g["bounds"]) or
            (g["nullCount"] is not None and changed.count(None) != g["nullCount"])):
        raise ValueError("Witness changes a disclosed statistic")
    alternate = table.set_column(1, "ts", pa.array(stamps, type=pa.timestamp("us")))
    found = evaluate(alternate)
    if found != sorted([*full, row]):
        raise ValueError("Replacement must add exactly one matching row")
    return dict(group=group, id=row, timestampUs=value, fullIds=found)


def _measure(tag, doc, path, file, table, db):
    sql, params = _query(doc["query"])
    if sql != doc["sql"] or len(doc["groups"]) != file.num_row_groups:
        raise ValueError(f"{tag} query or group layout differs")
    start = 0
    for i, group in enumerate(doc["groups"]):
        meta = file.metadata.row_group(i)
        stats = meta.column(1).statistics
        bounds = [stats.min_raw, stats.max_raw] if stats.has_min_max else None
        hide = tag in ("keep-unknown", "drop-unknown") and stats.null_count == meta.num_rows
        expected = dict(index=i, offset=start, rows=_rows(table.slice(start, meta.num_rows)),
                        bounds=bounds, nullCount=None if hide else stats.null_count)
        if expected != group:
            raise ValueError(f"{tag} group {i} differs from Parquet")
        start += meta.num_rows

    def evaluate(data):
        db.register("decoded", data)
        rows = db.execute("SELECT id FROM decoded WHERE epoch_us(ts) < ? "
                          "AND CAST(ts AS TIME) = ? ORDER BY id", params).fetchall()
        ctx = df.SessionContext(df.SessionConfig().with_target_partitions(1))
        ctx.register_record_batches("logs", [data.to_batches()])
        ids = ctx.sql(sql).to_arrow_table()["id"].to_pylist()
        if ids != [i for i, in rows]:
            raise ValueError(f"{tag} DataFusion and DuckDB disagree")
        return ids

    selected = file.read_row_groups(doc["kept"])
    if _rows(selected) != doc["leaf"]["rows"]:
        raise ValueError(f"{tag} manual scan differs from recorded rows")
    if (doc["leaf"]["outputRows"] != selected.num_rows or doc["filtered"]["outputRows"] != selected.num_rows
            or doc["unpruned"]["outputRows"] != table.num_rows):
        raise ValueError(f"{tag} scan counts disagree with Parquet")
    full, manual = evaluate(table), evaluate(selected)
    if full != doc["duck"] or full != doc["unpruned"]["ids"] or manual != doc["filtered"]["ids"]:
        raise ValueError(f"{tag} unexpected filter result")
    kept, native = _native(path, sql, doc["groups"])
    if native != evaluate(file.read_row_groups(kept)):
        raise ValueError(f"{tag} native query and separate leaf execution disagree")
    result = dict(fullIds=full, manualRows=selected.num_rows, manualIds=manual,
                  nativeLeafGroups=kept, nativeIds=native)
    if tag in WITNESSES:
        if manual != full:
            raise ValueError(f"{tag} already lost rows before the witness edit")
        result["witness"] = _witness(table, doc, WITNESSES[tag], evaluate, full)
    return result


def run(project: Path, records: dict[str, dict]) -> dict:
    if set(records) != TAGS:
        raise ValueError("Expected all eight group variants")
    path = (project / "examples/groups.parquet").resolve()
    source = dict(sha256=sha256(path.read_bytes()).hexdigest(), pyarrow=pa.__version__,
                  datafusion=df.__version__, duckdb=duckdb.__version__)
    if any(doc["source"] != source for doc in records.values()):
        raise ValueError("Parquet digest or engine versions differ from the capture")
    with pq.ParquetFile(path) as file, duckdb.connect(config={"threads": 1}) as db:
        table = file.read()
        return {tag: _measure(tag, doc, path, file, table, db) for tag, doc in sorted(records.items())}
