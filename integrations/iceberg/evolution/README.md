# Check Iceberg column renames and re-used names

[中文](README.zh-CN.md) · [Mapping theorem](Mapping.lean) · [PyIceberg table](sample) · [Spark SQL table](spark-sample) · [Standard Iceberg checks](../README.md) · [External results and JUnit](../COLUMNS.md)

An orders team renames `amount` to `net_cents`, then introduces a different optional `amount`. An old order for 1250 should project as `[1250,null]` in the two current columns. A Parquet union by name returns `[null,1250]`. The complete query returns nine rows either way.

This read-only profile checks a **specific local Iceberg v2 snapshot and projection** against physical Parquet field IDs. It is independent of the standard fixed-schema freezer. The latter continues to reject this evolution.

## Reproduce both outcomes offline

Run from the LeanFactory checkout. Use Python 3.11+, the [workspace Lean version](../../../lean-toolchain), and a trusted sibling [lean-iceberg](https://github.com/shencebebetterme/lean-iceberg/tree/aae04b61071303d7ac5c54eb661c441b9be17116) checkout. `--root` is the directory containing that repository. The verifier compiles private copies of the Lean sources, with no engine packages or databases needed.

```sh
app=integrations.iceberg.evolution
dir=integrations/iceberg/evolution
work=$(mktemp -d)
python3 -BS -m "$app" replay --root .. --input "$dir/sample" --out "$work/readers"
python3 -BS -m "$app" replay --root .. --input "$dir/sample" --verify "$work/readers"

rc=0
python3 -BS -m "$app" replay --root .. --input "$dir/sample" --name-control \
  --out "$work/wrong" || rc=$?
test "$rc" -eq 1
rc=0
python3 -BS -m "$app" replay --root .. --input "$dir/spark-sample" --name-control \
  --out "$work/filter" || rc=$?
test "$rc" -eq 1
python3 -BS -m integrations.iceberg.evolution.check --root ..
```

Both examples were generated through official write APIs. All three Iceberg readers returned the exact accepted rows, including multiplicity. The extra control deliberately reads the same physical files with DuckDB `read_parquet(..., union_by_name=true)` outside Iceberg. This is a realistic migration error. The Iceberg connectors themselves passed both examples.

| Writer and query | Physical rows | PyIceberg 0.12.0 | DuckDB 2.0.0 Iceberg | Spark 3.5.8 + Iceberg 1.10.2 | Name-only control |
|---|---:|---:|---:|---:|---:|
| [PyIceberg SQL catalog](fixture.py), order ID ≥ 9007199254740993 | 10 | 9 | 9 | 9 | 9, wrong columns |
| [Spark Hadoop catalog](spark_fixture.py), date and new-column null filter | 8 | 6 | 6 | 6 | 4, two missing |

In the orders table, ID 2 first meant `amount` and now means `net_cents`. New ID 4 took the name `amount` and moved before the renamed field. Two copies of `["east",1250,null]` disappear from the control. The Spark writer used SQL DDL, a date and `DECIMAL(20,2)`. Its new `amount IS NULL` filter should retain two east rows with a net amount of `"9007199254740993.25"`. Name matching puts that value in the wrong column and filters both rows out. See the [recorded Spark result](spark-sample/spark.json) and [control](spark-sample/by-name.json).

## Capture a local table

Use a trusted read-only table tree with its original paths. Choose an empty working location outside it. Use a local filesystem for temporary JVM files. Install the pinned Python dependencies, or reuse an existing live environment.

```sh
python3.13 -m venv "$work/venv"
py="$work/venv/bin/python"
"$py" -m pip install -r ../lean-iceberg/requirements.txt

# This fixture command writes a new local test table in an unused directory.
meta=$("$py" -B -m "$app" fixture --out "$work/orders")
query="$work/orders/query.json"
"$py" -B -m "$app" capture --root .. --metadata "$meta" --query "$query" \
  --name-control --out "$work/capture"
"$py" -B -m "$app" replay --root .. --input "$work/capture" \
  --metadata "$meta" --out "$work/verified"
"$py" -B -m "$app" replay --root .. --input "$work/capture" \
  --metadata "$meta" --verify "$work/verified"
```

To check this capture against an Arrow IPC or Parquet warehouse export, reuse this environment with `--decoder-python "$py"` in the [external result conversion](../COLUMNS.md).

For your table replace `meta` with an immutable `<table>/metadata/*.metadata.json` path and `query` with a JSON file. Supply the actual current snapshot ID from **that metadata file**. A valid example for the [recorded orders](sample/snapshot.json) follows.

```json
{
  "snapshotId": 2659181901123461991,
  "columns": ["region","net_cents","amount"],
  "predicates": [{"column":"order_id","op":"ge","value":9007199254740993}]
}
```

Use current, case-exact names. Predicates are conjoined. An empty array means no filter. Supported operations are `eq`, `lt`, `le`, `gt`, `ge`, `isNull` and `notNull`. Use JSON null for the last two. Use ISO dates, fixed-scale decimal strings, and exact JSON integers. Avoid routing snapshot IDs or amounts through floating point.

The capture runs PyIceberg and DuckDB. Add `--spark-python integrations/iceberg/.venv/bin/python` to collect the pinned Spark reader too. Choose `--name-control` at capture time only if you want the extra Parquet measurement. That control requires matching scalar types across a re-used name and the old field ID to be selected by the projection or predicates. The ordinary check also works when only the new optional field is selected. Older files then contribute nulls even with **zero** selected physical columns. Unrelated values are excluded from the capture.

Building a fixture again creates a new UUID, snapshot IDs and file paths. Capture every reader on the new table. A source recheck of the archived sample requires its original files.

To recreate the second table, install the [optional Spark tools](../README.md#install-optional-capture-tools) and use the same CLI.

```sh
spark=integrations/iceberg/.venv/bin/python
meta=$("$spark" -B -m "$app" spark-fixture --out "$work/settlements")
"$py" -B -m "$app" capture --root .. --metadata "$meta" \
  --query "$work/settlements/query.json" --spark-python "$spark" --name-control \
  --out "$work/settlement-capture"
"$py" -B -m "$app" replay --root .. --metadata "$meta" \
  --input "$work/settlement-capture" --out "$work/settlement-proof"
"$py" -B -m integrations.iceberg.evolution.check --root .. --live --spark-python "$spark"
```

## Decisions and evidence

A successful `capture` only records observations. A `replay` writes `result.json` and `acceptance.lean` to a new directory. Supply `--verify` to regenerate and compare the proof and result. Use the same `--name-control` and `--metadata` mode when verifying. Only regenerated code is run. With `--metadata`, the verifier also repeats the entire source scan and compares the layout and all file fingerprints before and after proof checking.

| Replay exit | Meaning |
|---:|---|
| 0 | The submitted Iceberg readers all passed. Require `verified=true`, `accepted=true` and the intended `checked` list. |
| 1 | A discrepancy is proved. Inspect each reader's `witness` and `evolution.nameReuse`. An intentional negative control also returns 1. |
| 2 | Invalid, unsupported, stale or incomplete evidence, engine failure, or proof failure. Block acceptance. |
| 3 | The deliberate control produced the same result on this query. This control cannot demonstrate a discrepancy and gives no release approval. |

- `capture.json` binds each asset's bytes and reader labels. `layout.json` records historical schemas, commit order, per-file physical ID order and selected original values. `snapshot.json` contains the normalized typed inventory, original file digests and query. Each reader returns ordinary `iceberg-result-v1` rows.
- [The independent scanner](source.py) reads the current Avro manifest list and every live entry. File sequence numbers identify each write schema. Physical Parquet IDs, names and types are checked against that schema. A physical field can be stricter about nulls than an optional table field. All row groups are read without pruning. The [Iceberg projection rule](https://iceberg.apache.org/spec/#column-projection) resolves a field by ID. Within this profile, a newly added optional ID missing in an older file produces null.
- [Lean](Mapping.lean) distinguishes an absent field from a present null. `present` proves a value follows its stable ID. `no_source_iff` and `missing_optional` justify null filling. `reused_name` proves the two mappings exchange a non-null value and a null under explicit freshness and uniqueness conditions. The certificate proves every aligned row equals the source of the existing multiset checker. `exact` covers counts and `origin0` traces a returned tuple to an original unfiltered row. A rejecting control proves its entire result agrees with physical name matching and that this changes the answer.
- This is finite evidence. Metadata and Avro decoding, Parquet field extraction, scalar encoding, engine execution, source stability and the trusted code checkout remain outside the Lean model. Digests detect changes and mixing across captures. They do not authenticate the producer. Protect the archive and certificate like customer data. The optional example of name reuse concerns a physical row and may precede filtering. An engine discrepancy is established separately by the measured projected counts.

## Deliberate limits

Trusted local Iceberg v2 tables only. The current snapshot and schema must agree. The profile needs one complete, retained, append-only history, one unpartitioned spec, v2 data manifests and unencrypted Parquet with all top-level IDs present for each write schema. Supported changes include renames, reordering and new optional fields with fresh increasing IDs. The profile blocks deletes, rewrites, promotions, drops, defaults, nested data, partition or branch evolution, ambiguous case changes, custom IO, symlinks and remote paths. All references must be plain absolute local paths, `file:/` or `file:///` URIs under the table root, without wildcard or percent encoding. The standard freezer remains unchanged.

At most 16 top-level fields with simple ASCII identifiers, 128 schemas, 512 snapshots, 128 manifests, 128 files, 16,384 physical rows and 65,536 selected input cells. Use int, long, boolean, string, date or decimal up to precision 38. The kernel timeout is 900 seconds per command. These are admission bounds. Complex inputs can exhaust resources sooner.
