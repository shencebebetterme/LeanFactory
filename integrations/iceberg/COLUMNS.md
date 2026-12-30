# Check an external reader against physical field IDs

[中文](COLUMNS.zh-CN.md) · [Evolution captures](evolution/README.md) · [Arrow IPC and Parquet imports](export/README.md) · [Approval and JUnit](../ACCEPTANCE.md) · [Flink bounded reads](flink/README.md)

Verify physical IDs, logical projections and result multiplicities together. Include PyIceberg, DuckDB, Spark and an extra warehouse export. An optional Parquet name-only union tests whether the query can distinguish renamed fields. Omit this control for a release.

## Try it

Run from LeanFactory. The workspace `root` contains the pinned `lean-iceberg` project. The replay needs no reader installations.

```sh
set -eu
root=..
w=$(mktemp -d)
data=integrations/iceberg/evolution/sample
python3 -BS -m integrations.iceberg.columns --root "$root" --capture "$data" --out "$w/good"
python3 -BS -m factory.acceptance iceberg "$w/good" --root "$root" --out "$w/pass"
python3 -BS -m integrations.iceberg.columns --root "$root" --capture "$data" \
  --name-control --out "$w/control"
rc=0
python3 -BS -m factory.acceptance iceberg "$w/control" --root "$root" --out "$w/stop" || rc=$?
test "$rc" -eq 1
cat "$w/stop/cases/iceberg/diffs/by-name.json"
```

The [orders example](evolution/sample) renames `amount` (ID 2) to `net_cents` and later adds another `amount` (ID 4). Both readings have nine rows. Matching by name loses two copies of `["east",1250,null]` and adds two copies of `["east",null,1250]`. Set `data=integrations/iceberg/evolution/spark-sample` to check a [Spark SQL table](evolution/spark-sample) with a filter. The name-only control returns four rows out of six.

## Use a warehouse export

1. [Capture your table](evolution/README.md) into `capture` with frozen metadata, the current snapshot, flat fields and a supported projection and predicate. Pin the same table UUID, snapshot and query explicitly at the warehouse and retain the actual execution information. Independently review and save the SHA-256 of `capture.json` as `capture_pin`.
2. Supply `exported` and its own `export_pin` using the [columnar import procedure](export/README.md). If the warehouse already emits `iceberg-result-v1` JSON, use that file directly with `--candidate`. Never add an expected snapshot ID to unidentified results.
3. Set `w` and `root` as above. Set `py` to the trusted Python with PyArrow 27.0.0, such as `$work/venv/bin/python` from the evolution capture. The command selects this decoder explicitly. Omitting `--decoder-python` uses `$root/lean-iceberg/.venv/bin/python`. Preserve the raw export and `normalized/import.json`.

```sh
python3 -BS -m integrations.iceberg.export convert --root "$root" --decoder-python "$py" \
  --snapshot "$capture/snapshot.json" --source "$exported" --source-sha256 "$export_pin" \
  --out "$w/normalized"
python3 -BS -m integrations.iceberg.columns --root "$root" --capture "$capture" \
  --expect-capture "$capture_pin" --candidate "$w/normalized/result.json" --out "$w/release"
python3 -BS -m factory.acceptance iceberg "$w/release" --root "$root" --out "$w/review"
python3 -BS -m factory.acceptance iceberg "$w/release" --root "$root" --verify "$w/review"
```

## Approve the reader before its result arrives

This example uses the [recorded Flink result](flink/sample/evolution). Register the engine and version with `--waiting`. The directory `inputs/iceberg/` matches the case ID in `plan.json`. Both [`intent` and `seal`](../ACCEPTANCE.md) take the plan file. The first binds the case's `evolution.json`, covering the snapshot, query, layout digest, readers and control mode. The second binds all inputs. The example computes digests locally. In production obtain the trusted capture, owner and final plan digests through an independent approval channel.

```sh
set -eu
root=..
w=$(mktemp -d)
example=integrations/iceberg/flink/sample/evolution
capture="$example/capture"
capture_pin=$(sha256sum "$capture/capture.json" | cut -d' ' -f1)
mkdir "$w/inputs"
printf '%s\n' '{"schema":1,"cases":[{"id":"iceberg","direction":"iceberg"}]}' > "$w/plan.json"
python3 -BS -m integrations.iceberg.columns --root "$root" --capture "$capture" \
  --expect-capture "$capture_pin" --waiting flink-iceberg-bounded 1.20.6+1.10.2 \
  --out "$w/inputs/iceberg"
python3 -BS -m factory.acceptance intent "$w/plan.json" --out "$w/intent.json"
owner=$(sha256sum "$w/intent.json" | cut -d' ' -f1)
rc=0
python3 -BS -m factory.acceptance batch "$w/plan.json" --root "$root" \
  --expect-intent "$owner" --out "$w/pending" || rc=$?
test "$rc" -eq 3

cp "$example/flink.json" "$w/inputs/iceberg/external.json"
python3 -BS -m factory.acceptance intent "$w/plan.json" --out "$w/after.json"
cmp "$w/intent.json" "$w/after.json"
python3 -BS -m factory.acceptance seal "$w/plan.json" --out "$w/sealed.json"
plan_pin=$(sha256sum "$w/sealed.json" | cut -d' ' -f1)
python3 -BS -m factory.acceptance batch "$w/sealed.json" --root "$root" \
  --expect-intent "$owner" --expect-plan "$plan_pin" --out "$w/review"
```

The initial check exits 3 with the baseline proof and awaits the candidate. After adding the normalized `iceberg-result-v1` as `external.json`, `cmp` confirms identical intent and the final check exits 0. Changing the approved engine or control mode changes the intent digest. Even after resealing, the original `--expect-intent` check rejects that change. A result with the wrong version or snapshot also blocks review.

Open `report.html` for versions, field changes, counts and locations. The certificate `cases/iceberg/proofs/Columns.lean` contains `bound`, `absentMeansOptional`, `readerN` per reader and `originN` for every passing reader including the external one. Numbering starts at 0 in `cases/iceberg/result.json` under `details.fieldReaders`. The files under `cases/iceberg/diffs/` compare each candidate with PyIceberg. Two readers making the same mistake can still fail the reference proof.

[Capture limits](evolution/README.md) apply. Use a local, unpartitioned append-only v2 table without type promotion or deletes. The [standard upgrade flow](README.md) supports position and equality deletes. The operator is responsible for data, capture and metadata provenance. An inconclusive name control exits 3 if there are no observed failures. Run `python3 -BS -m integrations.iceberg.check_columns --root ..` to exercise the controls and exact fixed-point amounts.
