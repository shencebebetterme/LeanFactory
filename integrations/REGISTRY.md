# Check a release against earlier reviews

[中文](REGISTRY.zh-CN.md) · [Registry commands](../factory/acceptance/registry.py) · [Joint Lean policy](../factory/acceptance/Gate.lean) · [Tests](../tests/test_acceptance_registry.py)

A batch checks the cases it contains. The optional SQLite registry checks an accepted batch against **earlier accepted batches**. Use one long-lived registry per business namespace with a single authoritative write path. The command only records local review evidence. It never pays an invoice, deploys a model or updates a production table.

| Direction | Business key | Rule across reviews |
|---|---|---|
| Model rollout, including the fleet profile | Model name, layer, version | Subsequent observations must carry the same projection digest |
| Iceberg upgrade | Table UUID, snapshot ID, query digest | The row multiset digest must remain the same |
| CCTP credit | Source domain and full nonce | A second use fails |
| ERC-20 transfer | Destination chain ID, transaction hash and log index | A second credit fails independently of the nonce |

Use stable model names, table identifiers and chain domains throughout a registry. The rule covers these exact keys. Equivalent queries with different encodings, alternate model names, business invoice uniqueness and unseen transactions need their own controls.

## Start a local trial

Use Python 3.11+ on Linux with the [pinned Lean toolchain](../lean-toolchain) and clean pinned project checkouts. Run from the hub root. To prepare the two credit projects once, use `python3 -BS -m factory.acceptance setup credit --root /path/to/checkouts` with network access. The example below assumes they already exist alongside the hub. It uses a disposable registry with synthetic credit inputs. Keep the working directory to try the second review.

```sh
set -eu
root=$(cd .. && pwd)
work=$(mktemp -d)
db="$work/history.sqlite"
python3 -BS -m factory.acceptance.registry init "$db" > "$work/start.json"
old=$(python3 -BS -c 'import json,sys; print(json.load(open(sys.argv[1]))["headSHA256"])' "$work/start.json")

python3 -BS -m factory.acceptance init --only credit --out "$work/first"
python3 -BS -m factory.acceptance seal "$work/first/plan.json" --out "$work/first/sealed.json"
plan=$(sha256sum "$work/first/sealed.json" | cut -d' ' -f1)
python3 -BS -m factory.acceptance batch "$work/first/sealed.json" --root "$root" \
  --expect-plan "$plan" --out "$work/review"
python3 -BS -m factory.acceptance.registry record "$db" "$work/first/sealed.json" \
  --review "$work/review" --root "$root" --expect-plan "$plan" --expect-head "$old" \
  --out "$work/receipt" > "$work/registered.json"
head=$(python3 -BS -c 'import json,sys; print(json.load(open(sys.argv[1]))["headSHA256"])' "$work/registered.json")
python3 -BS -m factory.acceptance.registry status "$db" --expect-head "$head" --plan "$plan"
```

In a real review, use the plan digest approved outside the input tree and the last committed head kept independently of the database. The example derives its own digests to make a local exercise self-contained. Keep review, receipt, database and input locations separate. All output paths must be fresh. The registry commands produce JSON on standard output on success, including verified refusals.

### Reproduce a cross-batch conflict

The alternate case has a different plan ID but makes the same credit claims. Its batch alone passes. The registry returns 1, publishes a refusal and leaves the earlier head unchanged.

```sh
python3 -BS -m factory.acceptance init --only credit --scenario alternate --out "$work/second"
python3 -BS -m factory.acceptance seal "$work/second/plan.json" --out "$work/second/sealed.json"
next=$(sha256sum "$work/second/sealed.json" | cut -d' ' -f1)
python3 -BS -m factory.acceptance batch "$work/second/sealed.json" --root "$root" \
  --expect-plan "$next" --out "$work/second-review"
rc=0
python3 -BS -m factory.acceptance.registry record "$db" "$work/second/sealed.json" \
  --review "$work/second-review" --root "$root" --expect-plan "$next" --expect-head "$head" \
  --out "$work/conflict" || rc=$?
test "$rc" -eq 1
python3 -BS -m factory.acceptance.registry status "$db" --expect-head "$head" --plan "$next"
```

Inspect `conflict/receipt.json` for prior review digests, the new and previous claims and conflict offsets. Each matching group includes a fresh `history-N/Decision.lean` alongside the policy and audit sources. The final status query reports `recorded=false` for the second plan.

## Commands and CI behavior

