"""Read a pinned Iceberg metadata file on a local Spark JVM and export projected rows."""

import argparse
from contextlib import chdir, contextmanager
from datetime import date
from decimal import Decimal
from hashlib import file_digest
import os
import re
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from urllib.parse import unquote, urlsplit

from .formats import (MAX_DOCUMENT, PENDING, RESULT, canonical, check_result, check_snapshot, decode, digest,
                      read, require, write)
from .runtimes import HASHES, SPARK, jar

MAX_ROWS = 131072
MAX_CELLS = 524288
MODES = ("row", "vectorized")
TYPES = {"int": "int", "long": "bigint", "string": "string", "boolean": "boolean", "date": "date"}


def data_type(kind):
    if kind in TYPES:
        return TYPES[kind]
    require(re.fullmatch(r"decimal\([1-9][0-9]?, *[0-9]{1,2}\)", kind), "unsupported Iceberg type")
    return kind.replace(" ", "")


def literal_value(kind, value):
    if value is None:
        return None
    if kind == "date":
        return date.fromisoformat(value)
    if kind.startswith("decimal("):
        return Decimal(value)
    return value


def export_value(value):
    if type(value) is date:
        return value.isoformat()
    if isinstance(value, Decimal):
        return format(value, "f")
    return value


def same_local(uri, path):
    parts = urlsplit(uri)
    return (parts.scheme in ("", "file") and not parts.netloc and not parts.query and not parts.fragment
            and unquote(parts.path) == str(path))


def local(root, relative):
    """All file references must stay in the supplied, read-only table tree."""
    require(type(relative) is str and relative and "\\" not in relative, "invalid artifact name")
    item = root
    for part in relative.split("/"):
        require(part not in ("", ".", ".."), "invalid artifact component")
        item /= part
        require(not item.is_symlink(), "linked artifact")
    require(item.is_file() and item.resolve(strict=True).is_relative_to(root), "external or missing artifact")
    return item


def check_files(metadata, snapshot):
    """Check byte identity on both sides of the engine read."""
    binding = snapshot["binding"]
    root = metadata.parent.parent
    require(metadata.parent.name == "metadata" and metadata.name.endswith(".metadata.json"),
            "supply an Iceberg metadata/*.metadata.json file")
    raw = read(metadata)
    require(digest(raw) == binding["metadataSha256"], "metadata digest mismatch")
    table = decode(raw)
    require(table["table-uuid"] == binding["tableUuid"], "metadata UUID mismatch")
    require(not {"py-io-impl", "io-impl"}.intersection(table.get("properties", {})),
            "custom Iceberg file IO is outside this profile")
    require(same_local(table["location"].rstrip("/"), root), "expected a local table location")
    inventory = snapshot["inventory"]
    require(local(root, inventory["metadata"]) == metadata, "metadata filename mismatch")
    selected = [s for s in table["snapshots"] if s["snapshot-id"] == binding["snapshotId"]]
    require(len(selected) == 1, "missing or ambiguous snapshot")
    artifacts = snapshot["inventory"]["artifacts"]
    require(type(artifacts) is list and artifacts, "missing inventory of files")
    paths = set()
    for entry in artifacts:
        path = local(root, entry["path"])
        require(path not in paths and path.stat().st_size == entry["size"], "duplicate or resized artifact")
        paths.add(path)
        with path.open("rb") as fp:
            require(file_digest(fp, "sha256").hexdigest() == entry["sha256"], "artifact digest mismatch")
    manifest_list = local(root, inventory["manifestList"])
    require(metadata in paths and manifest_list in paths
            and same_local(selected[0]["manifest-list"], manifest_list)
            and selected[0]["sequence-number"] == inventory["sequence"],
            "snapshot metadata or manifest list differs from inventory")
    artifacts = inventory["manifests"] + inventory["files"] + inventory["deletes"]
    for obj in artifacts + inventory.get("equalityDeletes", []):
        require(local(root, obj["path"]) in paths, "data or delete file absent from inventory")


