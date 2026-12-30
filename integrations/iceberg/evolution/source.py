"""An independent reader for one complete append-only v2 history. No catalog commits."""

import os
from pathlib import Path

from ..formats import SNAPSHOT, canonical, decode, digest, identical, read, require
from .layout import (FORMAT, LIMIT_CELLS, LIMIT_COMMITS, LIMIT_FILES, LIMIT_ROWS,
                     chronology, history, project, relevant, validate)


def schema_doc(source):
    from verify import integer

    require(source["type"] == "struct", "expected top-level schema")
    normalized = []
    for c in source["fields"]:
        require("initial-default" not in c and "write-default" not in c, "defaults are unsupported")
        normalized.append({name: c[name] for name in ("id", "name", "type", "required")})
    return dict(id=integer(source["schema-id"], 0, 2**31-1), columns=normalized)


def commits(table, query):
    from verify import array, integer

    parent = None
    log = []
    for s in array(table["snapshots"], 1, LIMIT_COMMITS):
        require(identical(parent, s.get("parent-snapshot-id")) and s["summary"]["operation"] == "append",
                "expected one retained append-only lineage without branches or expired ancestors")
        parent = integer(s["snapshot-id"], 1)
        log.append(dict(sequence=s["sequence-number"], snapshotId=parent, schemaId=s["schema-id"]))
    require(parent == integer(table["current-snapshot-id"], 1) == query["snapshotId"],
            "choose the current snapshot of this immutable metadata file")
    return log


def physical(path, write_schema, target, count, control):
    import pyarrow.parquet as pq
    from freeze import compatible
    from upgrade_format import wire

    with pq.ParquetFile(path) as pf:
        require(pf.metadata.num_rows == count, "Parquet record count mismatch")
        order = []
        for f in pf.schema_arrow:
            field_id = int((f.metadata or {}).get(b"PARQUET:field_id", b"-1"))
            require(field_id in write_schema, "Parquet lacks an expected physical field ID")
            col = write_schema[field_id]
            # Spark may write a required Parquet column for an optional table
            # field when a particular input batch cannot contain nulls.
            require(f.name == col["name"] and compatible(f.type, col["type"]) and
                    not (col["required"] and f.nullable), "Parquet field differs from its write schema")
            order.append(field_id)
        selected = relevant(order, write_schema, target, control)
        if selected:
            names = [c["name"] for c in selected]
            data = pf.read(columns=names, use_threads=False)
            require(data.num_rows == count and data.column_names == names, "partial or reordered physical read")
            rows = [[wire(x) for x in values] for values in zip(*(c.to_pylist() for c in data.columns), strict=True)]
        else:
            # The query may request only optional fields added after the file was written.
            rows = [[] for _ in range(count)]
    return order, rows, project(selected, rows, target)


