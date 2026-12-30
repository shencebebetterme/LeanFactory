"""Write the synthetic retail workload through PyIceberg and Arrow to loopback S3."""

from pathlib import Path
import sys
from uuid import UUID

import pyarrow as pa
import pyarrow.parquet as pq
from pyiceberg.io.pyarrow import PyArrowFileIO, parquet_file_to_data_file, schema_to_pyarrow
from pyiceberg.manifest import (
    DataFile, DataFileContent, FileFormat, ManifestEntry, ManifestEntryStatus, ManifestWriterV2,
    write_manifest_list,
)
from pyiceberg.table.metadata import new_table_metadata
from pyiceberg.table.refs import SnapshotRef
from pyiceberg.table.snapshots import Operation, Snapshot, SnapshotLogEntry, Summary
from pyiceberg.table.sorting import SortOrder
from pyiceberg.typedef import Record

sys.path.insert(0, str(Path.cwd() / "scripts"))
from upgrade_fixture import DELETE_SCHEMA, DeleteWriter, ITEMS, QUERY, SCHEMA, SPEC

BUCKET = "factory-audit"
UUID_VALUE = UUID(int=18021)


def build(port, case):
    if case not in ("orders", "foreign", "stale-delete") or not 1 <= port <= 65535:
        raise ValueError("unknown local fixture")
    root = f"s3://{BUCKET}/warehouse/{case}"
    io = PyArrowFileIO({"s3.endpoint": f"http://127.0.0.1:{port}", "s3.region": "us-east-1",
                        "s3.access-key-id": "fixture-writer", "s3.secret-access-key": "local-only"})
    table = new_table_metadata(schema=SCHEMA, partition_spec=SPEC, sort_order=SortOrder(), location=root,
                               properties={"format-version": "2"}, table_uuid=UUID_VALUE)
    data = []
    for i, (region, shop) in enumerate((("west", 10), ("east", 25), ("west", 25), ("east", 60))):
        uri = f"{root}/data/region={region}/orders-{i}.parquet"
        rows = [dict(region=region, store_id=shop, sku=sku, quantity=n, shipped=done)
                for sku, n, done in ITEMS * 2]
        with io.new_output(uri).create() as output:
            pq.write_table(pa.Table.from_pylist(rows, schema=schema_to_pyarrow(SCHEMA)), output,
                           row_group_size=8, compression="snappy")
        data.append(parquet_file_to_data_file(io=io, table_metadata=table, file_path=uri))
    if case == "foreign":
        # A real manifest entry with an out-of-scope target. Never upload to that bucket.
        data[1] = DataFile.from_args(content=DataFileContent.DATA, file_format=FileFormat.PARQUET,
                                     file_path="s3://outside-bucket/data/east.parquet", partition=Record("east"),
                                     file_size_in_bytes=data[1].file_size_in_bytes, record_count=16, spec_id=0)
    delete_uri = f"{root}/data/west-deletes.parquet"
    paths = [data[0].file_path, data[2].file_path]
    if case == "stale-delete":
        paths[1] = paths[1].replace("orders-2", "moved-2")
    with io.new_output(delete_uri).create() as output:
        pq.write_table(pa.table({"file_path": paths, "pos": [1, 2]}, schema=schema_to_pyarrow(DELETE_SCHEMA)), output)
    deletion = DataFile.from_args(content=DataFileContent.POSITION_DELETES, file_path=delete_uri,
                                  file_format=FileFormat.PARQUET, partition=Record("west"), record_count=2,
                                  file_size_in_bytes=len(io.new_input(delete_uri)), spec_id=0)
    manifests, snapshots, log = [], [], []
    parent = None
    for seq, addition in enumerate((data[:2], [data[2], deletion], [data[3]]), 1):
        sid, ts = seq * 101, 1770000000000 + seq * 100
        for j, file in enumerate(addition):
            writer = DeleteWriter if file is deletion else ManifestWriterV2
            output = io.new_output(f"{root}/metadata/manifest-{seq}-{j}.avro")
            with writer(SPEC, SCHEMA, output, sid, "null") as manifest:
                manifest.add_entry(ManifestEntry.from_args(status=ManifestEntryStatus.ADDED,
                                                            snapshot_id=sid, sequence_number=None,
                                                            file_sequence_number=None, data_file=file))
            entry = manifest.to_manifest_file()
            entry.sequence_number = entry.min_sequence_number = seq
            manifests.append(entry)
        listing = f"{root}/metadata/snap-{sid}.avro"
        with write_manifest_list(2, io.new_output(listing), sid, parent, seq, "null") as writer:
            writer.add_manifests(manifests)
        op = Operation.OVERWRITE if seq == 2 else Operation.APPEND
        snapshots.append(Snapshot(snapshot_id=sid, parent_snapshot_id=parent, sequence_number=seq,
                                  timestamp_ms=ts, manifest_list=listing, schema_id=0,
                                  summary=Summary(operation=op)))
        log.append(SnapshotLogEntry(snapshot_id=sid, timestamp_ms=ts))
        parent = sid
    table = table.model_copy(update={
        "snapshots": snapshots, "snapshot_log": log, "refs": {"main": SnapshotRef(snapshot_id=sid, type="branch")},
        "current_snapshot_id": sid, "last_sequence_number": seq, "last_updated_ms": ts,
    })
    with io.new_output(f"{root}/metadata/v1.metadata.json").create() as output:
        output.write(table.model_dump_json().encode("utf-8"))


if __name__ == "__main__":
    import json
    for case in ("orders", "foreign", "stale-delete"):
        build(int(sys.argv[1]), case)
    print(json.dumps(dict(bucket=BUCKET, uuid=str(UUID_VALUE), query=QUERY)))
