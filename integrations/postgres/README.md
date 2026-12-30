# Reconcile a PostgreSQL batch with CCTP

[中文](README.zh-CN.md) · [Six SQL relations](schema.sql) · [Snapshot reader](source.py) · [Joint proof](../credit/README.md)

Two invoices for one token each can show the correct balances after a merchant assigns both arrivals to the wrong customers. This adapter reads the order register, the bridge's own records and the merchant's committed ledger independently. It preserves the wrong assignment for the joint verifier to diagnose. It never builds proposed journal rows from RPC events.

## Run the private exercise

Run from the LeanFactory root as an unprivileged user. The exercise uses Python 3.11+, Psycopg 3, a local PostgreSQL server installation, Lean and the sibling projects in the [credit setup](../credit/README.md). The tested environment was Linux x86-64, Python 3.13, PostgreSQL 16.16 and Psycopg 3.3.11. The Python driver is needed only for PostgreSQL access. Use a new output directory.

```sh
work=$(mktemp -d)
python3 -m venv "$work/env"
pgpy="$work/env/bin/python"
"$pgpy" -m pip install -r integrations/postgres/requirements.txt
pgbin=$(pg_config --bindir)
test -x "$pgbin/initdb" && test -x "$pgbin/pg_ctl"
"$pgpy" -B -m integrations.postgres.check --pg-bin "$pgbin" --root .. --out "$work/demo"
```

