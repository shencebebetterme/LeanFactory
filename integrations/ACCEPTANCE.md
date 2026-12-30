# Run an acceptance review on your own data

[中文](ACCEPTANCE.zh-CN.md) · [Model releases](serving/README.md) · [Iceberg upgrades](iceberg/README.md) · [Stablecoin settlement](rpc/README.md) · [History](REGISTRY.md)

Choose a short window, retain the independently approved inputs and collect the observations. The verifier produces per-case Lean evidence and checks the entire batch for conflicts. Keep its offline HTML, JSON, JUnit XML, replay plan and proof sources.

## First run

Use Linux, Git, Python 3.11+, a C compiler, [Lean 4.35.0](../lean-toolchain) and Lake. Run these commands from the LeanFactory hub. Once the toolchain is installed, only `setup` needs network access. It fetches five revisions from [projects.json](../projects.json) into the selected workspace. If you have restored the five pinned Git checkouts as siblings, use `root=..` and omit `setup`.

```sh
set -eu
work=$(mktemp -d)
root="$work/projects"
python3 -BS -m factory.acceptance setup --root "$root"
python3 -BS -m factory.acceptance init --scenario physical --root "$root" --out "$work/team"
python3 -BS -m factory.acceptance batch "$work/team/plan.json" --root "$root" --out "$work/pass"
python3 -BS -m factory.acceptance batch "$work/team/plan.json" --root "$root" --verify "$work/pass"
printf '%s\n' "$work/pass/report.html"
```

Open the printed HTML path. All three cases should pass. Now run a batch with known discrepancies to confirm the review actually catches them.

```sh
python3 -BS -m factory.acceptance init --scenario reject --root "$root" --out "$work/faults"
rc=0
python3 -BS -m factory.acceptance batch "$work/faults/plan.json" --root "$root" --out "$work/stop" || rc=$?
test "$rc" -eq 1
cat "$work/stop/cases/iceberg/diffs/returns.json"
```

| Case | Passing observation | Reason to stop |
|---|---|---|
| Model serving | Every real vLLM V1 scheduler hit can be traced to the writer and physical page generation in a Transformers forward. | Both local proofs pass, but the fourth request ends with token 6 in one run and 9 in the other. |
| Iceberg | With position and equality deletes, DuckDB 2.0.0 and Spark both return the 18 expected rows. | DuckDB 1.5.2 returned 12 rows on this snapshot. Both copies of `["east", 100]` are missing. |
| Merchant credit | Each of two CCTP V2 messages agrees with a confirmed destination mint and the actual merchant posting. | Two orders each received one token. Their registered beneficiaries were swapped, preserving all balances and totals. |

Repeat the procedure with `runtime` and `divergence` in place of `physical` and `reject`. The difference file for these examples is `cases/iceberg/diffs/by-name.json`.

| Area | `runtime` passes | `divergence` fails |
|---|---|---|
| vLLM CPU | Four completed calls match cold KV and all eight logit vectors. | Version 42 reuses a block written by 41. The second output of request 2 changes from 89 to 25. Request 3 emits the same tokens despite different scores. |
| Iceberg | Three readers return the correct nine rows by field ID. | A deliberate name-only Parquet union returns nine rows too. Two values of 1250 and one of 2100 appear in the wrong fields. |
| Bridge credits | Two matching observations count each of two credits once. | Both local reviews pass with identical releases. Confirmation headers disagree at height 15. |

Use `cutover` and `mismatch` to rehearse a backend switch, a Flink upgrade review and local contract receipts in one batch.

| Area | `cutover` passes | `mismatch` fails |
|---|---|---|
| Weight coverage | [Native vLLM and two TP ranks](replicas/README.md) deliver the same four layer/version identities. | Each passes independently, but both layers disagree at version 42. |
| Two tables | [Flink](iceberg/flink/README.md) reads historical snapshot 202 and mixed-delete snapshot 303. Both agree with DuckDB. | Older PyIceberg reads an extra row and older DuckDB misses six. |
| Settlement | Two payments in reverse order on [two local Anvil chains](anvil/README.md) reach the correct orders. | The amount-only allocation posts a transfer for 4102 to 4101. |

