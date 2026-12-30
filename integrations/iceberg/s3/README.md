# Verify an Iceberg snapshot stored under `s3://`

[中文](README.zh-CN.md) · [Offline contract](../README.md) · [Measured outcomes](sample/measurement.json) · [Object receipt](sample/storage.json)

This adapter takes an approved table prefix, metadata object, table UUID, snapshot ID and [structured query](../README.md#freeze-a-query-and-record-both-versions). It reads original S3 objects and produces a portable batch for the Lean verifier. It never discovers the latest metadata key. Obtain the key independently from your catalog or change record.

**What the local service measured.** The table head was 303. At snapshot 202, DuckDB 2.0.0 and PyIceberg 0.12.0 both returned 9 rows. PyIceberg 0.10.0 returned 10, with a fourth copy of `["tea", 5, true]`. The proof identifies a matching position delete in `data/region=west/orders-2.parquet` at offset 2. The two current engines fetched the delete object, while the historical PyIceberg scan issued no GET for that object. The observations cover this query and these versions. The service was an isolated local Moto S3 emulator. No cloud account was used.

## Replay without storage or engine access

Run from the LeanFactory checkout with Python 3.11+, the trusted sibling verifier and its [Lean toolchain](../README.md#try-the-archived-cases). The offline check uses only the standard library and Lean. It verifies both the accepted batch and the archived counterexample.

```sh
dir=integrations/iceberg/s3
work=$(mktemp -d)
python3 -BS -m integrations.iceberg.s3.check --root ..
python3 -BS -m integrations.iceberg.run --root .. --input "$dir/sample/input" --out "$work/pass"
table="$dir/sample/input/table"
python3 -BS -m integrations.iceberg.pack --out "$work/legacy" \
  --case orders "$table/snapshot.json" "$table/candidate.json" "$dir/sample/legacy.json"
code=0
python3 -BS -m integrations.iceberg.run --root .. --input "$work/legacy" --out "$work/fail" || code=$?
test "$code" -eq 1
cat "$work/fail/diffs/orders.json"
```

## Read an approved table

The capture environment uses Botocore for request signing, Fastavro and Arrow for independent physical reads. Install the sibling's reader packages for native comparisons. For `--freeze-only` or `--results`, the sibling checkout is still required, and its reader environment can be omitted.

```sh
dir=integrations/iceberg/s3
repo=../lean-iceberg
python3 -m venv integrations/iceberg/.venv/s3
s3python=integrations/iceberg/.venv/s3/bin/python
"$s3python" -m pip install -r "$dir/requirements.txt"
python3 -m venv "$repo/.venv"
"$repo/.venv/bin/python" -m pip install -r "$repo/requirements.txt"
```

Use a trusted HTTPS **path-style** endpoint with a fixed region. Grant permission to read just the approved object prefix, including the data retained in deleted rows. Supply `LEANFACTORY_S3_ACCESS_KEY_ID`, `LEANFACTORY_S3_SECRET_ACCESS_KEY` and, if needed, `LEANFACTORY_S3_SESSION_TOKEN` from a secret manager. The production adapter removes these variables before it starts readers. It never consults AWS profiles, instance metadata or a credential vending service. The operator controls the endpoint, trusted checkout and installed tools. Keep those arguments separate from untrusted input files.

Replace every example locator, ID and the query file below. The query's `snapshotId` must equal `--snapshot`.

```sh
work=$(mktemp -d)
prefix=s3://evidence-lake/analytics/orders
metadata="$prefix/metadata/v1.metadata.json"
"$s3python" -B -m integrations.iceberg.s3 --root .. \
  --endpoint https://storage.example --region us-east-1 \
  --table-root "$prefix" --metadata "$metadata" \
  --table-uuid 00000000-0000-0000-0000-000000004665 --snapshot 202 \
  --query /reviews/orders.json --require-versioned --out "$work/review"
cat "$work/review/storage.json"
cat "$work/review/report/result.json"
```

* The default `--compare duckdb-pyiceberg` uses DuckDB 2.0.0 and PyIceberg 0.12.0. `--compare pyiceberg-legacy` and `--compare duckdb-legacy` compare the current engine with a pinned historical version. Install the legacy environment below for those two cases.
* To use exports from your clusters, first add `--freeze-only`. This writes `snapshot.json` and `storage.json`. Exit 0 in this mode means the objects were captured. It issues no reader verdict. Have both engines check the binding and export [the exact result format](../README.md#bring-an-independent-engine). Repeat the same command with `--results BASELINE.json CANDIDATE.json`, `--objects-sha256 HEX` from the trusted first receipt and a new `--out`. An optional `--metadata-sha256 HEX` pins the original metadata bytes.
* A completed run publishes `input/`, `report/` and `storage.json`. The ordinary [exit codes](../README.md#read-and-verify-a-decision) apply. Acceptance is 0, refutation is 1 and an unavailable candidate with a verified baseline is 3. A failed read, identity change or invalid binding exits 2 and publishes no directory. Pass `input/` directly to the offline runner or combine checks using [pack](../pack.py).

## What gets checked

1. Only an approved `s3://bucket/prefix` and its descendants are eligible. Bucket and prefix comparisons are exact. Key segments admit ASCII letters, digits, dots, underscores, hyphens and equals signs. Empty, dot and parent segments, encoded paths, user information, query strings and fragments are rejected. The metadata key must be `metadata/*.metadata.json`. The table UUID and root must match. No redirect, endpoint discovery, object listing or write is performed.
2. The [storage adapter](store.py) checks [HEAD](https://docs.aws.amazon.com/AmazonS3/latest/API/API_HeadObject.html) and makes a full [conditional GET](https://docs.aws.amazon.com/AmazonS3/latest/API/API_GetObject.html) with `If-Match`. It checks ETag, size, modification time and version ID, and separately computes SHA-256 of the body. Use `--require-versioned` to reject missing or null version IDs. Without versioning a replacement that preserves all observed values may be indistinguishable.
3. A private instance of the sibling freezer resolves validated S3 URIs to temporary copies of the exact bytes. The metadata, Avro manifests, Parquet data and position-delete targets keep their original S3 URIs. No path rewriting occurs. Live files are independently decoded even when a reader prunes a partition. A delete target must exactly match a live data URI.
4. The native DuckDB HTTPFS and PyIceberg Arrow S3 clients read the original URIs through a short-lived [loopback relay](relay.py). Its transient session token and exact object allowlist separate readers from production credentials. Each engine GET triggers a fresh signed upstream GET. Even for a byte range, the relay checks the full body against the frozen digest before returning the requested slice. It never serves the freezer's local copies. The read bound per engine is 4,096 requests and 1 GiB upstream body bytes.
5. After the Lean check, every object is read again, including objects skipped by the readers. The receipt includes relative keys, content digests, opaque identity digests and native reader GET sets. `objectsSHA256` hashes the canonical JSON array of object records in path order. It can distinguish byte-identical versions. There is no cross-object transaction or lock. A transient change reverted between observations and changes after the last read are outside the guarantee.
6. The [bounded Iceberg profile](../README.md#read-and-verify-a-decision) applies. Storage limits are 16 MiB of metadata, 64 MiB per object, 256 MiB total and 1,536 objects. Reserve private temporary space for original object bytes. Evidence includes physical data and deleted values. Keep it confidential. The adapter omits connection settings, raw object version IDs and authentication headers. Lean checks query results against the frozen inventory. It does not authenticate S3, prove the capture or certify an unobserved query.

## Reproduce with a real local S3 API

After installing the tools above, run the following from the hub checkout. The [live test](live.py) starts Moto 5.1.14 on an ephemeral loopback HTTP port with synthetic credentials. `--loopback-fixture` accepts only this form of local endpoint and refuses operator credentials. Only the separate test writer creates or changes objects. Tests ran on Linux with CPython 3.13.2.

```sh
"$s3python" -m pip install -r "$dir/requirements-live.txt"
python3 -m venv "$repo/.venv/legacy"
"$repo/.venv/legacy/bin/python" -m pip install -r "$repo/requirements-legacy.txt"
work=$(mktemp -d)
"$s3python" -B -m integrations.iceberg.s3.live --root .. --out "$work/live"
python3 -BS -m integrations.iceberg.s3.check --root .. --sample "$work/live/sample"
```

[PyIceberg and Arrow](fixture.py) write the source objects at their S3 URIs. Both current engine clients also run **directly against Moto without the relay**. Importing those outputs with `--results` reproduces the relayed proof and verdict. Snapshot 101 returns a complete empty result. Snapshot 202 covers 10 objects and 48 physical data rows.

The test injects a redirect, a real manifest with a foreign bucket, a stale position target and altered HTTP bodies during a reader GET and the final recheck. A separate writer uploads an identical object with a new version and unchanged ETag immediately before the final HEAD. The stale capture and old object-set pin both fail. Suspending versioning and writing a null-version object also fails strict mode. These are controlled fault cases. They do not measure a cloud provider's IAM, TLS or consistency guarantees.
