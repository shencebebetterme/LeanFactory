# Check a weight handoff through the first warm request

[中文](README.zh-CN.md) · [Release policy in Lean](Handoff.lean) · [Four input files](sample/) · [Portfolio](../../README.md)

A trainer and a cache can both pass their local checks while the serving process loads the wrong release. This gate compares the approved layer-0 BF16 words with the training snapshot, tensor-parallel worker buffers, consumer installation and **every actual forward**. It also checks that the final warm request hits a page written by the specified cold request.

In the supplied CPU experiment, rank 1 has word `15944` at `up[4,1]` in version 8. Replacing just that word with version 7's `16072` **between** the workers and the consumer leaves all 48 recorded logits unchanged. Both local proofs still pass. The joint Lean proof rejects the release and locates the difference at rank 1, fused row 4, column 1.

## Run the saved example

Run these commands in the LeanFactory checkout. `--root` is the trusted parent of [lean-weight-sync](https://github.com/shencebebetterme/lean-weight-sync) and [lean-kv-cache](https://github.com/shencebebetterme/lean-kv-cache). Use the sibling revisions in [the project lock](../../projects.json), Python 3.11+ on Linux and the [pinned Lean toolchain](../../lean-toolchain). The standalone command builds both local libraries. Revision selection is the operator's responsibility when bypassing the portfolio runner.

```sh
d=$(mktemp -d)
python3 -BS -m integrations.rollout.run --root .. \
  --input integrations/rollout/sample --out "$d/accepted"
python3 -BS -m integrations.rollout.demo --case misroute --out "$d/wrong"
python3 -BS -m integrations.rollout.run --root .. --input "$d/wrong" --out "$d/rejected"
# Expected exit 1. Inspect details.finding and Window.divergentWord.
```

The accepted result identifies versions 7 and 8, both TP ranks and four calls. On v8, request 12 populated block 7 at allocation generation 8. Request 13 acquired its first four tokens. The 21 reads and 12 writes count **token positions** across calls. Nine positions came from cache, including the five-token prefix at the earlier fork.

| Exit | Decision | Operational use |
|---|---|---|
| 0 | `accepted` | The planned window completed. Only this status includes `releases`. |
| 1 | `refuted` | Quarantine this window. Review `details.local`, `finding` and any local failure locations. |
| 2 | Invalid input or tool failure | See stderr. No release decision is issued. |
| 3 | `pending` | Keep serving the prior release. Collect the absent files or finish the planned calls. |

Choose a new output directory with an existing parent, outside the input. `result.json` is also printed to stdout. For complete packets, the other output is `RolloutAcceptance.lean`. It contains both local replays, a typed order and a joint theorem. The gate builds it in a private directory with `lean --trust=0`, checks transitive axiom dependencies, and runs `leanchecker`. The file hashes, proof and report are deterministic when the same input bytes and trusted code are used. The checker only runs locally regenerated proofs. Keep the report and proof access-controlled because they contain model and request data.

## Supply a release window

The input is a flat directory. Use exactly the four regular, nonsymlink files below, up to 4 MiB each. Use UTF-8 JSON without duplicate keys or floating-point literals. Do not include logs, proofs or executable files. A valid plan with missing evidence yields `pending` and no proof. That early status says only which files are missing. The gate evaluates all local claims once the packet is complete.

| File | Who supplies it | Content |
|---|---|---|
| [release.json](sample/release.json) | Release owner | Approved model, matrices and planned calls, fixed before inspecting inference. |
| [weights.json](sample/weights.json) | Training and TP workers | A `weight-sync-v1` trace from the weight-sync verifier, including each rank's actual fused gate/up words, observed copies and probes. |
| [cache.json](sample/cache.json) | Inference process | An `hf-paged-v2` trace with installation words, per-forward matrices, leases, K/V and paged vs uncached scores. |
| [audit.json](sample/audit.json) | Device and allocator monitor | The matching `hf-pool-v1` grants, returns, dispatch tickets, copies, prefix lookups, ATen lane addresses and pool snapshots. |

Use `schema = "rollout-release-v1"` in the plan. `model` is a stable ASCII owner-supplied identifier, `layer` is 0 and `world` is the TP degree. `rows` and `cols` give each projection's output and input size. `vocabSize` and `page` are the vocabulary width and tokens per full-attention page.

* `approved` contains at least two increasing version IDs. Each entry has `version`, `gate` and `up`. Flatten each logical matrix in row-major order to unsigned BF16 bit patterns. Use the independent release owner's artifact. Copying the consumer's readback into the order would hide a mislabeled installation.
* `requests` gives the exact order of forwards. Each entry contains `request`, `version`, `adapter`, the complete `tokens` list including the query, and `past`. Version groups must match the approved order. Start each version cold. End with two distinct requests under the same version and adapter, a cold call followed by a warm call reusing at least one full page of that cold prefix. The gate compares the actual lease, generation, conditioning tokens and K/V payload against the cold write set.
* The profile covers up to 16 ranks, 64 rows per rank, 128 columns, 512 words per projection and 512 vocabulary entries. The plan permits up to 32 releases, 64 calls and 4,096 combined approved words and planned tokens. Both child verifiers impose their own budgets. Use a bounded instrumented incident and retain the causal history from an empty pool.

With complete files the gate can still report `pending`. Both local checks must pass and every observed sequence must match its planned prefix. This includes the worker releases, consumer catalog, consecutive actual projection readbacks and request schedule. A version listed but never executed cannot complete the window. A contradictory prefix is rejected.

## Capture an actual handoff

The optional live path uses each sibling's own `.venv`. Follow the pinned CPU setup in the [weight project](https://github.com/shencebebetterme/lean-weight-sync#recapture-locally) and [cache project](https://github.com/shencebebetterme/lean-kv-cache#record-a-new-run). The test machine uses Linux x86-64, BF16 support, loopback Gloo and CPython 3.13. No checkpoint download, server or GPU is needed.

```sh
python3 -BS -m integrations.rollout.capture --root .. --out "$d/captured"
python3 -BS -m integrations.rollout.run --root .. --input "$d/captured" --out "$d/live-proof"
```

[The capture](capture.py) fixes the expected result of two deterministic SGD updates before starting the experiment. It invokes the producer's `capture_release.py` and `accept.py`, which load a real vLLM LlamaMLP on two Gloo ranks and check the exported safetensors. It reassembles each half **from the observed worker rows** in rank order, checks both full-layer digests, and feeds those words into `capture_external.py`. That independent process installs the matrices into a two-layer Transformers Llama, performs paged forwards and compares to a separate cold model. Only the two measured matrices cross the boundary. The TP probe positions are synthetic basis vectors. They need no token-ID correspondence with the independent cache workload.

During live capture a second consumer hook hashes the installed layer, each actual forward and two logical row partitions. The recorder checks these digests against the raw BF16 readbacks before writing the packet. The offline proof uses the raw words. The single-process receiver's partitions do not establish where the training ranks reside.

To test your own 8 × 4, two-version recording against the CPU consumer, export a probe-bearing `weights.json` and supply your independent `--plan`. Keep the sample request schedule and replace the versions, TP degree, model ID and approved words as appropriate.

```sh
python3 -BS -m integrations.rollout.capture --root .. --weights "$d/export/weights.json" \
  --plan "$d/release.json" --out "$d/candidate"
python3 -BS -m integrations.rollout.run --root .. --input "$d/candidate" --out "$d/decision"
```

When validating an existing deployment, send its actual monitored cache and audit files to `run`. Replaying an exported packet against the demo model establishes behavior only for that replay.

## What the proof and IDs cover

`Ready.chain` equates the approved sequence, worker reconstruction, consumed matrices and planned calls. `Ready.forward` gives the unique owner and exact fused offsets of each row. `Ready.launch` recovers the corresponding forward and expected physical addresses from a device event at the same index. `Ready.reuse` links both ends of any reused page to their TP source, including uses after a fork. `Ready.shared` verifies the final cross-request probe. The release predicate also requires `KVCache.Isolated`, including the independent physical audit.

Each accepted `(model, layer, version)` has a `weightsSHA256` matching the weight project's full layer scan. Hash the two logical row-major little-endian BF16 byte streams separately. Hash the concatenation of `weight-sync-layer-v1`, a zero byte, `BF16`, another zero byte, the row and column counts as little-endian unsigned 64-bit integers, then the two binary hashes in gate/up order. The identity is stable across TP degrees and request schedules.

The recorder, decoder, artifact origin, declared model identity, ordering, raw-byte hashing and complete delivery of the capture remain trusted. This is a serial full-attention, single-pool check. The measurements use integer K/V and score units of 10⁻⁵. The projection readbacks round-trip exactly through BF16. The checker makes no claim about other model layers, independently authenticating a source, kernel arithmetic, model quality or concurrent GPU memory access.

## Detect a conflicting reissue

Two internally consistent windows can still disagree on a previously released version. The synthetic `reissue` control changes the order, producer snapshot, worker and probe to match the misrouted consumer. It passes the single-window check. The [portfolio gate](../../factory/acceptance/) checks multiple windows against one another. With clean, pinned sibling checkouts, it rejects the pair below because they disagree on layer 0 of version 8.

```sh
mkdir "$d/inputs"
python3 -BS -m integrations.rollout.demo --case good --out "$d/inputs/first"
python3 -BS -m integrations.rollout.demo --case reissue --out "$d/inputs/second"
echo '{"schema":1,"cases":[{"id":"first","direction":"rollout"},{"id":"second","direction":"rollout"}]}' > "$d/plan.json"
python3 -BS -m factory.acceptance batch "$d/plan.json" --root .. --out "$d/review"
# Expected exit 1 and a single conflict in report.json.
```

## Regression tests

```sh
python3 -BS -m integrations.rollout.tests --root ..
python3 -BS -m integrations.rollout.tests --root .. --live
```

`demo --case` also supports `pending` (request 13 missing), `missing` (no audit), `stale` (one live parameter reverted after installation), `alias` (a physical gather hit the parent's tail), `aba` (a block ticket names the prior generation), `request` (wrong planned request), `invalid` and `good`. The live suite compares six packet directories byte for byte, feeds the synthetic reissue through the CPU consumer and checks eviction and omitted cache invalidation.