**Flink limitation**　Our Flink 1.20.6 and Iceberg 1.10.2 job could not assign splits for the sample with data in partition spec 0 and global equality deletes in unpartitioned spec 1. DuckDB and four Spark configurations returned the same 17 rows. [Keep the five comparisons in the plan](iceberg/flink/README.md) until a complete Flink result is available.

Use `init --scenario waiting` for missing evidence. `sample` is a small starter. `alternate` passes separately. Combining both in `overlap` passes six local checks and generates six conflicts, one model version, one snapshot query, two nonces and two transfers. Scope `init` with `--only rollout`, `--only iceberg` or `--only credit`. Install a single direction with e.g. `setup rollout --root "$root"`.

## Replace the examples

Replace a whole case under `team/inputs/` to avoid leftover sample files. Each directory can also be reviewed independently. Run collectors in a controlled environment and transfer the data files to the offline reviewer. Source the expected inputs from a release or order owner. Inferring them from the observed output can hide errors.

| Directory | Connect a system | Files the owner approves first |
|---|---|---|
| `rollout` | Start with [combined serving](serving/README.md) and [your own Llama checkpoint or the 30-layer SmolLM2 example](pretrained/README.md). Also supports [physical monitoring](fleet/README.md), [scheduling alone](vllm/README.md) and a [compact word-level example](rollout/README.md). | Both `fleet.json` and `vllm.json` for combined review, the corresponding single order for each separate profile, or `release.json` for the compact case. |
| `iceberg` | Freeze a [table and query](iceberg/README.md). Use the [REST or SQLite catalog](iceberg/CATALOG.md), [S3](iceberg/s3/README.md) or [your engine's export](iceberg/export/README.md). | `batch.json` with table UUID, snapshot, manifest and query digests and both engine versions. |
| `credit` | Combine [read-only RPC](rpc/README.md) with [PostgreSQL](postgres/README.md) or [merchant exports and reversals](credit/README.md). For plain burns you can include [Iris](iris/README.md). | `merchant/policy.json` with `bridge/deployment.json`. For Iris-derived links use the merchant policy with `iris/registration.json` and `iris/orders.json`. |
| `rollout` backends | [Full layer coverage across native and TP backends](replicas/README.md) with checks for missing versions and digest conflicts. | `replicas.json` binds model, versions, layers, backends and each order digest. |
| `rollout` generation | [Native vLLM CPU](engine/README.md) exercises prefill, decode, weight reloads and independent cold references. | `scheduler/vllm.json`. For an independently retained reference, also check `cold.json` via the standalone verifier’s `--expect-cold`. The full seal covers it. |
| `iceberg` field IDs | [Schema evolution and warehouse exports](iceberg/COLUMNS.md) checks renames and reused names. | `evolution.json` with layout, reader set, frozen query and optional control. |
| `credit` two providers | [Independently observed confirmations](corroborate/README.md). See the [Anvil reorg exercise](anvil/README.md). | `nodes.json` plus the original single-provider approvals under `primary/`. Both cases use identical books. |

Run one directory with `python3 -BS -m factory.acceptance rollout "$work/team/inputs/rollout" --root "$root" --out "$work/model"`. Substitute the other subcommand, input and a fresh output for another direction. The offline verifier only reads local evidence and requires no database credentials, signing keys, transaction permissions or engine installation.

## Separate approval from observations

Use `schema` 1 and a nonempty array of `cases` in `plan.json`. Each case has an `id` and `direction`. The ID names a directory in `inputs/`. The limit is 128 cases and 1,024 claims in total. IDs start with an ASCII alphanumeric, may include periods, underscores and hyphens, are at most 64 characters long and must be unique ignoring case. The input tree must contain exactly the planned cases. To change the default 1 GiB per-case input budget use `--max-input-gib N` consistently. Supply regular files and directories without links, devices or two endpoint files sharing an inode.

1. Prepare only the approved files from the table. Run `intent` to record case order, directions and raw file digests in `intent.json`. Retain its approved SHA-256 outside the evidence tree.
2. Complete the observations and run `seal` to bind every input. Keep the approved `sealed.json` digest separately. The exercise below computes both digests locally. In a deployment obtain them from the trusted approval channel.
3. `batch` checks digests, locked checkouts and completeness before verification. `--verify` regenerates the files from the inputs and compares them byte for byte, treating the previous report as data. Each new report requires a fresh output directory.

```sh
p="$work/team"
python3 -BS -m factory.acceptance intent "$p/plan.json" --out "$p/intent.json"
owner=$(sha256sum "$p/intent.json" | cut -d' ' -f1)
python3 -BS -m factory.acceptance seal "$p/plan.json" --out "$p/sealed.json"
seal=$(sha256sum "$p/sealed.json" | cut -d' ' -f1)
python3 -BS -m factory.acceptance batch "$p/sealed.json" --root "$root" \
  --expect-intent "$owner" --expect-plan "$seal" --out "$work/signed-off"
python3 -BS -m factory.acceptance batch "$p/sealed.json" --root "$root" \
  --expect-intent "$owner" --expect-plan "$seal" --verify "$work/signed-off"
```

## Read the decision

| Exit | Action |
|---|---|
| 0 · `accepted` | The supplied inputs pass individual and within-batch checks. Use a [shared registry](REGISTRY.md) for historical conflicts and repeat settlement. |
| 1 · `refuted` | Inspect `report.html` and `cases/ID/result.json` for a refutation or a conflict. A refutation takes precedence over missing observations. |
| 2 · `invalid` | The input, digest, toolchain or verification failed. Check stderr and the exit code. |
| 3 · `pending` | An observation or condition is outstanding. Recheck with the completed evidence under a fresh output path. |

Gate on the exit code. Save `junit.xml` and `report.json` with the raw inputs. Both pending and refuted reviews produce JUnit failures. A successful replay of a refutation still exits 1 and a replay of pending evidence exits 3, with `replayed=true`. Exercise all ten scenarios, four invalid-input controls, history and retry handling with `python3 -BS scripts/reproduce_acceptance.py "$work/all" --root "$root"`. Replace the root option with `--https` for fresh checkouts.

Per-case proofs are under `cases/ID/`. See `gate/Decision.lean` for the batch and [Gate.lean](../factory/acceptance/Gate.lean) for its rules. Generated Lean sources undergo kernel replay and declaration checks. [Python](../factory/acceptance/runner.py) extracts batch claims from the per-case observations. Each review covers the given window, decoding rules and measured objects. Authenticity, consensus, business completeness and applicability to another environment require independent evidence. This tool does not deploy a model, switch engines or make a payment. Protect reports containing financial data, tokens or addresses.

## Build an offline transfer kit

Use a clean hub and five complete, pinned Git repositories. Choose a new ZIP path outside the repositories.

```sh
python3 -BS -m factory.acceptance.kit --root "$root" --out "$work/review-kit.zip"
```

This regenerates and verifies the public exercises. It packages the current commits of the six repositories and their reachable Git history, examples, reports and receipts. It excludes runtime environments, the registry database and your working input directories. Review the Git history before sharing it. Transfer the printed ZIP digest independently. Preinstall the toolchain and Git. After extracting, open `LeanFactory-acceptance/index.html` and run these two commands from its directory.

```sh
bash restore.sh ./projects
bash replay.sh ./projects all
```

The replay script checks each exercise against its expected exit code. It returns 0 when all expectations match. Gate your own data with the actual exit code of the individual or batch commands above.