def freeze_current(metadata, query, *, control=False):
    from freeze import avro, assert_unchanged, fingerprint, local_uri
    from upgrade_format import query_shape, validate_columns
    from verify import integer

    query_shape(query)
    meta = Path(os.path.abspath(metadata))
    require(meta.parent.name == "metadata" and meta.name.endswith(".metadata.json") and
            meta.resolve(strict=True) == meta, "expected a local regular metadata/*.metadata.json file")
    root = meta.parent.parent
    artifacts = {}

    def register(path, size=None):
        obj = fingerprint(root, path)
        key = obj["path"]
        require(key not in artifacts, "repeated snapshot artifact")
        require(not any(ch in str(path) for ch in "*?[]"), "wildcard paths are unsupported")
        if size is not None:
            require(integer(size, 1) == obj["size"], "snapshot artifact size mismatch")
        artifacts[key] = obj
        return key

    origin = register(meta)
    table = decode(read(meta))
    require(integer(table["format-version"]) == 2 and local_uri(table["location"].rstrip("/")) == root,
            "only local v2 metadata under its table root")
    require(not {"py-io-impl", "io-impl", "schema.name-mapping.default"}.intersection(table.get("properties", {})),
            "custom IO and fallback name mappings are unsupported")
    spec = integer(table["default-spec-id"], 0, 2**31-1)
    require(identical(table["partition-specs"], [{"spec-id": spec, "fields": []}]),
            "only a single unpartitioned spec")
    schemas = [schema_doc(s) for s in table["schemas"]]
    known = history(schemas)
    log = commits(table, query)
    current = integer(table["current-schema-id"], 0, 2**31-1)
    sequence = integer(table["last-sequence-number"], 1, LIMIT_COMMITS)
    batch = chronology(log, known, sequence, query["snapshotId"])
    require(current == max(known) and integer(table["last-column-id"], 1) >= max(known[current]),
            "metadata is out of sync with its current schema")
    wanted = set(query["columns"]) | {p["column"] for p in query["predicates"]}
    target = [c for c in known[current].values() if c["name"] in wanted]
    validate_columns(target, [], query)

    snap = table["snapshots"][-1]
    listing_path = local_uri(snap["manifest-list"])
    listing = register(listing_path)
    header, manifests = avro(listing_path, LIMIT_FILES)
    require(header["snapshot-id"] == str(query["snapshotId"]) and header["sequence-number"] == str(sequence),
            "manifest list does not belong to the requested snapshot")
    entries, pairs = [], []
    total = 0
    for i, m in enumerate(manifests):
        require(integer(m["content"]) == 0 and integer(m["partition_spec_id"]) == spec and
                m.get("key_metadata") is None, "unsupported delete, partition or encrypted manifest")
        seq = integer(m["sequence_number"], 1, sequence)
        require(integer(m["added_snapshot_id"], 1) == log[seq - 1]["snapshotId"],
                "manifest points to the wrong commit")
        path = local_uri(m["manifest_path"])
        key = register(path, m["manifest_length"])
        head, records = avro(path, LIMIT_FILES)
        require(head["content"] == "data" and head["partition-spec-id"] == str(spec) and
                head["partition-spec"] == "[]", "unsupported manifest content")
        schema = schema_doc(decode(head["schema"].encode()))
        require(schema["id"] == batch[seq] and identical(schema["columns"], list(known[batch[seq]].values())),
                "manifest schema differs from the commit schema")
        statuses = [integer(e["status"], 0, 1) for e in records]
        for status, name in enumerate(("existing_files_count", "added_files_count", "deleted_files_count")):
            require(integer(m[name]) == statuses.count(status), "manifest entry count mismatch")
        entries.append(dict(path=key, seq=seq, content="data", removed=0, live=len(records)))
        for e in records:
            def inherit(value, parent):
                if value is None:
                    require(e["status"] == 1, "only added files may inherit a sequence or snapshot")
                    return parent
                return integer(value, 1)

            write_seq = inherit(e["file_sequence_number"], seq)
            data_seq = inherit(e["sequence_number"], seq)
            require(write_seq == data_seq <= seq and (e["status"] == 0 or write_seq == seq),
                    "only appends without data rewrites are supported")
            added = inherit(e["snapshot_id"], m["added_snapshot_id"])
            require(added == log[write_seq - 1]["snapshotId"], "file commit does not match its sequence")
            f = e["data_file"]
            require(integer(f["content"]) == 0 and f["file_format"] == "PARQUET" and f["partition"] == {}
                    and f.get("key_metadata") is None and f.get("equality_ids") is None,
                    "only unpartitioned, unencrypted Parquet data files")
            count = integer(f["record_count"])
            total += count
            require(total <= LIMIT_ROWS and total * len(target) <= LIMIT_CELLS and len(pairs) < LIMIT_FILES,
                    "evolution replay exceeds the file, row or cell budget")
            data_path = local_uri(f["file_path"])
            name = register(data_path, f["file_size_in_bytes"])
            order, rows, logical = physical(data_path, known[batch[write_seq]], target, count, control)
            pairs.append((dict(path=name, manifest=i, seq=write_seq, partition=[], rows=logical),
                          dict(path=name, order=order, rows=rows)))
    summary = snap["summary"]
    for name, expected in (("total-records", total), ("total-data-files", len(pairs)),
                           ("total-delete-files", 0), ("total-position-deletes", 0), ("total-equality-deletes", 0)):
        if name in summary:
            require(summary[name] == str(expected), "snapshot summary differs from manifest contents")
    pairs.sort(key=lambda pair: pair[0]["path"])
    inv = dict(metadata=origin, manifestList=listing, sequence=sequence, schemaId=current, specId=spec,
               columns=target, partitionBy=[], manifests=entries, files=[f for f, _ in pairs], deletes=[],
               artifacts=[artifacts[key] for key in sorted(artifacts)])
    binding = dict(tableUuid=table["table-uuid"], snapshotId=query["snapshotId"],
                   metadataSha256=artifacts[origin]["sha256"], querySha256=digest(canonical(query)),
                   inventorySha256=digest(canonical(inv)))
    snapshot = dict(format=SNAPSHOT, binding=binding, inventory=inv, query=query)
    layout = dict(format=FORMAT, binding=binding, schemas=schemas, commits=log, files=[f for _, f in pairs])
    validate(snapshot, layout, control=control)
    assert_unchanged(root, snapshot)
    return meta, snapshot, layout