For a local build without a system install, the sibling [lean-cdc setup](https://github.com/shencebebetterme/lean-cdc#recapture-on-postgresql) provides a tested compiler recipe. Set `pgbin=../lean-cdc/.venv/pg/bin` in that workspace. Use a short `TMPDIR` such as `/tmp` for the Unix socket.

[The exercise](check.py) creates a temporary database with TCP disabled, a private Unix socket and a reader with SELECT access to the six relations. It clears inherited connection settings before startup. Only the test writer executes [demo.sql](demo.sql) and the intentional faults. It stops the server before running the joint Lean checks. The contract recordings come from the local Ganache cases [with Hook](../credit/sample) and [with FiatToken and Iris](../credit/sample-iris). No external database, RPC endpoint, private key or payment is used.

| Directory under `demo/` | Expected joint verdict | What to inspect |
|---|---|---|
| `normal`, `plain` | accepted | Each packet matches its independent reference byte for byte. The plain path includes Iris. |
| `wrong` | refuted | [Ranking by amount](wrong.sql) swaps two arrivals. Only the merchant journal changes. |
| `reassigned` | refuted | Swapping the registered addresses too makes both local checks pass. The joint invoice check fails. |
| `wrong-bridge` | refuted | The bridge records the wrong block-wide log index. |
| `waiting` | pending | Five confirmations are required. No merchant journal entry is eligible. |
| `rollback` | pending | The [next commit](rollback.sql) removes both mints. The cumulative posted balance is zero. |
| `restored` | accepted | The [third commit](restore.sql) restores the original events. Net changes are +2, −2 and +2 tokens. |

See `demo/reviews/CASE/result.json` and `CreditRelease.lean` for the decisions and proofs. The concurrency test waits until PostgreSQL reports the reader blocked at the final balance query, then commits the rollback and releases the lock. `demo/concurrent` must still equal `demo/normal`. A new export observes both cuts and rejects the old RPC tip. The exercise also checks missing rows, NULLs, duplicates, chain mismatches, numeric limits and redacted errors.

## Connect a merchant

A DBA can expose the columns in [schema.sql](schema.sql) using trusted views or tables. Keep each batch's order register independent of the transaction feed. Grant the export role schema USAGE and SELECT on the six named relations. The exporter never runs the fixture SQL. Use a [libpq service](https://www.postgresql.org/docs/16/libpq-pgservice.html) and, if needed, a separate [password file](https://www.postgresql.org/docs/16/libpq-pgpass.html) with Unix mode 0600. A local socket service could look like this.

```ini
[merchant_review]
host=/run/postgresql
port=5432
dbname=merchant
user=ledger_reader
```

Keep connection configuration outside the evidence. Supply the service name through `LF_PG_SERVICE`. No CLI connection strings or SQL fragments are accepted. Choose a non-sensitive ASCII batch ID of up to 96 letters, digits, underscores, dots or hyphens, starting with a letter, digit or underscore.

```sh
export PGSERVICEFILE=/private/path/pg_service.conf
export LF_PG_SERVICE=merchant_review
"$pgpy" -B -m integrations.postgres --batch batch_42 --out "$work/sql"
```

This exports `bridge/journal.json`, `merchant/policy.json`, `merchant/journal.csv` and `merchant/balances.csv`. It opens one [REPEATABLE READ READ ONLY](https://www.postgresql.org/docs/16/sql-set-transaction.html) transaction, checks both settings on the server, executes six bounded, parameterized SELECTs and rolls back. SQL statements have a 30-second timeout and lock waits a 10-second timeout. The name of the service, connection details and SQL error bodies stay out of the summary. Exit 0 means the files were exported. Exit 2 means the export failed.

## Run a single cut through SQL, RPC and Lean

[The joint command](reconcile.py) opens one database snapshot and closes it before the first RPC read. It checks the independently chosen transactions and deployment, captures both branches once and matches the exact merchant head height and hash. It passes the captured bytes to [the locked RPC review](../rpc/reconcile.py) with a separate environment that omits database and HTTP credentials. The packet is published only after the SQL and RPC files have survived the replay byte for byte.

For a private end-to-end test, use the Python and PostgreSQL paths from the exercise above and clean sibling checkouts at the revisions in [projects.json](../../projects.json). In an empty workspace `python3 -BS -m factory.acceptance setup credit --root ..` downloads and builds those revisions. The following test uses an isolated PostgreSQL server and saved observations. The final command also deploys the local [Ganache fixtures](ganache.mjs) through the [credit exercise dependencies](../credit/README.md).

```sh
"$pgpy" -B -m integrations.postgres.check_reconcile --pg-bin "$pgbin" --root .. --out "$work/flow"
"$pgpy" -B -m integrations.postgres.check_reconcile --pg-bin "$pgbin" --root .. --out "$work/loopback" --live
```

During `check_reconcile --live` both providers listen on loopback only. The test compares the captured plans and review digests against the saved Hook and plain FiatToken/Iris cases. Open `$work/flow/hook/recorded/review/report.html` to inspect the accepted review. In `hook/reassigned` both individual checks pass and the invoice registry is refuted. A missing receipt yields pending. A wrong SQL head, changed approval or multiple cuts block publication. The test also verifies the sealed first review again after committing a rollback.

For a merchant batch, configure `LF_PG_SERVICE` as above and choose an independent `transactions.json`, such as the one in `$work/flow/hook/transactions.json`. Use schema 1 with `source` and `destination` transaction hash arrays. Pin the source with `sourceAnchor` containing `height` and `hash`. Set `destinationTip` to the SQL cut height. The destination selection must equal the bridge journal's transaction set. Without an explicit tip the RPC reader derives a minimal window, whose head must still match SQL. The recording needs `bridge/source.json` and `bridge/destination.json`, plus `merchant/views.json` for a busy block.

```sh
"$pgpy" -B -m integrations.postgres.reconcile --root .. --batch batch_42 \
  --transactions /private/path/transactions.json --deployment /private/path/deployment.json \
  --recorded /private/path/recording --canonical --bulk --out "$work/joint"
python3 -BS -m factory.acceptance batch "$work/joint/plan.json" \
  --root .. --verify "$work/joint/review"
```

- For plain burns replace `--deployment FILE` with `--iris DIR` containing the independent [Iris registration, orders and responses](../iris/README.md).
- Only when explicitly collecting from approved providers, replace `--recorded DIR` with `--live` and supply `LF_SOURCE_RPC` and `LF_DESTINATION_RPC` through the environment. `--canonical` requests historical calls by canonical block hash. `--bulk` uses destination block receipts. Omit either if the provider lacks it.
- Approval pins are optional. `--expect-snapshot` takes `snapshotSHA256` from the independent four-file export above, covering the projected files, chain and domain IDs and ordered SQL tips. `--expect-selection` pins the raw transaction selection. `--expect-intent` pins the owner file digest from `factory.acceptance intent` for a single case named `credit`. Keep approvals outside the output. Use `--expect-plan` and `--expect-intent` with `batch --verify` for an independently pinned replay.
- `postgres.json` is the completion marker with the original acquisition mode and digests. `snapshot.json` records the SQL projection. `collection.json` describes the offline replay, so its transport is always `recorded`. The joint report and proof are under `review/`. An early Iris refutation uses `iris-proof/` and `unmatched/`. Missing observations during acquisition (3) and invalid data (2) leave no new output. Refutation (1) and pending (3) both withhold credits. Only exit 0 can approve the batch.

The snapshot digest binds the projection, without attesting to a database transaction ID or the underlying history. For multiple ledger cuts use the complete history workflow below to retain every reversal.

## Bind a full packet and run Lean

Use `--evidence` in the same export command to bind the SQL heads to independent observations. Prepare only the following [credit inputs](../credit/README.md) with raw JSON-RPC result objects. Do not include a preexisting journal, merchant policy, balances or service files.

```text
bridge/deployment.json
bridge/source.json
bridge/destination.json
merchant/views.json       optional full window or {"views":[...]} in commit order
iris/                     optional registration.json, orders.json and responses/
```

The destination doubles as the single merchant view when `merchant/views.json` is absent. Use separate merchant views for busy blocks or any reorg. All supplied observations are copied unchanged. Assembly checks the two EVM chain IDs, Circle domains, token precision, merchant anchor, continuity and the exact height and hash of each committed tip. Each export invocation takes a fresh SQL snapshot. Keep its stdout summary and file hashes outside the packet.

```sh
"$pgpy" -B -m integrations.postgres --batch batch_42 --evidence /private/path/evidence \
  --out "$work/packet" > "$work/export.json"
python3 -BS -m integrations.credit.run --root .. --input "$work/packet" --out "$work/review"
```

Only the joint verifier can emit `credits`. Its exit codes are 0 for accepted, 1 for refuted, 2 for invalid input or tool failure and 3 for pending. Persist both deduplication identifiers before acting on approved credits. See the [release conditions and trust boundary](../credit/README.md).

## Data contract

All six relations share `batch_id`. Use the exact column names in [schema.sql](schema.sql) and [the ordered queries](source.py). Empty or ambiguous identifiers, missing fields, NULLs and conflicting row keys prevent export.

| Relation in `lf_credit` | Expected records |
|---|---|
| `batches` | One row with source and destination chain IDs and domains, mint token, six decimals, required merchant confirmations including the mint block, common anchor and independent order and view counts. |
| `orders` | One to eight positive order IDs, each with a unique deposit, zero payer, positive net due and zero refund cap. This adapter handles direct mint credits. |
| `bridge_journal` | One row per order. Preserve the 32-byte nonce, beneficiary, posted net and chain alongside the event's own chain, height, block hash, transaction hash, transaction position and global log index. |
| `cuts` | One to eight completed observations numbered from zero, each with its own head and the number of new postings. A reorg may reduce the height. |
| `postings` | Up to 32 signed deltas per observation, in positive `entry_no` order. A reversal uses the old event key. The same block and log can recur at later observations. A zero-row observation is allowed. |
| `balances` | The actual stored balance of every order at every cut, including unchanged and zero balances. |

Use integer columns for IDs and positions, hex text with `0x` and 20-byte addresses or 32-byte hashes, and PostgreSQL `numeric` in whole token units for all amounts. The [conversion](records.py) reads Decimal digits directly and rejects floats, non-finite values, nonzero sub-unit fractions and signed 64-bit overflow. `1.23456700` gives 1,234,567 base units. `0.0000001` fails. Avoid rounding in source casts or deriving stored balances by summing the exported rows.

The operator is responsible for the view definitions, completeness of database history, chain selection and authenticity of the RPC and Iris archives. A SQL snapshot cannot synchronize an external chain. An exact cut match identifies which observations to compare. Lean checks the emitted records, while SQL isolation, extraction and the underlying systems remain outside its proof.