- `init DB` creates an exclusive new v2 file with a random registry identifier. Save the initial `registryId` and `headSHA256` outside the file. Never initialize an empty database automatically when a job loses its volume.
- `status DB [--expect-head SHA] [--plan PLAN_SHA]` validates the complete chain and claim indexes under a lock. It reports the current head and counts. A plan lookup adds `recorded` and, for a known plan, the sequence, review and receipt hashes, previous head and original review head. A missing plan is a successful lookup with `recorded=false`.
- `record DB PLAN --review REVIEW --out RECEIPT` replays the plan and compares the **entire** supplied review tree against regenerated evidence before touching the registry. `--inputs` defaults to the `inputs/` directory beside the plan. `--root`, `--jobs` and `--max-input-gib` match the batch command. Prefer both `--expect-plan` and `--expect-head`. The latter checks the latest committed head under the insertion lock, including during retries.
- A fresh accepted review has `recorded=true`, `alreadyRecorded=false`. The exact same plan and review can be retried with a new output directory. Then `alreadyRecorded=true` and the original receipt is regenerated without adding a review. A retry of an old review reports its original `reviewHeadSHA256` and the current `headSHA256` separately. A different review under an already recorded plan is an error. Preserve the original toolchain, code, pins and inputs.
- Publish both the batch and registry `junit.xml` files to CI. The second suite records historical conflicts even when every case in the batch is green. Use the process exit codes to gate publication. Treat an idempotent retry as evidence recovery only. Any external action still needs its own idempotency and transaction protocol.

| Record exit | Outcome | Effect |
|---|---|---|
| 0 | Accepted | New review and keys committed together, or exact retry |
| 1 | Refuted | No new keys. A historical conflict produces a receipt and failing JUnit suite |
| 3 | Pending local evidence | No registration |
| 2 | Invalid input, history mismatch or operational failure | Stop and inspect the error. A post-commit publication error can leave a recorded review |

Local pending or refuted reviews do not reach the registry and do not generate a registry receipt. Tool errors may leave no JUnit file. Two concurrent writers using the same expected head cannot both advance the registry. Reconcile the winner's receipt with the trusted head before reconsidering the other job. Keep head updates in a serialized or compare-and-swap store. A separate copy of the database in each CI workspace cannot enforce shared uniqueness.

## Recover a missing receipt

Staging errors roll back the SQLite transaction. The database commit precedes publication of the receipt directory. If that last step fails, `record` returns 2 and reports `publication-failed`, `recorded=true` and the committed identifiers on standard error. A process interruption can also leave an incomplete directory or no diagnostic.

1. Stop dependent actions. Keep the original database and any partial output. Check `status DB --plan PLAN_SHA` and compare the registry identity, previous head, review hash and receipt hash with trusted job records. The review hash is the SHA-256 of the generated `report.json`.
2. If recorded, verify the corresponding head against the independently retained chain. For a newly committed but unacknowledged operation, reconcile its previous head and accepted review before advancing the saved head. A stale `--expect-head` always fails. Never accept an arbitrary current database head automatically.
3. Retry the identical verified plan and review with the reconciled **current** head and a fresh `--out`. Confirm `alreadyRecorded=true` and the original `receiptSHA256`. If the plan is absent, verify the history against the last trusted head before submitting a new registration.

Only a complete `receipt.json` is a publication marker. It binds the review, registry identity, previous history head, count and digest of newly owned keys, overlapping facts, Lean proof hashes and the JUnit hash. A refusal adds zero keys. For reusable identities the earliest consistent observation owns the index entry.

## Integrity and scope

SQLite uses `BEGIN IMMEDIATE` and full synchronization. Keep one trusted local database on storage that correctly supports SQLite locking. Back up a consistent database using SQLite's backup mechanism, or stop all access and preserve the complete database state. Validate any restore against the saved external head. Format v1 lacks the required chain. Preserve it, create a separate v2 database and replay the original verified inputs and reviews in order under a controlled migration. Resolve any replay discrepancy before adopting the new head.

Before an append or status query, the implementation checks the schema, SQLite consistency, consecutive review numbers, predecessor hashes, the tip and each review's exact claim count and digest. It verifies canonical key payloads and both indexes of every credit. Processing scans the full local history and holds the write lock while checking matching facts. Matching groups contain up to 256 incoming facts and at most two prior matches per fact. The [Lean policy](../factory/acceptance/Gate.lean) checks compatibility over these supplied groups. The original batch independently checks all incoming facts together.

SQLite contents, capture completeness, claim selection, digest computation and the trusted verification programs remain outside the Lean theorem. A complete rollback can restore an internally consistent earlier database. An independently pinned current head detects such a rollback. The registry provides neither external authentication nor permission to apply a financial or deployment action.
