# Read one Iceberg snapshot with Apache Flink

[中文](README.zh-CN.md) · [Upgrade protocol](../README.md) · [Field IDs](../COLUMNS.md)

Use a local **Flink 1.20.6 + Iceberg 1.10.2** batch job to measure an upgrade candidate or a baseline. The output is a standard `iceberg-result-v1` named `flink-iceberg-bounded`. Run the commands from LeanFactory with Python 3.11+, Lean 4.35.0 and a trusted sibling [lean-iceberg](https://github.com/shencebebetterme/lean-iceberg/tree/aae04b61071303d7ac5c54eb661c441b9be17116) checkout.

## Replay the recordings offline

```sh
app=integrations.iceberg.flink
dir=integrations/iceberg/flink
work=$(mktemp -d)
python3 -EBS -m "$app.check" --root ..
python3 -EBS -m integrations.iceberg.pack --out "$work/batch" --case ledger \
  "$dir/sample/ledger/snapshot.json" "$dir/sample/ledger/flink.json" "$dir/sample/ledger/duckdb.json"
python3 -EBS -m integrations.iceberg.run --root .. --input "$work/batch" --out "$work/review"
```

The offline check regenerates Lean proofs without a JVM. Each [recording](sample/) comes from a local test table. Counts include duplicates.

| Snapshot and query | Flink | Other measurements |
|---|---:|---|
| [Orders](sample/orders), historical 202 while current is 303, 48 physical rows, position deletes | 9 | DuckDB 2.0.0 also 9. PyIceberg 0.10.0 returned 10, including four copies of `["tea",5,true]` where three survive. |
| [Ledger](sample/ledger), 303, 27 physical rows, position and equality deletes, nullable composite keys, rewrite | 18 | DuckDB 2.0.0 also 18. DuckDB 1.5.2 returned 12 and lost both `["east",100]` copies. |
| [Renamed and reused field](sample/evolution), three append commits | 9 | PyIceberg 0.12.0 and DuckDB 2.0.0 agree. A deliberate Parquet union by name returns 9 with wrong values. |

Use `legacy.json` as the candidate in either of the first two cases to get a refutation. The physical witness identifies matching deleted or surviving positions. A projected duplicate alone cannot identify its source record.

## Why four matching Spark reads still leave the upgrade pending

[These recordings](sample/mixed/) use one physical inventory, snapshot 303, projection and filter. The 27 input rows have position deletes, partition-scoped equality deletes and a global equality delete. DuckDB 2.0.0 and Spark 3.5.8 with Iceberg 1.9.2 and 1.10.2, each with vectorization disabled and enabled, all returned 17 rows. The multiset digest starts with `83225e4e3d699b02`. The option records the requested execution mode. Individual file readers may use other execution paths internally.

Flink failed during split assignment. [flink.json](sample/mixed/flink.json) records the absence of a result. The plan requires four Spark comparisons and one Flink comparison, each against DuckDB. Lean checks the reference rows and each completed read. Even with four matches, the review exits 3 and emits no registrable snapshot.

```sh
python3 -EBS -m factory.acceptance init --only iceberg --scenario waiting --out "$work/mixed"
rc=0
python3 -EBS -m factory.acceptance batch "$work/mixed/plan.json" --root .. --out "$work/decision-mixed" || rc=$?
test "$rc" = 3
```

Keep the independent approval of `inputs/iceberg/batch.json`. Once the same job succeeds, replace `flink-mixed/pending.json` with the actual `flink-mixed/candidate.json` in a new workspace copy. Preserve the prior report. Check the original intent digest, seal the new input and [repeat the review](../../ACCEPTANCE.md). A Spark export fails the reader check. Dropping the required job or changing its version changes the approval digest. A new snapshot, table rewrite or connector upgrade needs separate approval. These fixtures reuse a synthetic UUID across the mixed and `ledger` tables. Keep their inventories in separate reviews.

## Read a local table

Use a trusted Java 17 executable and the pinned reader environment. The live run used Temurin 17.0.9+9 on Linux. Only the explicit installer fetches libraries. Keep the cache, scratch space and new output paths outside the table.

```sh
python3.13 -m venv "$work/venv"
py="$work/venv/bin/python"
"$py" -m pip install -r ../lean-iceberg/requirements.txt
java="$JAVA_HOME/bin/java"
cache="$work/jars"
python3 -EBS -m "$app.runtime" --cache "$cache" --install
python3 -EBS -m "$app.runtime" --cache "$cache"

# Replace these two lines with your original metadata file and query path.
meta=$("$py" -B ../lean-iceberg/scripts/upgrade_fixture.py "$work/demo" --rows-per-file 16)
query="$work/demo/query.json"

"$py" -B ../lean-iceberg/scripts/upgrade.py --metadata "$meta" --query "$query" \
  --duckdb-only --out "$work/frozen"
"$py" -EB -m "$app" --root .. --java "$java" --cache "$cache" --metadata "$meta" \
  --snapshot "$work/frozen/snapshot.json" --out "$work/flink.json"
python3 -EBS -m integrations.iceberg.pack --out "$work/live" --case upgrade \
  "$work/frozen/snapshot.json" "$work/frozen/duckdb.json" "$work/flink.json"
python3 -EBS -m integrations.iceberg.run --root .. --input "$work/live" --out "$work/decision"
```

The [query](sample/orders/snapshot.json) is the `query` object alone. Supply the exact positive integer `snapshotId`, ordered `columns` and conjunctive `predicates`. Use `--freeze-only` instead of `--duckdb-only` when you already have another reader. For an [evolution capture](../evolution/README.md), pass `--evolution` and that capture's `snapshot.json` to the Flink command. Use this same pairing with an existing recording.

```sh
ev="$dir/sample/evolution"
python3 -EBS -m integrations.iceberg.columns --root .. --capture "$ev/capture" \
  --candidate "$ev/flink.json" --out "$work/columns"
python3 -EBS -m integrations.iceberg.columns --root .. --input "$work/columns" --out "$work/checked"
```

## Execution and limits

* [The driver](driver.py) repeats the physical scan and verifies the complete frozen inventory. [The Java job](BoundedRead.java) receives only table identity, typed fields and query settings. It pins the explicit metadata file and snapshot in the [FLIP-27 source](https://iceberg.apache.org/docs/1.10.2/flink-queries/), checks boundedness and runs with parallelism one. The connector applies deletes and filters. The sink preserves projection order, nulls, Unicode and exact integers, dates and decimals.
* The exporter requires successful blocking execution, a job ID, matching runtime versions, request and spool hashes and the sink's row count. It rechecks source bytes, snapshot and jars before publishing a new file. Exit 0 means a complete measurement. Exit 2 leaves no new result. The separate Lean review exits 0 for acceptance, 1 for refutation, 2 for invalid input or a failed check and 3 when pending.
* **Observed limitation.** A partitioned table with a global equality delete under another spec (data 0, delete 1) failed during split assignment with `Invalid partition spec id from content file`. The DuckDB baseline passed with 17 rows. Record an absent candidate using `pack --waiting ID SNAPSHOT BASELINE flink-iceberg-bounded 1.20.6+1.10.2`. A fully unpartitioned variant passed with 14 rows.
* Use immutable local v2 Parquet files in the supported [freezer profile](../README.md). Standard limits include 65,536 physical rows, 16 selected columns and 8,192 delete records. The separate evolution profile accepts only its append-only subset. No catalog credentials, remote files, custom I/O, fallback name maps or streaming. Use a trusted host, cache, checkout and input tree. The [listener settings](https://nightlies.apache.org/flink/flink-docs-release-1.20/docs/deployment/config/) bind to IPv4 loopback. Run in an isolated account with read-only table access. The capture contains row values. Lean proves the projected multiset for the supplied evidence, assuming faithful decoding and measurement. The job receipt is a local consistency check, without remote attestation.

## Reproduce and audit

```sh
"$py" -EB -m "$app.live" --root .. --java "$java" --cache "$cache" --trace --dbgen
```

With `--spark`, use the [interpreter with Spark and both connectors installed](../README.md). This regenerates the mixed table, checks the actual Flink diagnostic, then uses four fresh Spark JVMs on that same snapshot. `--out` retains the test tables, exports, traces and proofs in a new directory. It may contain partial debugging files on interruption. Read `required-proof/result.json` after successful completion.

```sh
TMPDIR=/tmp "$py" -EB -m "$app.live" --root .. --java "$java" --cache "$cache" \
  --trace --dbgen --spark integrations/iceberg/.venv/bin/python --out "$work/readers"
```

`--trace` requires Linux `strace` and checks bind and connect addresses. `--dbgen` adds two real PyIceberg commits using DuckDB's generator. The date and decimal query selected 882 of 6,005 rows with 322 distinct projections. Add `--legacy PATH_TO_PYTHON` with a separate [legacy environment](https://github.com/shencebebetterme/lean-iceberg/blob/aae04b61071303d7ac5c54eb661c441b9be17116/requirements-legacy.txt) to remeasure the two older readers. Temporary fixture paths and metadata hashes vary between runs.

[Runtime pins](runtime.py) include the exact [Apache Flink libraries archive](https://pypi.org/project/apache-flink-libraries/1.20.6/) URL, its SHA-256 and each selected jar digest. The seven extracted jars matched the [Apache binary release](https://archive.apache.org/dist/flink/flink-1.20.6/) byte for byte after checking its published SHA-512. The remaining four SHA-256 pins cover [Iceberg](https://repo.maven.apache.org/maven2/org/apache/iceberg/iceberg-flink-runtime-1.20/1.10.2/), both Hadoop client jars 3.4.2 and Eclipse ECJ 3.39.0 from Maven Central. ECJ compiles the fixed source in a private directory with annotation processing disabled. No jars or build products are tracked.
