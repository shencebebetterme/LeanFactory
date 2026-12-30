# Import Arrow IPC and Parquet query results

[中文](README.zh-CN.md) · [Measured cases](sample/measurement.json) · [Existing Iceberg gate](../README.md) · [Reader upgrades across renames](../COLUMNS.md)

Use a completed query export as the baseline, candidate or both. The engine writes native columnar files. A small independent job record ties the file set to the executed query and snapshot. The importer handles the row conversion, packages a portable batch and runs the existing Lean verifier.

**Why the job record matters.** Two real DuckDB queries on [one snapshot](sample/settlements/duckdb/manifest.json) and [the next](sample/later/duckdb/manifest.json) produced byte-identical Parquet files. A new settlement was outside the selected desk. Both answers are correct on their own snapshots. The importer rejects the later export on the earlier snapshot even though the rows and Parquet SHA-256 match.

## Run an archived comparison

Run from LeanFactory with Python 3.11+ on Linux and a [trusted sibling checkout with Lean](../README.md#try-the-archived-cases). Columnar files are decoded in a separate process. The default interpreter is `<root>/lean-iceberg/.venv/bin/python` with PyArrow 27.0.0 and its Parquet module. Skip creation and installation if that environment is ready.

To reuse an existing environment, add `--decoder-python "$py"` to `record`, `convert`, `verify` or `export.check`. Set `py` to a trusted executable path, relative to the calling directory or absolute. Only the operator can select this path on the command line. Changing the outer Python alone leaves the decoder unchanged. Normalized JSON inputs need no PyArrow.

```sh
dir=integrations/iceberg/export
repo=../lean-iceberg
python3 -m venv "$repo/.venv"
"$repo/.venv/bin/python" -m pip install -r "$dir/requirements.txt"
py="$repo/.venv/bin/python"
"$py" -IB -c 'import pyarrow, pyarrow.parquet; print(pyarrow.__version__)'
work=$(mktemp -d)
orders="$dir/sample/orders"
python3 -BS -m integrations.iceberg.export verify --root .. --id orders \
  --snapshot "$orders/snapshot.json" --baseline "$orders/duckdb" \
  --candidate "$orders/pyiceberg.arrow" --out "$work/current"
code=0
python3 -BS -m integrations.iceberg.export verify --root .. --id orders \
  --snapshot "$orders/snapshot.json" --baseline "$orders/duckdb" \
  --candidate "$orders/legacy" --out "$work/legacy" || code=$?
test "$code" -eq 1
cat "$work/legacy/report/diffs/orders.json"
cat "$work/legacy/imports.json"
python3 -BS -m integrations.iceberg.export.check --root ..
```

The first comparison checks DuckDB 2.0.0 Parquet against PyIceberg 0.12.0 Arrow IPC. Each returned 9 rows. The second imports two streams from PyIceberg 0.10.0, which returned 10. The Lean refutation records 4 occurrences of `["tea", 5, true]` where 3 survive. In `imports.json`, `candidate.witnessMatches` locates each observed copy by file, row within the file and global ordinal. The certificate also identifies a matching suppressed source position. Identical projections prevent assigning the excess copy to a unique physical record.

## Connect your own warehouse

1. [Freeze the physical inventory](../README.md#freeze-a-query-and-record-both-versions) for the approved structured query. The [catalog](../CATALOG.md) and [S3](../s3/README.md) capture paths can also supply `snapshot.json`.
2. Run the projection and filters at the explicit snapshot on each engine. At the producer, save the following execution fields from the actual job. Use the `execution` object in [this receipt](sample/orders/duckdb/manifest.json) as the exact shape. No result rows are sent through JSON by the producer.
3. Choose the manifest or embedded workflow below. Give the importer the resulting directory or file along with the independently frozen `snapshot.json`. Each command requires a new output directory.

| Execution field | Required source |
|---|---|
| `format` | `iceberg-execution-v1` |
| `engine`, `version` | Actual reader and version, including connector revision when relevant |
| `tableUuid`, `snapshotId` | The table and snapshot actually read. Preserve the ID as an integer. |
| `metadataSha256` | SHA-256 of the exact metadata bytes used by the job |
| `inventorySha256` | Approved inventory digest delivered with the plan and checked against the job's inputs |
| `query` | Executed structured query with its snapshot, ordered columns and predicates. The importer recomputes its canonical digest. |
| `rowCount`, `partCount`, `complete` | Final counts from the completed job and the boolean `true`. A typed zero-row file is valid. At least one file is required. |

### Ordinary Parquet or Arrow files

Run `record` at the producer when the job finishes. Supply the job's independently recorded execution object and its complete ordered list of files. Do not include a success marker or a query plan. This command receives no target snapshot. It checks the totals, preserves the exact binary bytes and emits a closed directory with `manifest.json` and numbered files. It prints the manifest digest.

```sh
python3 -BS -m integrations.iceberg.export record --root .. \
  --execution /exports/job/execution.json \
  --files /exports/job/part-000.parquet /exports/job/part-001.parquet \
  --out "$work/candidate"
python3 -BS -m integrations.iceberg.export verify --root .. --id inventory \
  --snapshot /review/snapshot.json --baseline /exports/baseline \
  --candidate "$work/candidate" --out "$work/review"
```

A producer can also generate the [manifest directly](sample/orders/legacy/manifest.json). Each part has a simple local file name, encoding (`parquet`, `ipc-file` or `ipc-stream`), byte count, SHA-256 and row count. Its array order determines row ordinals. Extra files, missing parts, repeated references, links and mismatched hashes are rejected. Two distinct files may contain identical rows.

### One self-describing file

For a single complete result, put the UTF-8 JSON execution object in schema metadata under `leanfactory.iceberg.execution.v1`. The following example assumes the engine has produced a PyArrow table named `result` and independently recorded `execution`. Keep the same metadata when using a Parquet writer. A standalone file without this key needs a producer manifest.

```python
import json
import pyarrow as pa

key = b"leanfactory.iceberg.execution.v1"
value = json.dumps(execution, ensure_ascii=False, allow_nan=False).encode("utf-8")
table = result.replace_schema_metadata({**(result.schema.metadata or {}), key: value})
with open("answer.arrow", "xb") as out:
    with pa.ipc.new_file(out, table.schema) as writer:
        writer.write_table(table)
```

### Use an existing baseline or combine several tables

`convert` writes an ordinary `iceberg-result-v1` file and an import receipt. It validates shape and provenance fields without issuing a verdict. Either role in `verify` can also consume an existing result JSON. For a multi-table release, repeat `--case` in [pack](../pack.py) and run the [offline gate](../run.py).

```sh
python3 -BS -m integrations.iceberg.export convert --root .. --decoder-python "$py" \
  --snapshot "$orders/snapshot.json" --source "$orders/pyiceberg.arrow" --out "$work/converted"
python3 -BS -m integrations.iceberg.export verify --root .. --id orders \
  --snapshot "$orders/snapshot.json" --baseline "$orders/duckdb" \
  --candidate "$work/converted/result.json" --out "$work/combined"
python3 -BS -m integrations.iceberg.run --root .. \
  --input "$work/combined/input" --out "$work/replayed"
```

For an independent digest from the job scheduler or artifact store, pass `--source-sha256` to `convert`, or `--baseline-sha256` and `--candidate-sha256` to `verify`. Use the digest of the original manifest bytes for a directory, or of the entire file for a standalone source.

## Decisions and limits

* `verify` publishes `input/`, `report/` and `imports.json`. Accepted is 0 and refuted is 1. To declare a genuinely outstanding export, replace `--candidate PATH` with `--waiting ENGINE VERSION`. A correct baseline then yields 3 and a baseline proof. A complete zero-row response still receives a verdict. Missing files, incomplete jobs and mismatched snapshots yield 2 without publishing output.
* The schema must match the frozen projection by name, order and logical type. Supported types are signed int32 and int64, bool, UTF-8 including large and dictionary strings, date32 and exact decimal128 with matching precision and scale through precision 38. Bytes, floats, timestamps, untyped null arrays, extension and nested fields are rejected. Nulls in typed arrays and duplicate rows survive. Dates become ISO dates and decimals retain their fixed scale. Row order is preserved for diagnosis and ignored for multiset comparison.
* For [Arrow IPC](https://arrow.apache.org/docs/format/Columnar.html) the importer checks the modern eight-byte end marker even on streams that an application could otherwise terminate by closing the connection. For IPC files it cross-checks the indexed and streaming views. For [Parquet](https://parquet.apache.org/docs/file-format/) it checks self-contained column chunks, footer and group counts, and verifies page checksums when available. Conflicting embedded records fail even inside a manifest.
* Limits include 64 files per result, 64 MiB per file, 128 MiB total input, 4,096 decoded batches per file, 16 columns, 131,072 rows and 524,288 cells. The combined decoded payload must fit 64 MiB. The existing batch and proof limits also apply. Linux decoder processes have address-space and CPU limits. Treat the decoder and native libraries as trusted software. Isolation here is not a general sandbox.
* **Trust boundary.** A file digest does not establish which query ran. Preserve the trusted job record, raw export files, producer manifest and its digest independently. A producer that fabricates its record or attaches the wrong files before recording can defeat attribution. The gate cannot authenticate the warehouse or recover omitted rows from a dishonest completion count. Lean binds the normalized inputs and proves or refutes their agreement with the frozen inventory. The binary decoding, job provenance, digest checks and links back to row ordinals are outside that proof. Keep all artifacts private, including the potentially sensitive source inventory.

## Rebuild the measurements

The [live test](live.py) uses real local Iceberg tables, DuckDB `COPY`, PyIceberg scans and Arrow IPC writers. The data is synthetic. The [control generator](controls.py) separately injects malformed inputs and typed row changes. Fresh table IDs and physical hashes vary. The tests compare the logical observations and rebuild the certificates. The live writer and historical readers use the sibling’s `.venv` and `.venv/legacy`.

```sh
"$repo/.venv/bin/python" -m pip install -r "$repo/requirements.txt"
python3 -m venv "$repo/.venv/legacy"
"$repo/.venv/legacy/bin/python" -m pip install -r "$repo/requirements-legacy.txt"
python3 -BS -m integrations.iceberg.export.live --root .. --out "$work/live"
python3 -BS -m integrations.iceberg.export.check --root .. --sample "$work/live/sample"
```
