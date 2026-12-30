"""Isolated single-file decoder. The file arrives on stdin, never as a dataset URI."""

import base64
import os
import sys
from pathlib import Path

if __name__ == "__main__" and sys.platform.startswith("linux"):
    import resource
    for key, cap in ((resource.RLIMIT_AS, 2 << 30), (resource.RLIMIT_CPU, 90), (resource.RLIMIT_CORE, 0)):
        soft, hard = resource.getrlimit(key)
        resource.setrlimit(key, (min(cap, soft) if soft >= 0 else cap, hard))

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
sys.path.insert(0, str(Path.cwd() / "scripts"))
from upgrade_format import scalar, wire

from integrations.iceberg.formats import MAX_DOCUMENT, canonical, decode, identical
from integrations.iceberg.export import KEY, MAX_BATCHES, MAX_CELLS, MAX_ROWS, MAX_SOURCE, PYARROW_VERSION

try:
    import pyarrow as pa
    import pyarrow.parquet as pq
    if pa.__version__ != PYARROW_VERSION:
        raise ImportError("expected PyArrow " + PYARROW_VERSION)
except (ImportError, OSError):
    if __name__ == "__main__":
        raise SystemExit(os.EX_CONFIG)
    raise

EOS = b"\xff\xff\xff\xff\x00\x00\x00\x00"
ARROW = b"ARROW1"


class Invalid(Exception):
    pass


def check(ok, reason):
    if not ok:
        raise Invalid(reason)


def logical(field):
    dtype = field.type
    check(not isinstance(dtype, pa.BaseExtensionType)
          and b"ARROW:extension:name" not in (field.metadata or {}), "extension fields are unsupported")
    if pa.types.is_dictionary(dtype):
        dtype = dtype.value_type
        check(dtype in (pa.string(), pa.large_string()), "only UTF-8 dictionaries are supported")
    basic = {pa.int32(): "int", pa.int64(): "long", pa.string(): "string",
             pa.large_string(): "string", pa.bool_(): "boolean", pa.date32(): "date"}
    if dtype in basic:
        return basic[dtype]
    check(pa.types.is_decimal128(dtype) and 0 <= dtype.scale <= dtype.precision <= 38,
          "unexpected logical type or decimal scale")
    return f"decimal({dtype.precision},{dtype.scale})"


def embedded(*maps):
    found = None
    for metadata in maps:
        for key, data in (metadata or {}).items():
            if key.startswith(b"leanfactory.iceberg."):
                check(key == KEY and len(data) <= 2 << 20, "invalid embedded execution metadata")
                current = decode(data)
                check(found is None or identical(found, current), "conflicting embedded executions")
                found = current
    return found


def file_batches(reader, raw):
    # The IPC file footer repeats the schema and indexes the stream. Check both
    # views so that a concatenated file cannot silently select old record blocks.
    end = len(raw) - 10 - int.from_bytes(raw[-10:-6], "little")
    check(end >= 16 and raw[end - 8:end] == EOS, "invalid Arrow file stream boundary")
    source = pa.BufferReader(memoryview(raw)[8:end])
    stream = pa.ipc.open_stream(source)
    check(stream.schema.equals(reader.schema, check_metadata=True), "Arrow footer schema mismatch")
    seen = 0
    for batch in stream:
        check(seen < reader.num_record_batches, "unindexed Arrow record batch")
        indexed = reader.get_batch(seen)
        indexed.validate(full=True)
        batch.validate(full=True)
        check(batch.equals(indexed, check_metadata=True), "Arrow batch index mismatch")
        seen += 1
        yield batch
    check(seen == reader.num_record_batches and source.tell() == end - 8, "incomplete or concatenated Arrow file")


