# Check an Apache Iceberg reader upgrade

[中文](README.zh-CN.md) · [REST and SQLite catalogs](CATALOG.md) · [Example batch](sample/batch.json) · [Proof library](https://github.com/shencebebetterme/lean-iceberg) · [LeanFactory](../../README.md)

[Read from S3](s3/README.md) · [Import Arrow IPC or Parquet query results](export/README.md) · [Batch review and JUnit](../ACCEPTANCE.md) · [Field IDs and external warehouses](COLUMNS.md) · [Flink bounded reads](flink/README.md)

**A deleted order reappears as a fourth copy of an existing row.** Spark and PyIceberg 0.10.0 return the same distinct rows on the orders query. Counting copies reveals 9 versus 10 rows. The certificate identifies a suppressed physical occurrence of `["tea", 5, true]` at position 2 of `data/region-west/orders-2.parquet`. Since several orders have identical projections, this identifies a matching deletion without attributing the reader's extra copy to a specific physical record.

Use this gate to compare two actual reader exports against a third, independent computation from the frozen inventory. A batch can cover several tables, snapshots or queries. Every completed comparison includes a new Lean certificate, a decision per query and a machine-readable row diff.

## Try the archived cases

Run from the LeanFactory checkout. Use Python 3.11+, Lean 4.35.0 and a sibling [lean-iceberg](https://github.com/shencebebetterme/lean-iceberg) checkout containing `scripts/accept.py`. Set `root` to the parent of that trusted checkout. The runner executes its verifier, so keep the workspace under operator control. The offline runner builds the Lean library and uses only Python standard-library code plus Lean. No JVM, database or network is needed with the toolchain installed.

```sh
root=..
dir=integrations/iceberg
work=$(mktemp -d)
python3 -BS -m integrations.iceberg.run --root "$root" --input "$dir/sample" --out "$work/pass"
python3 -BS -m integrations.iceberg.demo --scenario regression --out "$work/input"
code=0
python3 -BS -m integrations.iceberg.run --root "$root" --input "$work/input" --out "$work/report" || code=$?
test "$code" -eq 1
cat "$work/report/diffs/orders.json"
python3 -BS -m integrations.iceberg.check --root "$root"
```

| `--scenario` | Observed comparison | Exit |
|---|---|---:|
| `accepted` | Spark 3.5.8 with Iceberg 1.9.2 and 1.10.2 in row mode. Both return 9 orders and 3 settlements. | 0 |
| `cross` | DuckDB 2.0.0 Iceberg extension and PyIceberg 0.12.0. Both agree with the same references. | 0 |
| `regression` | Replace the orders candidate with a [measured PyIceberg 0.10.0 result](recordings/orders-legacy.json). The count of the tea row rises from 3 to 4. | 1 |
| `repair` | The historical reader is the baseline. The candidate is correct. Review the bad baseline before signing off. | 1 |
| `pending` | Iceberg 1.10.2 on Spark rejects the fixture's vectorized RLE boolean read. [The notice](recordings/orders-vectorized.json) records no rows. | 3 |
| `invalid` | Pair the [latest six settlements](recordings/settlements-latest.json) with the previous snapshot. The binding differs. | 2 |
| `equality` | DuckDB 2.0.0 and Spark with Iceberg 1.10.2 return 18 rows after mixed position and equality deletes. | 0 |
| `equality-regression` | [DuckDB 1.5.2](catalog_cases/duckdb-legacy.json) returns 12 rows. Two surviving copies of `["east", 100]` are missing. | 1 |
| `equality-pending` | PyIceberg 0.12.0 reports that equality deletes are unsupported. | 3 |

The three tables are local and synthetic. All reader rows shown above were collected from unmodified engines. The negative cases pair different real observations. The [tests](check.py) also inject explicit edits, including a same-count substitution, two readers agreeing on a wrong result, an empty candidate, contradictory references, symlinks and stale proofs.

## Evaluate your own table

With an Iceberg REST or SQLite catalog, [look up a table read-only](CATALOG.md) and run this same gate in one command. That route checks the approved root, table UUID and selected snapshot, and stops publication if the catalog pointer changes. It needs the original files on a local filesystem. The steps below also support a pinned metadata file without catalog access.

### Install optional capture tools

Install a Java 17 runtime and set `JAVA_HOME`. Tested on Linux with CPython 3.13.2 and Java 17.0.9. Use the offline commands above if your team already supplies the frozen inventory and reader results.

```sh
root=..
dir=integrations/iceberg
repo="$root/lean-iceberg"
python3 -m venv "$repo/.venv"
"$repo/.venv/bin/python" -m pip install -r "$repo/requirements.txt"
python3 -m venv "$dir/.venv"
spark="$dir/.venv/bin/python"
"$spark" -m pip install -r "$dir/requirements.txt"
"$spark" -B -m integrations.iceberg.runtimes
```

[runtimes.py](runtimes.py) downloads the two pinned Scala 2.12 connector JARs from Maven Central and checks their SHA-256 digests. Capture rechecks the selected JAR, the actual Spark version and the loaded Iceberg version. On the test host without system Java 17, installing `jdk4py==17.0.9.2` in the Spark environment supplied a local runtime when `JAVA_HOME` was unset.

### Freeze a query and record both versions

Choose a trusted, read-only, locally accessible Iceberg v2 table. Keep its original local file paths valid, including all referenced manifest and Parquet paths. Point to the exact metadata JSON. Use [orders](sample/orders/snapshot.json) or [settlements](sample/settlements/snapshot.json) as examples of the query and captured inventory.

```json
{
  "snapshotId": 202,
  "columns": ["sku", "quantity", "shipped"],
  "predicates": [
    {"column": "region", "op": "eq", "value": "west"},
    {"column": "store_id", "op": "ge", "value": 20},
    {"column": "quantity", "op": "ge", "value": 2},
    {"column": "shipped", "op": "notNull", "value": null}
  ]
}
```

Replace `metadata` and `query` below. Use your actual snapshot ID, columns and predicates. All predicates are conjoined. Supported operators are `eq`, `lt`, `le`, `gt`, `ge`, `isNull` and `notNull`. Null checks take JSON null. Dates use YYYY-MM-DD and exact decimals use fixed-scale strings. Preserve long integers as integers throughout export.

```sh
metadata=/data/orders/metadata/v2.metadata.json
query=/data/review/orders-query.json
work=$(mktemp -d)
reader="$repo/.venv/bin/python"
"$reader" -B "$repo/scripts/upgrade.py" --freeze-only --metadata "$metadata" \
  --query "$query" --out "$work/frozen"
snapshot="$work/frozen/snapshot.json"
for version in 1.9.2 1.10.2; do
  "$spark" -B -m integrations.iceberg.spark_export --runtime "$version" --mode row \
    --metadata "$metadata" --snapshot "$snapshot" --out "$work/$version.json"
done
"$reader" -B "$repo/scripts/upgrade.py" --metadata "$metadata" --query "$query" --recheck "$snapshot"
python3 -BS -m integrations.iceberg.pack --out "$work/review" \
  --case orders "$snapshot" "$work/1.9.2.json" "$work/1.10.2.json"
python3 -BS -m integrations.iceberg.run --root "$root" --input "$work/review" --out "$work/out"
```

The [Spark recorder](spark_export.py) uses [static metadata](https://github.com/apache/iceberg/blob/apache-iceberg-1.10.2/core/src/main/java/org/apache/iceberg/hadoop/HadoopTables.java) and [snapshot-id time travel](https://iceberg.apache.org/docs/1.10.2/spark-queries/). It builds DataFrame filters with column references and typed literals. It checks the metadata, manifest list and artifact hashes before and after the read. Row mode explicitly disables vectorized reads. To test a vectorized deployment, request `--mode vectorized`. The measured unsupported boolean RLE error yields an unavailable notice and exit 3. Other capture errors exit 2. No fallback changes the requested execution mode.

### Bring an independent engine

A producer can implement [the reader result format](sample/orders/candidate.json) directly. Run the same projection and conjunction at the recorded snapshot and supply exactly `format` (`iceberg-result-v1`), `binding`, `engine`, `version`, `columns` and `rows`. The binding includes the table UUID, numeric snapshot ID, metadata byte digest, query digest and inventory digest. The producer must verify these against its actual inputs. Preserve nulls, duplicates and column order. Omitting `--freeze-only` requests current PyIceberg and DuckDB results in `pyiceberg.json` and `duckdb.json`. For mixed equality and position deletes use `--duckdb-only` with a separate Spark capture.

Repeat `--case ID SNAPSHOT BASELINE CANDIDATE` for each comparison. Use `--waiting ID SNAPSHOT BASELINE ENGINE VERSION` for an outstanding reader. IDs start with a lowercase ASCII letter and contain up to 64 lowercase letters, digits, hyphens or underscores. All outputs need new paths. Treat the packaged manifest and receipts as sensitive data. They include physical rows, including deleted data. The offline entry point accepts only data files, without SQL, extension hooks or executable input paths.

## Read and verify a decision

Open `proofs/batch/Decision.lean` for the proof covering the entire reader plan. The [batch policy](Batch.lean) requires a nonempty plan and unique query labels. It matches plan order, table UUID, snapshot, metadata, inventory and query digests, and both reader names and versions. The [generator](approval.py) imports this run's fresh `proofs/ID.lean` declarations under separate namespaces and refers to the actual snapshots, row lists and per-reader proofs. Each `RowsN.lean` retains the original input digests. See `details.batchProof` and `details.batchAudit` in `result.json` for the entry point and module digests.

| Generated theorem | Meaning |
|---|---|
| `everyReader` | Every requested pair is present. Each reader satisfies the physical reference and both output lists are permutations of one another. |
| `missingReader` and `blocked` | A candidate is absent, none of the supplied reads has a counterexample, and the batch cannot pass. |
| `mismatch` and `blocked` | At least one supplied read contradicts the reference. This still blocks approval when another read is missing. |

The command runs the Lean kernel, a theorem dependency audit and `leanchecker`. Save an [independent intent digest](../ACCEPTANCE.md) before collecting observations to detect removal of a requirement together with its export. The proof covers the supplied plan and decoded observations. Reader provenance, file authenticity and conversion fidelity still require operational controls. `details.readerStatus` describes only the reader comparison. The [field evolution control](COLUMNS.md) can additionally hold a release if the negative control fails to distinguish the two approaches.

`result.json` includes `details.tables` and `details.checks`. Each check lists the reader versions and verdicts, row counts, binding, candidate-minus-baseline changes and certificate SHA-256. `diffs/ID.json` gives every changed projected row with both multiplicities. `maskedLocations` resolves the certificate's first eight matching suppressed positions to file names. For an equality-delete snapshot, `survivingLocations` also identifies up to eight qualifying physical rows that remained visible. Positions and file indexes start at zero.

* **Accepted (0)** requires both readers to match the independent reference on every check. The batch publishes `snapshots` only in this case.
* **Refuted (1)** means at least one reader is proved inconsistent. Decisions distinguish `regression`, `baseline-failed`, `shared-failure` and `both-failed`. An unresolved second case cannot hide a refutation.
* **Pending (3)** means an expected candidate is missing and no observed result failed. The available baseline still gets its own proof. A supplied empty row array is checked as a complete result.
* **Invalid (2)** covers malformed or mismatched evidence, missing baselines, contradictory verified references for a single logical key and build or replay failures. Diagnostics go to stderr. No report is published.

For accepted queries the key is the canonical table UUID, snapshot ID and `querySHA256`. The query digest uses SHA-256 over compact, UTF-8 JSON with sorted object keys and no ASCII escaping. Compute `rowsSHA256` by encoding each row the same way, sorting those byte strings and hashing their compact JSON array including all copies. The offline runner checks that a repeated key has just one verified answer. The [hub policy](../../factory/acceptance/protocol.py) also compares keys across independently submitted batches.

The proof in `proofs/ID.lean` binds the bytes in order, starting with snapshot, then baseline and any complete candidate. The verifier regenerates the proof, checks byte equality and passes generated code to Lean with `--trust=0`. For example, after the customer workflow above, run the following command.

```sh
python3 -BS "$repo/scripts/accept.py" "$work/review/orders/snapshot.json" \
  "$work/review/orders/baseline.json" "$work/review/orders/candidate.json" \
  --verify "$work/out/proofs/orders.lean"
```

[Iceberg.Upgrade](https://github.com/shencebebetterme/lean-iceberg) reasons over the typed inventory. The expected multiplicity counts qualifying source positions after applicable position and equality deletes. Each accepted result is a permutation of that answer. `Replay.agree1` derives multiset agreement of the two accepted exports. A failed reader gets a row-count witness and a refutation. The per-table and batch summaries are deterministic Python computations. File decoding, faithful type conversion, artifact digests and the association of exports with real executions are trusted. An offline proof cannot authenticate the capture or cover a query outside the submitted slice.

This profile covers local v2 tables with Parquet files, a stable unpartitioned or identity specification, position deletes, bounded equality deletes and stable selected fields of type int, long, boolean, string, date or decimal. It excludes encrypted files, schema changes in selected fields, joins, aggregates and ordered pagination. The child [format](https://github.com/shencebebetterme/lean-iceberg) sets the row, cell and column limits. The runner accepts up to 64 checks, 64 MiB per input file, 128 MiB per comparison and 256 MiB per batch. A proof or time budget failure never certifies an incomplete read.

## Reproduce the measurements

The [recorder](live.py) uses PyIceberg for the order table and [Spark DataFrameWriterV2](https://iceberg.apache.org/docs/1.10.2/spark-writes/) with a local Hadoop catalog for the settlement table. It writes two settlement commits, then reads the first from the second metadata version. The exact projection includes identifiers beyond 2⁵³, dates and `DECIMAL(20,2)` values. The later commit doubles the three matching rows. Each connector uses a separate JVM. Fresh table UUIDs, snapshot IDs, file names and byte digests may differ, so the live check compares the logical observations and replays the new proofs.

```sh
python3 -m venv "$repo/.venv/legacy"
"$repo/.venv/legacy/bin/python" -m pip install -r "$repo/requirements-legacy.txt"
work=$(mktemp -d)
"$spark" -B -m integrations.iceberg.live --root "$root" --out "$work/captured"
python3 -BS -m integrations.iceberg.check --root "$root" --recaptured "$work/captured"
"$spark" -B -m integrations.iceberg.live --lineitem --root "$root" --out "$work/scale"
```

The optional [dbgen lineitem example](https://github.com/shencebebetterme/lean-iceberg) creates a fresh table and compares the two Spark releases plus DuckDB and PyIceberg. In the measured run, **6,005 physical rows** produced **882 matching rows** and **322 distinct projections**. Both proof pairs agreed on `rowsSHA256` beginning `611f23a67709b794`. Inspect `measurement.json`, `input/` and `report/` in the scale output. This is a correctness example. It makes no throughput or benchmark ranking claim.
