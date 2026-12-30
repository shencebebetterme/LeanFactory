"""Write a local append-only table using the public PyIceberg SQL catalog API."""

from pathlib import Path
from urllib.parse import urlsplit

from ..formats import require, write


def build(directory, repeat=1):
    import pyarrow as pa
    from pyiceberg.catalog.sql import SqlCatalog
    from pyiceberg.types import LongType

    require(1 <= repeat <= 512, "expected 1..512 copies")
    folder = directory.parent.resolve(strict=True) / directory.name
    folder.mkdir(mode=0o700)
    catalog = SqlCatalog("local", uri="sqlite:///:memory:", warehouse=(folder / "warehouse").as_uri())
    limit = 2**53 + 1

    def batch(names, values):
        rows = [dict(zip(names, (limit + i, *rest), strict=True)) for i, *rest in values]
        return pa.Table.from_pylist(rows * repeat)

    try:
        catalog.create_namespace("business")
        original = batch(["order_id", "amount", "region"], [
            (1, 1250, "east"), (2, 1250, "east"), (3, None, "west"), (4, 2100, "华北"),
            (-1, 9000, "excluded"),
        ])
        table = catalog.create_table("business.orders", schema=original.schema,
                                     properties={"format-version": "2"})
        table.append(original)
        with table.update_schema() as update:
            update.rename_column("amount", "net_cents")
        table.append(batch(["order_id", "net_cents", "region"], [
            (5, 1050, "east"), (6, 1530, "west"),
        ]))
        with table.update_schema() as update:
            update.add_column("amount", LongType())
            update.move_before("amount", "net_cents")
        table.append(batch(["order_id", "amount", "net_cents", "region"], [
            (7, 2200, 2000, "east"), (8, 1780, 1234, "east"), (9, None, 200, "west"),
        ]))
        query = dict(snapshotId=table.current_snapshot().snapshot_id,
                     columns=["region", "net_cents", "amount"],
                     predicates=[dict(column="order_id", op="ge", value=limit)])
        write(folder / "query.json", query)
        return Path(urlsplit(table.metadata_location).path)
    finally:
        catalog.close()
