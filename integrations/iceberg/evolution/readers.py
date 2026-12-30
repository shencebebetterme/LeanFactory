"""Observe actual reader outputs on an explicit immutable snapshot."""

from pathlib import Path
import subprocess

from ..formats import RESULT, decode, identical, new_directory, read, require, write
from . import archive
from .source import freeze_current


def by_name(root, snapshot, types):
    """Deliberately bypass Iceberg using DuckDB's real name-only Parquet union."""
    import duckdb
    from upgrade_format import typed, wire

    q = snapshot["query"]
    # Names and operands have passed the same restrictions as the Iceberg query.
    paths = [str(root / f["path"]) for f in snapshot["inventory"]["files"]]
    projected = ", ".join('"' + name + '"' for name in q["columns"])
    sql = "SELECT " + projected + " FROM read_parquet(?, union_by_name=true, hive_partitioning=false)"
    operators = dict(eq="= ?", lt="< ?", le="<= ?", gt="> ?", ge=">= ?", isNull="IS NULL", notNull="IS NOT NULL")
    predicates, args = [], [paths]
    for p in q["predicates"]:
        name = p["column"]
        predicates.append('"' + name + '" ' + operators[p["op"]])
        if p["value"] is not None:
            args.append(typed(types[name], p["value"]))
    if predicates:
        sql += " WHERE " + " AND ".join(predicates)
    config = dict(threads=1, autoinstall_known_extensions=False, autoload_known_extensions=False)
    with duckdb.connect(config=config) as db:
        rows = db.execute(sql, args)
        require([c[0] for c in rows.description] == q["columns"], "control projection mismatch")
        output = [[wire(x) for x in r] for r in rows.fetchall()]
    return dict(engine="duckdb-parquet-union-by-name", version=duckdb.__version__, rows=output)


def spark(python, meta, snapshot, stage):
    # The optional JVM adapter verifies all artifact digests before and after collection.
    input_file, result = stage / "spark-input.json", stage / "spark-output.json"
    write(input_file, snapshot, limit=64 << 20)
    proc = subprocess.run([
        str(python.absolute()), "-EB", "-m", "integrations.iceberg.spark_export",
        "--runtime", "1.10.2", "--mode", "row", "--metadata", str(meta),
        "--snapshot", str(input_file), "--out", str(result),
    ], cwd=Path(__file__).resolve().parents[3], capture_output=True, timeout=300)
    require(proc.returncode == 0, "incomplete Spark measurement: " + proc.stderr.decode(errors="replace")[-1000:])
    measured = decode(read(result))
    input_file.unlink()
    result.unlink()
    return measured


def capture(metadata, query_path, out, *, control=False, spark_python=None):
    from duckdb_reader import collect as duckdb_query
    from freeze import assert_unchanged
    from upgrade_reader import collect as pyiceberg_query

    q = decode(read(query_path))
    meta, snapshot, layout = freeze_current(metadata, q, control=control)
    root = meta.parent.parent
    columns = {c["name"]: c["type"] for c in snapshot["inventory"]["columns"]}
    binding = snapshot["binding"]
    observations = {}

    def store(key, measured):
        observations[key] = dict(format=RESULT, binding=binding, columns=q["columns"], **measured)
        assert_unchanged(root, snapshot)

    with new_directory(out, root) as stage:
        store("pyiceberg", pyiceberg_query(meta, q, columns, binding))
        store("duckdb", duckdb_query(meta, q, columns))
        if spark_python is not None:
            observations["spark"] = spark(spark_python, meta, snapshot, stage)
            assert_unchanged(root, snapshot)
        if control:
            store("by-name", by_name(root, snapshot, columns))
        archive.save(stage, snapshot, layout, observations)
        archive.load(stage)
        assert_unchanged(root, snapshot)
    return dict(captured=True, binding=binding, rows={k: len(obs["rows"]) for k, obs in observations.items()})


def recheck(metadata, snapshot, folder):
    """Recompute the full physical layout and normalized inventory from source files."""
    previous = decode(read(folder / "layout.json"))
    _, current, layout = freeze_current(metadata, snapshot["query"], control=(folder / "by-name.json").exists())
    require(identical(snapshot, current) and identical(previous, layout), "source bytes or layout changed")
