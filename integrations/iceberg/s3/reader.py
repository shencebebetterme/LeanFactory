"""Run one pinned engine with its native S3 client against a private loopback relay."""

import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path.cwd() / "scripts"))
from upgrade_format import query_shape, typed, wire
from verify import require


def duck(request):
    import duckdb
    from duckdb_reader import load_extensions

    q, types = request["query"], request["types"]
    config = {"threads": 1, "autoinstall_known_extensions": "false", "autoload_known_extensions": "false"}
    with duckdb.connect(config=config) as db:
        revision = load_extensions(db)
        db.execute("SET allow_persistent_secrets=false")
        # Keep all native HTTP requests on the relay. Only the relay has upstream credentials.
        db.execute("SET s3_endpoint=?", [f"127.0.0.1:{request['port']}"])
        db.execute("SET s3_region='us-east-1'")
        db.execute("SET s3_access_key_id='local-reader'")
        db.execute("SET s3_secret_access_key='local-only'")
        db.execute("SET s3_session_token=?", [request["token"]])
        db.execute("SET s3_url_style='path'")
        db.execute("SET s3_use_ssl=false")
        db.execute("SET allowed_directories=?", [[request["root"] + "/"]])
        db.execute("SET enable_external_access=false")
        args = [request["metadata"], q["snapshotId"]]
        # query_shape checks every projected and predicate identifier.
        sql = ("SELECT " + ", ".join('"' + col + '"' for col in q["columns"])
               + " FROM iceberg_scan(?, snapshot_from_id = ?)")
        ops = dict(eq="= ?", lt="< ?", le="<= ?", gt="> ?", ge=">= ?", isNull="IS NULL", notNull="IS NOT NULL")
        terms = []
        for p in q["predicates"]:
            name = p["column"]
            terms.append('"' + name + '" ' + ops[p["op"]])
            if p["value"] is not None:
                args.append(typed(types[name], p["value"]))
        if terms:
            sql += " WHERE " + " AND ".join(terms)
        result = db.execute(sql, args)
        require([col[0] for col in result.description] == q["columns"], "wrong DuckDB projection")
        rows = [[wire(v) for v in row] for row in result.fetchall()]
        return dict(engine="duckdb", version=duckdb.__version__ + "+iceberg." + revision, rows=rows)


def iceberg(request):
    import pyarrow
    import pyiceberg
    from pyiceberg.catalog.noop import NoopCatalog
    from pyiceberg.expressions import (
        AlwaysTrue, And, EqualTo, GreaterThan, GreaterThanOrEqual, IsNull, LessThan, LessThanOrEqual, NotNull,
    )
    from pyiceberg.io.pyarrow import PyArrowFileIO
    from pyiceberg.serializers import FromInputFile
    from pyiceberg.table import StaticTable

    uri, q = request["metadata"], request["query"]
    # Construct a fixed IO instance. Table properties never select a filesystem or endpoint.
    io = PyArrowFileIO({"s3.endpoint": f"http://127.0.0.1:{request['port']}", "s3.region": "us-east-1",
                        "s3.access-key-id": "local-reader", "s3.secret-access-key": "local-only",
                        "s3.session-token": request["token"]})
    metadata = FromInputFile.table_metadata(io.new_input(uri))
    table = StaticTable(identifier=("static-table", uri), metadata_location=uri, io=io,
                        metadata=metadata, catalog=NoopCatalog("static-table"))
    require(str(metadata.table_uuid) == request["uuid"] and table.snapshot_by_id(q["snapshotId"]) is not None,
            "wrong PyIceberg table or snapshot")
    filters = []
    ops = dict(eq=EqualTo, lt=LessThan, le=LessThanOrEqual, gt=GreaterThan, ge=GreaterThanOrEqual,
               isNull=IsNull, notNull=NotNull)
    for p in q["predicates"]:
        name, op = p["column"], ops[p["op"]]
        value = typed(request["types"][name], p["value"])
        filters.append(op(name) if value is None else op(name, value))
    expr = And(*filters) if len(filters) > 1 else filters[0] if filters else AlwaysTrue()
    scan = table.scan(snapshot_id=q["snapshotId"], selected_fields=tuple(q["columns"]), row_filter=expr)
    try:
        result = scan.to_arrow()
    except (ValueError, NotImplementedError) as exc:
        if not request["equality"] or "support equality deletes" not in str(exc):
            raise
        result = None
    if result is None or (request["equality"] and pyiceberg.__version__ in ("0.10.0", "0.12.0")):
        return dict(engine="pyiceberg", version=pyiceberg.__version__, reason="equality-deletes-unsupported")
    require(set(result.column_names) == set(q["columns"]) and len(result.column_names) == len(q["columns"]),
            "wrong PyIceberg projection")
    return dict(engine="pyiceberg", version=pyiceberg.__version__ + "+arrow." + pyarrow.__version__,
                rows=[[wire(row[c]) for c in q["columns"]] for row in result.to_pylist()])


if __name__ == "__main__":
    request = json.load(sys.stdin)
    query_shape(request["query"])
    require(type(request["port"]) is int and 0 < request["port"] < 65536, "invalid relay port")
    require(request["root"].startswith("s3://") and request["metadata"].startswith(request["root"] + "/metadata/")
            and request["metadata"].endswith(".metadata.json"), "invalid table root")
    print(json.dumps({"duckdb": duck, "pyiceberg": iceberg}[request["engine"]](request), allow_nan=False))