def frames(source, raw):
    if raw.startswith(b"PAR1"):
        check(len(raw) > 12 and raw.endswith(b"PAR1"), "truncated Parquet footer")
        options = dict(pre_buffer=False, page_checksum_verification=True, thrift_string_size_limit=8 << 20,
                       thrift_container_size_limit=65536, schema_depth_limit=16, arrow_extensions_enabled=False)
        parsed = pq.ParquetFile(source, **options)
        meta, schema = parsed.metadata, parsed.schema_arrow
        check(meta.num_rows <= MAX_ROWS and meta.num_row_groups <= MAX_BATCHES and
              len(schema) == meta.num_columns <= 16 and schema.names == parsed.schema.names,
              "invalid or oversize Parquet layout")
        footer = int.from_bytes(raw[-8:-4], "little")
        limit = len(raw) - footer - 8
        check(footer == meta.serialized_size and limit >= 4, "invalid Parquet footer size")
        size = rows = 0
        end = 4
        for i in range(meta.num_row_groups):
            group = meta.row_group(i)
            rows += group.num_rows
            for j in range(group.num_columns):
                col = group.column(j)
                check(not col.file_path and 0 <= col.total_uncompressed_size <= MAX_SOURCE,
                      "external or oversize Parquet column chunk")
                size += col.total_uncompressed_size
                if group.num_rows:
                    offset = col.dictionary_page_offset if col.has_dictionary_page else col.data_page_offset
                    check(4 <= offset <= col.data_page_offset < offset + col.total_compressed_size <= limit,
                          "out-of-bounds Parquet column chunk")
                    end = max(end, offset + col.total_compressed_size)
        # A magic string can also be an ordinary value in page statistics.
        # Reject a file boundary only if the preceding footer is actually readable.
        boundary = raw.find(b"PAR1PAR1", end, limit)
        while boundary >= 0:
            previous = int.from_bytes(raw[boundary - 4:boundary], "little")
            if 0 < previous <= boundary - 4 - end:
                try:
                    prefix = pq.ParquetFile(pa.BufferReader(memoryview(raw)[:boundary + 4]), **options)
                except pa.ArrowInvalid:
                    pass
                else:
                    check(prefix.metadata.serialized_size != previous, "concatenated Parquet files")
            boundary = raw.find(b"PAR1PAR1", boundary + 4, limit)
        check(rows == meta.num_rows and size <= MAX_SOURCE, "Parquet inventory exceeds limits or is inconsistent")
        original = None
        if b"ARROW:schema" in (meta.metadata or {}):
            payload = base64.b64decode(meta.metadata[b"ARROW:schema"], validate=True)
            original = pa.ipc.read_schema(pa.BufferReader(payload)).metadata
        return ("parquet", schema, embedded(schema.metadata, meta.metadata, original), meta.num_rows,
                parsed.iter_batches(batch_size=4096, use_threads=False))
    if raw.startswith(ARROW):
        check(len(raw) > 16 and raw.endswith(ARROW), "truncated Arrow file footer")
        reader = pa.ipc.open_file(source)
        check(reader.num_record_batches <= MAX_BATCHES, "too many Arrow record batches")
        return ("ipc-file", reader.schema, embedded(reader.schema.metadata, reader.metadata), None,
                file_batches(reader, raw))
    check(raw.startswith(EOS[:4]) and raw.endswith(EOS), "unknown format or missing Arrow stream end marker")
    reader = pa.ipc.open_stream(source)
    return "ipc-stream", reader.schema, embedded(reader.schema.metadata), None, iter(reader)


def convert(raw):
    check(0 < len(raw) <= MAX_DOCUMENT, "expected a nonempty bounded file")
    pa.set_cpu_count(1)
    pa.set_io_thread_count(1)
    source = pa.BufferReader(raw)
    encoding, schema, origin, expected, batches = frames(source, raw)
    check(1 <= len(schema) <= 16 and len(set(schema.names)) == len(schema), "duplicate or invalid columns")
    kinds = [logical(field) for field in schema]
    rows = []
    used = count = 0
    for batch in batches:
        count += 1
        n = len(rows) + batch.num_rows
        used += batch.nbytes
        check(count <= MAX_BATCHES and n <= MAX_ROWS and n * len(schema) <= MAX_CELLS and used <= MAX_SOURCE,
              "decoded batch budget exceeded")
        check(batch.schema.equals(schema), "inconsistent batch schema")
        batch.validate(full=True)
        for item in zip(*(c.to_pylist() for c in batch.columns), strict=True):
            row = [wire(v) for v in item]
            for kind, value in zip(kinds, row, strict=True):
                if value is not None:
                    scalar(kind, value)
            rows.append(row)
    if encoding == "ipc-stream":
        check(source.tell() == len(raw), "trailing bytes or concatenated Arrow streams")
    check(expected is None or len(rows) == expected, "incomplete Parquet result")
    data = canonical(dict(encoding=encoding, origin=origin, columns=schema.names, types=kinds,
                          batches=count, rows=rows))
    check(len(data) <= MAX_DOCUMENT, "decoded result exceeds wire limit")
    return data


if __name__ == "__main__":
    try:
        payload = convert(sys.stdin.buffer.read(MAX_DOCUMENT + 1))
    except Invalid as exc:
        print(str(exc), file=sys.stderr)
        raise SystemExit(2)
    except Exception:
        print("malformed or unsupported Arrow or Parquet data", file=sys.stderr)
        raise SystemExit(2)
    sys.stdout.buffer.write(payload)
