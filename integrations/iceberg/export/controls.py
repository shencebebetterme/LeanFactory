"""Create explicit mutations of archived exports for negative and shape tests only."""

from copy import deepcopy
from pathlib import Path
import sys

import pyarrow as pa
import pyarrow.parquet as pq

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from integrations.iceberg.export import KEY
from integrations.iceberg.formats import canonical, decode, write


def load(file):
    with pa.ipc.open_file(file) as reader:
        return reader.read_all()


def ipc(path, table, stream=False):
    emit = pa.ipc.new_stream if stream else pa.ipc.new_file
    with path.open("xb") as fp:
        with emit(fp, table.schema, options=pa.ipc.IpcWriteOptions(compression="zstd")) as writer:
            writer.write_table(table, max_chunksize=2)


def generate(sample, work):
    work.mkdir()
    data = load(sample / "settlements/pyiceberg.arrow")
    orders = load(sample / "orders/pyiceberg.arrow")
    execution = decode(data.schema.metadata[KEY])
    write(work / "execution.json", execution)

    def with_origin(table, **changes):
        return table.replace_schema_metadata({KEY: canonical({**execution, **changes})})

    ipc(work / "stream", data, stream=True)
    ipc(work / "bad-order", data.select([1, 0, 2, 3, 4]))
    ipc(work / "duplicate", with_origin(data.rename_columns(["batch_id", *data.column_names[:-1]])))
    ipc(work / "no-origin", data.replace_schema_metadata(None))
    ipc(work / "incomplete", with_origin(data, complete=False))
    ipc(work / "short", data.slice(0, 3), stream=True)
    ipc(work / "wrong-count", with_origin(data, rowCount=3))
    ipc(work / "missing-part", with_origin(data, partCount=2))
    ipc(work / "empty", with_origin(data.slice(0, 0), rowCount=0))
    ipc(work / "bool-count", with_origin(data, rowCount=True))
    ipc(work / "non-boolean", with_origin(data, complete=1))
    bad_query = deepcopy(execution["query"])
    bad_query["predicates"][0]["value"] = "elsewhere"
    ipc(work / "wrong-query", with_origin(data, query=bad_query))
    for name, index, kind in [
        ("float-id", 0, pa.float64()), ("unsigned", 0, pa.uint64()), ("timestamp", 1, pa.timestamp("us")),
        ("scale", 2, pa.decimal128(38, 5)), ("precision", 2, pa.decimal128(37, 6)), ("text", 2, pa.string()),
        ("widen", 3, pa.int64()), ("boolean-as-int", 4, pa.int8()), ("untyped-null", 4, pa.null()),
    ]:
        changed = data.set_column(index, data.column_names[index], pa.nulls(len(data), type=kind))
        ipc(work / name, changed)
    bit = data.set_column(4, "approved", pa.array([False, False, None, None], type=pa.bool_()))
    ipc(work / "same-count", bit)
    pairs = orders.take(list(reversed(range(len(orders)))))
    ipc(work / "dictionary", pairs.set_column(0, "sku", pairs.column(0).dictionary_encode()), stream=True)
    ipc(work / "large-utf8", pairs.set_column(0, "sku", pairs.column(0).cast(pa.large_string())))
    pq.write_table(data, work / "embedded.parquet", row_group_size=2, write_page_checksum=True, compression="zstd")
    # Contradict the schema-level execution using a Parquet key/value entry.
    with pq.ParquetWriter(work / "conflict.parquet", data.schema) as writer:
        writer.write_table(data)
        writer.add_key_value_metadata({KEY: canonical({**execution, "rowCount": 7})})
    catalog = pq.read_metadata(work / "embedded.parquet")
    catalog.set_file_path("../outside.parquet")
    pq.write_metadata(data.schema, work / "external.parquet", metadata_collector=[catalog])


if __name__ == "__main__":
    generate(*map(Path, sys.argv[1:]))
