"""Own a disposable PyIceberg SQL catalog for the live test. Run in the reader venv."""

import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

import pyarrow as pa
from pyiceberg.catalog.sql import SqlCatalog


def emit(**kwargs):
    print(json.dumps(kwargs), flush=True)


def fixture(root):
    repo = Path.cwd()
    python = repo / ".venv/bin/python"
    catalog = SqlCatalog("demo", uri="sqlite:///" + str(root / "iceberg.sqlite"),
                         warehouse=(root / "warehouse").as_uri())
    try:
        catalog.create_namespace("analytics")
        for name, script, options, reader in [
            ("orders", "upgrade_fixture.py", ["--rows-per-file", "16"], "--reader"),
            ("returns", "equality_fixture.py", [], "--duckdb-reader"),
        ]:
            table = root / name
            subprocess.run([python, "-EB", repo / "scripts" / script, table, *options],
                           stdout=subprocess.DEVNULL, check=True, timeout=120)
            metadata = table / "metadata/v1.metadata.json"
            catalog.register_table("analytics." + name, metadata_location=metadata.as_uri())
            subprocess.run([python, "-EB", "scripts/upgrade.py", "--metadata", metadata,
                            "--query", table / "query.json", "--out", root / (name + "-legacy"),
                            reader, repo / ".venv/legacy/bin/python"],
                           stdout=subprocess.DEVNULL, check=True, timeout=300)
        emit(root=str(root))
        for line in sys.stdin:
            command = line.strip()
            table = catalog.load_table("analytics.orders")
            if command == "rewrite":
                with table.transaction() as tx:
                    tx.set_properties(probe="replaced")
            elif command == "append":
                row = dict(region="west", store_id=100, sku="tea", quantity=5, shipped=True)
                table.append(pa.Table.from_pylist([row], schema=table.schema().as_arrow()))
            else:
                raise ValueError("unknown fixture transition")
            emit(head=table.current_snapshot().snapshot_id)
    finally:
        catalog.close()


if __name__ == "__main__":
    with TemporaryDirectory() as tmp:
        fixture(Path(tmp).resolve())
