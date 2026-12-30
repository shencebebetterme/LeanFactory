"""Produce actual query files in the trusted reader environments for the local live test."""

from datetime import date
from decimal import Decimal
import json
from pathlib import Path
import sys
from urllib.parse import urlsplit

import pyarrow as pa

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
sys.path.insert(0, str(Path.cwd() / "scripts"))
from upgrade_format import typed, validate_snapshot

from integrations.iceberg.export import EXECUTION, KEY
from integrations.iceberg.formats import canonical, decode, digest, identical, read, require, write


def setup(work):
    from pyiceberg.catalog.sql import SqlCatalog
    from upgrade_fixture import write_table

    orders = write_table(work / "orders", 16)
    schema = pa.schema([
        ("desk", pa.string()), ("batch_id", pa.int64()), ("trade_date", pa.date32()),
        ("net", pa.decimal128(38, 6)), ("units", pa.int32()), ("approved", pa.bool_()),
    ])
    latest = dict(desk="spare", batch_id=14, trade_date=date(2025, 3, 1), net=Decimal("4.200000"),
                  units=7, approved=False)
    rows = [
        dict(desk="primary", batch_id=2**63 - 1, trade_date=date(2024, 2, 29),
             net=Decimal("12345678901234567890123456789012.340000"), units=2**31 - 1, approved=True),
        dict(desk="primary", batch_id=-(2**63), trade_date=date(1969, 12, 31),
             net=Decimal("-0.000001"), units=-(2**31), approved=False),
        dict(desk="primary", batch_id=9007199254740993, trade_date=None,
             net=Decimal("0.000000"), units=0, approved=None),
        dict(desk="primary", batch_id=None, trade_date=None, net=None, units=None, approved=None),
    ]
    catalog = SqlCatalog("fixture", uri="sqlite:///:memory:", warehouse=(work / "ledger").as_uri())
    try:
        catalog.create_namespace("ledger")
        table = catalog.create_table("ledger.settlements", schema=schema, properties={"format-version": "2"})
        table.append(pa.Table.from_pylist(rows, schema=schema))
        first = table.current_snapshot().snapshot_id
        table.append(pa.Table.from_pylist([latest], schema=schema))
        last = table.current_snapshot().snapshot_id
        meta = Path(urlsplit(table.metadata_location).path)
        require(first != last and meta.is_relative_to(work), "invalid ledger history")
        queries = dict(orders=(orders, decode(read(work / "orders/query.json"))))
        for name, sid, desk in (("settlements", first, "primary"), ("later", last, "primary"),
                                ("empty", first, "nobody")):
            query = dict(snapshotId=sid, columns=schema.names[1:],
                         predicates=[dict(column="desk", op="eq", value=desk)])
            queries[name] = meta, query
        return {key: dict(metadata=str(m), query=q) for key, (m, q) in queries.items()}
    finally:
        catalog.close()


def copy_parquet(metadata, query, types, out):
    import duckdb
    from duckdb_reader import load_extensions

    # COPY returns the count reported by DuckDB. No exported row passes through JSON here.
    args = [str(metadata), query["snapshotId"]]
    sql = "SELECT " + ", ".join('"' + name + '"' for name in query["columns"])
    sql += " FROM iceberg_scan(?, snapshot_from_id = ?)"
    terms = []
    for pred in query["predicates"]:
        op = {"eq": "= ?", "ge": ">= ?", "notNull": "IS NOT NULL"}[pred["op"]]
        name = pred["column"]
        terms.append('"' + name + '" ' + op)
        if pred["value"] is not None:
            args.append(typed(types[name], pred["value"]))
    sql += " WHERE " + " AND ".join(terms)
    config = {"threads": 1, "autoinstall_known_extensions": "false", "autoload_known_extensions": "false"}
    with duckdb.connect(config=config) as db:
        revision = load_extensions(db)
        path = str(out / "query.parquet").replace("'", "''")
        count, = db.execute(f"COPY ({sql}) TO '{path}' (FORMAT PARQUET, COMPRESSION ZSTD)", args).fetchone()
        return dict(engine="duckdb", version=duckdb.__version__ + "+iceberg." + revision,
                    rowCount=count, partCount=1)


def arrow(metadata, query, types):
    import pyiceberg
    from pyiceberg.expressions import And, EqualTo, GreaterThanOrEqual, NotNull
    from pyiceberg.table import StaticTable

    table = StaticTable.from_metadata(metadata.as_uri())
    require(table.snapshot_by_id(query["snapshotId"]) is not None, "unknown snapshot")
    predicates = []
    for p in query["predicates"]:
        op = {"eq": EqualTo, "ge": GreaterThanOrEqual, "notNull": NotNull}[p["op"]]
        argument = typed(types[p["column"]], p["value"])
        predicates.append(op(p["column"]) if argument is None else op(p["column"], argument))
    expr = And(*predicates) if len(predicates) > 1 else predicates[0]
    scan = table.scan(snapshot_id=query["snapshotId"], selected_fields=tuple(query["columns"]), row_filter=expr)
    result = scan.to_arrow()
    require(result.column_names == query["columns"], "engine changed projection order")
    return result, dict(engine="pyiceberg", version=pyiceberg.__version__ + "+arrow." + pa.__version__,
                        rowCount=result.num_rows)


def export(mode, metadata, snapshot, query, out):
    types = validate_snapshot(snapshot)
    require(identical(query, snapshot["query"]), "wrong plan")
    data = read(metadata)
    binding = snapshot["binding"]
    source = decode(data)
    require(digest(data) == binding["metadataSha256"] and source["table-uuid"] == binding["tableUuid"]
            and any(s["snapshot-id"] == query["snapshotId"] for s in source["snapshots"]), "wrong table")
    header = dict(format=EXECUTION, tableUuid=source["table-uuid"], snapshotId=query["snapshotId"],
                  metadataSha256=digest(data), inventorySha256=binding["inventorySha256"],
                  query=query, complete=True)
    out.mkdir()
    if mode == "parquet":
        header.update(copy_parquet(metadata, query, types, out))
    else:
        result, summary = arrow(metadata, query, types)
        parts = 2 if mode == "multipart" else 1
        header.update(**summary, partCount=parts)
        if mode == "multipart":
            # Two native stream exports. The producer receipt travels as separate data.
            for i, block in enumerate((result.slice(0, 4), result.slice(4))):
                with (out / f"part-{i}.arrows").open("xb") as f:
                    with pa.ipc.new_stream(f, block.schema) as writer:
                        writer.write_table(block, max_chunksize=3)
        else:
            enriched = result.replace_schema_metadata({**(result.schema.metadata or {}), KEY: canonical(header)})
            file, emit = ("query.arrow", pa.ipc.new_file) if mode == "file" else ("query.arrows", pa.ipc.new_stream)
            with (out / file).open("xb") as f:
                with emit(f, enriched.schema) as writer:
                    writer.write_table(enriched, max_chunksize=3)
    require(read(metadata) == data, "metadata changed during export")
    write(out / "execution.json", header)


if __name__ == "__main__":
    mode = sys.argv[1]
    if mode == "setup":
        print(json.dumps(setup(Path(sys.argv[2]))))
    else:
        require(mode in ("parquet", "file", "stream", "multipart"), "unknown test producer")
        metadata, frozen, query, out = map(Path, sys.argv[2:])
        export(mode, metadata, decode(read(frozen)), decode(read(query)), out)
