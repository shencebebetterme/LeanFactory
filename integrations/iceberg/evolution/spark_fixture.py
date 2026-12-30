"""Local Spark SQL DDL for a second producer, with dates and high-precision amounts."""

from ..formats import decode, read, write
from ..spark_export import local_session


def build(directory):
    folder = directory.parent.resolve(strict=True) / directory.name
    folder.mkdir(mode=0o700)
    warehouse = folder / "warehouse"
    with local_session("1.10.2") as session:
        session.conf.set("spark.sql.catalog.evolution", "org.apache.iceberg.spark.SparkCatalog")
        session.conf.set("spark.sql.catalog.evolution.type", "hadoop")
        session.conf.set("spark.sql.catalog.evolution.warehouse", warehouse.as_uri())
        table = "evolution.finance.settlements"
        session.sql(f"""CREATE TABLE {table} (desk STRING, booked DATE, amount DECIMAL(20,2))
                       USING iceberg TBLPROPERTIES ('format-version'='2')""")
        session.sql(f"""INSERT INTO {table} VALUES
            ('east', DATE '2025-01-02', 9007199254740993.25),
            ('east', DATE '2025-01-02', 9007199254740993.25),
            ('west', DATE '2025-01-03', NULL),
            ('prior', DATE '2024-12-30', 300.00)""")
        session.sql(f"ALTER TABLE {table} RENAME COLUMN amount TO net_amount")
        session.sql(f"""INSERT INTO {table} VALUES
            ('east', DATE '2025-01-04', 11.20), ('west', DATE '2025-01-05', 15.14)""")
        session.sql(f"ALTER TABLE {table} ADD COLUMN amount DECIMAL(20,2) AFTER desk")
        session.sql(f"""INSERT INTO {table} VALUES
            ('east', 6.90, DATE '2025-01-06', 6.00), ('west', NULL, DATE '2025-01-07', 1.23)""")
    metadata = warehouse / "finance/settlements/metadata"
    latest = (metadata / "version-hint.text").read_text().strip()
    path = metadata / ("v" + str(int(latest)) + ".metadata.json")
    current = decode(read(path))
    write(folder / "query.json", dict(snapshotId=current["current-snapshot-id"],
          columns=["desk", "net_amount", "amount"], predicates=[
              dict(column="booked", op="ge", value="2025-01-01"),
              dict(column="amount", op="isNull", value=None)]))
    return path