@contextmanager
def local_session(version):
    from pyspark.sql import SparkSession
    connector = jar(version)
    os.environ["SPARK_LOCAL_IP"] = "127.0.0.1"
    if not os.environ.get("JAVA_HOME"):
        try:
            import jdk4py
        except ImportError:
            pass
        else:
            os.environ["JAVA_HOME"] = str(jdk4py.JAVA_HOME)
    with TemporaryDirectory() as tmp, chdir(tmp):
        os.environ["SPARK_LOCAL_DIRS"] = tmp
        session = (SparkSession.builder.appName("Frozen Iceberg query").master("local[1]")
                   .config("spark.jars", str(connector))
                   .config("spark.driver.host", "127.0.0.1")
                   .config("spark.driver.bindAddress", "127.0.0.1")
                   .config("spark.driver.extraJavaOptions", "-XX:ActiveProcessorCount=2")
                   .config("spark.ui.enabled", "false")
                   .config("spark.ui.showConsoleProgress", "false")
                   .config("spark.sql.caseSensitive", "true")
                   .config("spark.sql.session.timeZone", "UTC")
                   .config("spark.sql.shuffle.partitions", "1")
                   .config("spark.sql.warehouse.dir", Path(tmp).as_uri())
                   .getOrCreate())
        try:
            require(session.version == SPARK and session._jvm.org.apache.iceberg.IcebergBuild.version() == version,
                    "unexpected Spark or Iceberg runtime")
            yield session
        finally:
            session.stop()


def query(session, metadata, snapshot, mode):
    """Build a DataFrame with literal operands and quoted top-level field names."""
    from pyspark.sql import functions as F

    q = snapshot["query"]
    df = (session.read.format("iceberg")
          .option("snapshot-id", str(q["snapshotId"]))
          .option("vectorization-enabled", str(mode == "vectorized").lower())
          .load(metadata.as_uri()))
    schema = {field.name: field.dataType.simpleString() for field in df.schema}
    frozen = {field["name"]: field["type"] for field in snapshot["inventory"]["columns"]}

    def field(name):
        require(name in frozen and name in schema and schema[name] == data_type(frozen[name]),
                "query column absent or type changed")
        return F.col("`" + name.replace("`", "``") + "`")

    for pred in q["predicates"]:
        col, op = field(pred["column"]), pred["op"]
        literal = F.lit(literal_value(frozen[pred["column"]], pred["value"]))
        conditions = {
            "eq": lambda: col == literal, "lt": lambda: col < literal, "le": lambda: col <= literal,
            "gt": lambda: col > literal, "ge": lambda: col >= literal,
            "isNull": col.isNull, "notNull": col.isNotNull,
        }
        df = df.filter(conditions[op]())
    projected = df.select(*(field(name) for name in q["columns"]))
    require(projected.columns == q["columns"], "Spark changed the projection")
    limit = min(MAX_ROWS, MAX_CELLS // len(q["columns"]))
    # Run the issued query without adding a sort or a limit to its physical plan.
    rows = [[export_value(x) for x in row] for row in projected.collect()]
    require(len(rows) <= limit, "result exceeds row bound, no truncated result was written")
    return sorted(rows, key=canonical)


def capture(session, metadata, snapshot, mode):
    from py4j.protocol import Py4JJavaError

    check_snapshot(snapshot)
    check_files(metadata, snapshot)
    engine = "spark-iceberg-" + mode
    runtime = session._jvm.org.apache.iceberg.IcebergBuild.version()
    identity = dict(binding=snapshot["binding"], engine=engine, version=f"{session.version}+{runtime}")
    try:
        rows = query(session, metadata, snapshot, mode)
    except Py4JJavaError as exc:
        error = str(exc)
        if mode != "vectorized" or not all(text in error for text in (
                "Cannot support vectorized reads for column", "boolean", "encoding RLE")):
            raise
        export = dict(**identity, format=PENDING, reason="vectorized-boolean-rle")
    else:
        export = dict(**identity, format=RESULT, columns=snapshot["query"]["columns"], rows=rows)
    check_files(metadata, snapshot)
    return check_result(export, snapshot, pending=export["format"] == PENDING)


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--runtime", choices=HASHES.keys(), required=True)
    parser.add_argument("--mode", choices=MODES, default="row")
    parser.add_argument("--metadata", type=Path, required=True)
    parser.add_argument("--snapshot", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    try:
        metadata = args.metadata.resolve(strict=True)
        dest = args.out.parent.resolve(strict=True) / args.out.name
        require(not os.path.lexists(dest) and not dest.is_relative_to(metadata.parent.parent),
                "use a new result file outside the table")
        snapshot = check_snapshot(decode(read(args.snapshot)))
        check_files(metadata, snapshot)
        with local_session(args.runtime) as session:
            data = capture(session, metadata, snapshot, args.mode)
        write(dest, data, limit=MAX_DOCUMENT)
    except Exception as exc:
        # The optional JVM adapter has several distinct exception hierarchies.
        parser.error(str(exc)[:1500])
    if data["format"] == PENDING:
        print("No complete rows. Saved a pending notice for a vectorized boolean RLE read.", file=sys.stderr)
        return 3
    print(f"Recorded {len(data['rows'])} projected rows on snapshot {data['binding']['snapshotId']}.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
