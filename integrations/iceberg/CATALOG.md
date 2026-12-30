# Certify a query by catalog name and snapshot

[中文](CATALOG.zh-CN.md) · [Offline gate and query format](README.md) · [Measured outcomes](catalog_cases/measurement.json)

Use [catalog.py](catalog.py) when an operator can look up an approved table and read the original files at their original local paths. It loads one named table, freezes an explicitly selected Iceberg v2 snapshot, runs or imports two reader observations and invokes the same Lean gate as the offline workflow. A fresh check of the physical inventory and the catalog pointer precedes publication.

The live test found a missing pair of `["east", 100]` rows among six omissions in DuckDB 1.5.2 on a mixed-delete fixture. The proof locates both surviving rows in `data/b-east.parquet` at positions 0 and 1. DuckDB 2.0.0 and Spark with Iceberg 1.10.2 each returned all 18 expected rows. This is evidence for the recorded query, files and versions.

## Replay that case without a service

Run in the LeanFactory checkout with the [sibling verifier and Lean toolchain](README.md#try-the-archived-cases). No Spark or database installation is needed for this replay.

```sh
work=$(mktemp -d)
python3 -BS -m integrations.iceberg.check_catalog
python3 -BS -m integrations.iceberg.demo --scenario equality-regression --out "$work/case"
code=0
python3 -BS -m integrations.iceberg.run --root .. --input "$work/case" --out "$work/report" || code=$?
test "$code" -eq 1
cat "$work/report/diffs/returns.json"
```

For the accepted Spark observation use `--scenario equality`. For PyIceberg 0.12.0's explicit lack of equality-delete support use `--scenario equality-pending`. Each case uses the same [frozen inventory](catalog_cases/snapshot.json). The proof for the pending case covers only the completed DuckDB baseline.

## Look up your table

Install the [reader environment](README.md#install-optional-capture-tools) under the trusted sibling `lean-iceberg/.venv`. Only comparisons involving Spark need Java and the Spark environment. Run the following in the hub checkout. Replace the example table root, UUID, query, snapshot and catalog address with independently approved values. The [query JSON](README.md#freeze-a-query-and-record-both-versions) must name the same snapshot. Use a new output directory for each call.

```sh
work=$(mktemp -d)
table=/warehouse/analytics/orders
uuid=00000000-0000-0000-0000-00000000125d
query=/reviews/orders.json
snapshot=202
python3 -BS -m integrations.iceberg.catalog --root .. \
  --rest https://catalog.example/iceberg --prefix warehouse \
  --namespace analytics --table orders --table-root "$table" --table-uuid "$uuid" \
  --snapshot "$snapshot" --query "$query" --compare spark-upgrade --out "$work/review"
cat "$work/review/catalog.json"
cat "$work/review/report/result.json"
```

A local Iceberg SQL catalog in SQLite is also supported. This example uses DuckDB as the baseline and PyIceberg as the candidate.

```sh
python3 -BS -m integrations.iceberg.catalog --root .. \
  --sqlite /catalog/warehouse.sqlite --catalog-name warehouse \
  --namespace analytics --table orders --table-root "$table" --table-uuid "$uuid" \
  --snapshot "$snapshot" --query "$query" --out "$work/sql"
```

| Mode | Observations |
|---|---|
| `--compare duckdb-pyiceberg` (default) | DuckDB 2.0.0 and PyIceberg 0.12.0 |
| `--compare duckdb-spark` | DuckDB 2.0.0 and Spark 3.5.8 with Iceberg 1.10.2 in row mode |
| `--compare spark-upgrade` | Spark 3.5.8 with Iceberg 1.9.2 and 1.10.2 in separate row-mode JVMs |
| `--compare spark-vectorized` | Iceberg 1.10.2 on Spark in row and vectorized modes |
| `--freeze-only` | Produces `snapshot.json` and `catalog.json`. Exit 0 means capture completed. No reader verdict or proof is issued. |
| `--results BASELINE.json CANDIDATE.json` | Imports [external observations](README.md#bring-an-independent-engine) and compares them against a new independent capture. A candidate may be a pending notice. |

For an external upgrade test, first use `--freeze-only`. Have both engines check the supplied binding and read that exact snapshot. Repeat the same catalog command with `--results` and a fresh `--out`. Optionally pass `--metadata-sha256 HEX` from a trusted prior capture. A changed metadata file, query or inventory invalidates the old exports even if the projected rows happen to agree. Keep `input/` for offline replay or use [pack](pack.py) to combine checks from several tables.

Completed checks publish `catalog.json`, `input/` and `report/`. The receipt records the source kind, binding, head snapshot, physical counts and status. The [normal exit codes](README.md#read-and-verify-a-decision) apply. Exit 1 includes a Lean refutation. Exit 3 keeps the baseline proof for an incomplete candidate. A malformed response, unauthorized path, unrecognized reader failure or pointer change exits 2 without publishing a directory.

## Access and consistency boundaries

* Supply the REST origin or SQLite file on the operator command line. The default [offline entry point](run.py) accepts data only. A batch cannot specify a catalog, SQL statement, plugin, interpreter or executable.
* Grant only [loadTable](https://github.com/apache/iceberg/blob/apache-iceberg-1.10.2/open-api/rest-catalog-open-api.yaml) for the named table. The REST client issues `GET <base>/v1/[<prefix>/]namespaces/<namespace>/tables/<table>?snapshots=all`. Use a single namespace component and simple ASCII identifiers. The client skips configuration discovery, redirects, proxy settings, credential vending and server-provided IO settings.
* Use a trusted HTTPS origin. For bearer authentication add `--bearer-env` and let the operator's secret manager supply `LEANFACTORY_ICEBERG_TOKEN`. The process removes this variable before starting readers. It never saves the origin, headers, account, catalog name, raw response or token. Plain HTTP is limited to unauthenticated `127.0.0.1`. No OAuth exchange or refresh is attempted.
* For SQLite grant read access to a trusted database with `iceberg_tables`. Each lookup opens a new `mode=ro` connection, sets query-only mode and binds all identifiers in the selection. Use a [rollback-journal database](https://www.sqlite.org/fileformat2.html#file_format_version_numbers). The client declines WAL mode because opening a [WAL database](https://www.sqlite.org/wal.html#read_only_databases) can create companion files.
* Mount a trusted table read-only with permission to read all relevant metadata, manifests and Parquet files. This route assumes authorization to inspect the physical rows, including deleted values. Treat the evidence as sensitive. Do not use a catalog grant alone to bypass row or column restrictions.
* The catalog pointer must name an existing `<table-root>/metadata/*.metadata.json` under the separately authorized root. Storage supports unambiguous local absolute paths, `file:/` and `file:///` URIs. Symlinks, encoded paths, custom IO and remote objects are outside the profile. No S3 mirror or cloud credentials are used. Moving the table by editing URIs can invalidate position deletes. The freezer matches the original delete target URI exactly to a live data URI.
* The reader pins the metadata bytes and the requested retained snapshot, even when the head is newer. It samples the pointer before capture, after reading and after proof verification and physical recheck. All three must agree on the original URI, metadata digest and head. A metadata-only commit can invalidate the run. Retry from a fresh capture and keep the approved snapshot ID. These observations do not provide a lock, detect a transient change reverted between reads or cover an update after the final read. Protect the storage from concurrent in-place edits and snapshot expiry during capture.
* Lean checks the frozen inventory and submitted results. The catalog lookup, file decoding, provenance of supplied reader exports and application of deployment policy remain outside the proof. The [bounded table profile](README.md#read-and-verify-a-decision) applies.

## Reproduce the local catalog measurement

The [live test](catalog_live.py) creates two synthetic tables on local disk with a disposable PyIceberg SQL catalog. Apache Iceberg's [RESTCatalogServlet](https://github.com/apache/iceberg/blob/apache-iceberg-1.10.2/core/src/test/java/org/apache/iceberg/rest/RESTCatalogServlet.java) and [RESTCatalogAdapter](https://github.com/apache/iceberg/blob/apache-iceberg-1.10.2/core/src/test/java/org/apache/iceberg/rest/RESTCatalogAdapter.java) 1.10.2 run in Jetty 11.0.26 on a loopback port. The Java JDBC catalog opens the same SQLite database read-only. A Jetty filter limits the test service to the two exact table GETs. This uses the Apache test servlet and local files. No managed catalog, S3 account or external warehouse is involved.

After [installing the capture tools](README.md#install-optional-capture-tools), use Java 17 and the following commands. The runtime installer checks the [pinned Maven and Spark JAR hashes](rest-jars.json). The live command rechecks them locally.

```sh
dir=integrations/iceberg
repo=../lean-iceberg
spark="$dir/.venv/bin/python"
python3 -m venv "$repo/.venv/legacy"
"$repo/.venv/legacy/bin/python" -m pip install -r "$repo/requirements-legacy.txt"
"$spark" -m pip install -r "$dir/requirements-rest.txt"
"$spark" -B -m integrations.iceberg.rest_runtime
work=$(mktemp -d)
"$spark" -B -m integrations.iceberg.catalog_live --root .. --out "$work/live"
python3 -BS -m integrations.iceberg.check --root .. --catalog-cases "$work/live/catalog_cases"
```

The [measurement](catalog_cases/measurement.json) records 31 table GETs. Both catalog routes returned the same 9 projected rows from snapshot 202 while the head was 303. A separate fixture writer made a real property commit before the second lookup, then a real append before the final lookup in another run. Both runs discarded the unpublished results. After refreshing the pointer, snapshot 202 still returned the same rows. The test also checks stale pins, stale exports, database and file immutability during reads, both historical reader discrepancies and both incomplete readers.
