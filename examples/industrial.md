# 13 industrial verification cases

[中文](industrial.zh-CN.md) · [Project commands](../PROJECTS.md) · [Live producers](../evidence/SOURCES.md) · [Assumptions](../evidence/PREMISES.md) · [Independent calculations](../evidence/RECOMPUTE.md)

Run the [three acceptance reviews](../integrations/ACCEPTANCE.md) with your own captures. The [model](../integrations/serving/README.md), [Iceberg](../integrations/iceberg/README.md) and [merchant](../integrations/credit/README.md) adapters share an offline report, JUnit and cross-batch checks.

**Start with a weight rollout, a lakehouse upgrade or merchant reconciliation.** The first isolates a single stale parameter. The second compares two readers on the same snapshot. The third explains how all balances can match despite an incorrect order assignment. The numbers below refer to the [locked revisions](../projects.json) and their fixtures.

## Choose a regression

| Priority | Project and implementation exercised | Failure signal |
|---|---|---|
| A1 | [lean-weight-sync](../PROJECTS.md#lean-weight-sync) · Transformers, PyTorch Gloo, vLLM, verl | Both ranks acknowledge v8 and all 80 BF16 outputs match. One of 128 words is stale. Rank 1 reads 16072 at `up[4,1]` where the source says 15944. |
| A2 | [lean-iceberg](../PROJECTS.md#lean-iceberg) · PyIceberg 0.10.0 and 0.12.0, DuckDB 2.0.0 | The file and delete share a sequence number in snapshot 202. Pushdown in the old release resurrects position 2. Page positions change from 3, 4 to 2, 3 with amounts 8, 8. The newer release agrees with DuckDB and the full scan here. |
| A3 | [lean-stablecoin-ledger](../PROJECTS.md#lean-stablecoin-ledger) · Ganache, OpenZeppelin ERC-20 and SQLite, also tested with Circle FiatTokenV2_2 | Matching two deposits of 1,000,000 units by arrival order misassigns orders 4101 and 4102. Per-account balances agree across five cuts, including a reorganization and partial refund. |
| B1 | [lean-kv-cache](../PROJECTS.md#lean-kv-cache) · Transformers Llama paged inference | Request 12 reuses a v7 prefix from block 7. All 256 K/V values and 36 logits match. Changing the first token reveals differences in all 12 final logits. A separate run reads a stale weight after a reset. |
| B2 | [lean-tensor-layout](../PROJECTS.md#lean-tensor-layout) · TorchAO 0.16.0 and CUTLASS 4.2.0 host CuTe layout | Flattening batched NVFP4 matrices before padding misplaces 384 scales and changes 5,376 decoded coefficients. All 192 row sums still match on an all-ones input. |
| B3 | [lean-ai-metering](../PROJECTS.md#lean-ai-metering) · OpenAI SDK with local SSE, tiktoken, LiteLLM and SQLite | An interrupted request and retry cost 5,440,000 nanoUSD at provider rates. The customer bill of 3,360,000 hides a shift of 480,000 from tenant 7 to 9. A separate case lacks usage evidence. |
| Communication | [lean-nccl-trace](../PROJECTS.md#lean-nccl-trace) · PyTorch DDP, Flight Recorder, CPU Gloo | Different parameter orders produce sums of 40 on both sides but eight wrong gradient entries by name. Equal derivatives can hide all numerical differences. A second layout covers 2,098,176 FP32 elements per rank. |
| Cross-chain transfers | [lean-cctp](../PROJECTS.md#lean-cctp) · Circle CCTP V2 contracts, EthereumJS EVM and SQLite | Receipts arrive in reverse order. A positional join swaps the references and preserves the 2,000,000 net and 27 fee. Both distinct nonces have low 64 bits equal to 17. |
| Asynchronous funds | [lean-async-nav](../PROJECTS.md#lean-async-nav) · Lagoon 0.5.2, OpenZeppelin ERC-4626 and a local EVM | Four claims are assigned to the wrong settlement epoch when a later valuation is used at claim time. Recipients and amounts match. |
| Paid inference | [lean-paid-inference](../PROJECTS.md#lean-paid-inference) · x402 2.35.0, Circle contracts, HTTP streams and ONNX Runtime CPU | Two jobs retry after disconnection. Four authorizations and two charges collect 58,000 test units. Each answer goes to the opposite job. Other cases cover a second charge and an open delivery. |
| Change data capture | [lean-cdc](../PROJECTS.md#lean-cdc) · PostgreSQL 16.16 logical replication and pgoutput | Redelivery after restart changes the quantities at checkpoint 2 from 30 and 70 to 50 and 50. Total inventory stays 105 and both final tables agree. |
| Execution reports | [lean-fix](../PROJECTS.md#lean-fix) · two QuickFIX/J 2.3.2 sessions and SQLite | A correction at sequence 5 retires the wrong equal-price, equal-size fill. The totals stay at 10 units and 109.00. A further cancellation takes the correct book to 6 and 69.00 while the faulty one stays at 10 and 109.00. |
| Robotics data | [lean-rosbag](../PROJECTS.md#lean-rosbag) · rosbags, ROS 2 SQLite, MCAP and CDR | A timestamp tie makes point 6 use transform 1 in place of 5. All five readings match. Increasing x by one produces 13 where the source yields 11. |

The Iceberg case reproduces behavior in a historical PyIceberg release. Other cases include deliberate integration errors, changes in timing or order, and missing evidence. The observations do not establish general defects in upstream implementations.

**Lakehouse upgrade check.** [60 scans and a proof about page lengths](iceberg/README.md) cover two delete schedules, two PyIceberg releases and ten parameter sets. Seven of eight faulty reads preserve page amounts, including two with identical rows. The industrial replay script includes this experiment.

## Reproduce from a clean checkout

Use Git, Bash, Python 3.11+, a C compiler and [Lean 4.35.0](../lean-toolchain) from the hub directory. The first step retrieves the pinned projects over HTTPS. With clean sibling repositories, omit the clone step and use `..` as the root. Offline replay needs no framework packages, model weights or chain connection.

Run all 13 projects with the [industrial replay script](../scripts/reproduce-industrial.sh). It clones the pinned versions into a fresh directory, checks the certificates, cross-checks mismatched inputs, reissues individual proofs, checks readback, recomputation, derivations and both joint proofs, then runs each offline suite. Append `--local` to use clean siblings of this hub.

```sh
JOBS=4 ./scripts/reproduce-industrial.sh ../industrial-review
```

Alternatively, run the steps individually. The following examples use a different directory. After an HTTPS run above, you can also reuse `../industrial-review/work`.

```sh
python3 factory.py --root ../industrial-work --jobs 4 clone --https industrial
python3 factory.py --root ../industrial-work --jobs 4 demo industrial
python3 factory.py --root ../industrial-work --jobs 4 certify industrial
python3 -BS scripts/check_intake.py --root ../industrial-work --jobs 4
```

The demo checks expected passes and refusals. Supply one full repository name in place of `industrial` to narrow the selection. The example below issues and verifies a **proof of violation**. Both commands should exit 1. Inspect `resurrected` to identify the deleted row. Exit 0 means acceptance. Exit 2 indicates an input, file or tooling problem.

```sh
(
  cd ../industrial-work/lean-iceberg
  lake build
  out=$(mktemp -d)
  python3 -S scripts/verify.py examples/bad.json --write "$out/Rejected.lean"
  python3 -S scripts/verify.py examples/bad.json --verify "$out/Rejected.lean"
)
```

## Check your own recordings

Use the project's importer or capture program to produce its primary trace format, then pass one or more JSON files to the [intake CLI](../factory/intake.py). Importers include local Iceberg metadata, DDP traces, billing exports, FIX messages with booking records, and paired SQLite and MCAP recordings. Try the following with the public samples. Use a new directory for issuance and keep the original file order for verification.

```sh
root=../industrial-work
cases="$root/lean-ai-metering/examples"
out=$(mktemp -d)
python3 -BS -m factory.intake ai-metering "$cases/good.json" "$cases/pending.json" --root "$root" --out "$out/run"
python3 -BS -m factory.intake ai-metering "$cases/good.json" "$cases/pending.json" --root "$root" --verify "$out/run"
```

Expect exit 3 from both commands. The report records revisions, input digests, child exits, observations and file hashes. Each numbered directory contains the proof, independent alignment and the compiled record in `record.json`. Verification rebuilds from the original inputs and compares all files as bytes. The saved Lean files are treated as data.

| Exit | Meaning | Follow-up |
|---|---|---|
| 0 | All accepted | Apply the result within the stated policy and input bounds. |
| 1 | At least one refutation | Review the observation and certificate. Other items can also be pending. |
| 2 | Invalid input, exceeded bounds, different evidence or tool failure | Inspect the environment and format. The batch has no verified business disposition. |
| 3 | Open work with no refutation | Obtain the missing provider statement or investigate delivery. |

Among 59 primary-format recordings, 39 pass, 18 are refuted and two are pending. The metering library requires a closed statement and exits 1 for missing attempt 11. Paid inference allows an accurate partition into delivered and pending jobs, so its library exits 0 with job 7075 pending. Intake preserves each underlying verdict and labels both as pending. The field `verified` indicates that a proof was checked.

Each input is limited to 4 MiB. Individual adapters impose additional field, shape and count limits. Use the specialist tools for bucket plans or large gradient layouts. Run trusted pinned checkouts and redact sensitive data first. The generated proofs and readbacks contain observation data.

## Rebuild decisions from source exports

[Replay four native importers](../factory/exports.py) without installing the live frameworks. The command checks each source file against its pinned Git object, rebuilds nine inputs, reissues Lean certificates and reads their records independently. Seven inputs overlap the 59 above. The other two exercise a retry across a billing boundary.

```sh
out=$(mktemp -d)
python3 -BS -m factory.exports --root ../industrial-work --out "$out/exports"
python3 -BS -m factory.exports --root ../industrial-work --verify "$out/exports"
```

| Source files | What the replay checks |
|---|---|
| Rates, attempt JSONL, provider and customer CSV | Each period passes separately. Append both in order at the same rates without deduplication. Request 101 was delivered by attempt 13. Attempt 14 in the next period posts another 4,800,000 nanoUSD. The combined replay reports `retryAfterDelivery`. A separate case misallocates charges between tenants. |
| Flight Recorder JSON, bucket maps from three ranks and a call manifest | Recover the selected reductions by group and sequence, then map their coordinates to named parameters. |
| CCTP contract calls, balance observations and two journals | Keep the calls fixed and verify matched and reordered postings. |
| Lagoon subscription, redemption and claim calls | Keep the calls fixed and compare accounting at settlement with accounting at the latest valuation. |

`summary.json` lists the source and certificate digests. Inspect the third entry in `ai-metering/proofs/report.json` and its proof at `ai-metering/proofs/R3/Replay.lean`. Both commands exit 0 when all nine expected outcomes match, including five refutations. These commands replay the pinned samples. For new data, use the individual importer followed by `factory.intake` above. The authenticity and completeness of each export remain assumptions.

## Joint proofs

```sh
out=$(mktemp -d)
python3 -m factory.joins Rollout --root ../industrial-work --out "$out/rollout.json"
cmp evidence/rollout.json "$out/rollout.json"
python3 -m factory.joins Credit --root ../industrial-work --out "$out/credit.json"
cmp evidence/credit.json "$out/credit.json"
```

**Training to a forward pass.** [Rollout.lean](Rollout.lean) combines five certificates. It matches gate and up shapes and every source word, checks the sequence of versions consumed by forward passes, and traces reused pages back to their writers. Editing the declared projection to agree with an old word passes the local cache check but fails against the trainer. Ending just after loading v8 supplies no v8 forward evidence. The separately captured experiments are joined by the full projection values. [Replay report](../evidence/rollout.json)

**Bridge to merchant.** [Credit.lean](Credit.lean) checks orders, destination chains, recipients, net values and asset identity. Two independent deployments agree on invoice terms but have different token addresses. They cannot establish the same asset delivery. After a reorganization one removed log goes from 1,000,000 net units to zero while per-account balances match. [Replay report](../evidence/credit.json)

**Forwarding the same asset.** The [local EVM experiment](forwarding/README.md) keeps the destination contract alive after minting. Each recipient transfers 1,000,000 units on that same instance. SQLite credits the merchant after two confirmations. Swapping only the registered order IDs and the corresponding postings preserves local validity. The joint theorem links each original burn to a merchant credit in the first run and rules out both links in the second. These two joint recordings are counted separately. Block grouping and identifiers are test inputs.

## Running a pilot

1. Record training sources, each worker's loaded words and the sampling intervals. In one delayed-read verl experiment, 32 of 64 words were wrong. A separate Qwen3-4B preflight uses 399 ordered FP32 meta tensors and actual sender bucketing. Under the single-buffer delayed-read model and a 2048 MiB budget, 2020 MiB is the largest passing whole-MiB choice for this list. Recompute after changing precision, order, parameter deduplication or copy behavior. This preflight uses no Qwen weights or GPU communication.
2. For a reader upgrade, fix the snapshot, physical file identities, positions and sort order. Preserve full results, the page and a separate reader's output. Look for returned deleted rows before comparing totals.
3. Keep the order registry, events, journal and refunds separate. Replay each committed cut. Report the disputed rows and leave missing usage and unfinished deliveries open.

These experiments use local CPU workloads, host layouts, isolated databases and simulated chains. CUDA/NCCL kernels, public finality, market valuations, real settlement and the completeness of production logs are outside the proofs. The adapter mapping and the provenance of observations require separate checks. Lagoon uses BUSL 1.1. Its pinned source is fetched separately for non-production experiments.
