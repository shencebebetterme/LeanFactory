# What did Lean receive?

[中文](READBACK.zh-CN.md) · [Recorded results](readback.json) · [Original recordings](COMPARISONS.md) · [Controlled changes](VARIANTS.md) · [Compare two records](RECOMPUTE.md)

A proof issuer and a verifier can agree after both omit the same field. This check rebuilds the typed value separately from the input JSON and asks Lean to prove that it is the record used in the certificate. It also goes in the reverse direction, exporting the fields of the compiled record and comparing them to the independent projection.

## Start with a cache read

The final two KV cases have identical recorded logits. In the third frame, the second query of the first row reads a different slot at layer two. Its list of sources changes from `[1,2,3,4,5,6]` to `[0,2,3,4,5,6]`. Lean proves that the records differ even though their projected event streams agree.

Run from a trusted copy of the hub. After cloning, the checks use the local Lean toolchain and Python standard library.

```sh
python3 factory.py --root .. clone lean-seq-packing --https
out=$(mktemp -d)
python3 -m factory.readback --root .. --out "$out/proofs" --check kv-decode
python3 -m factory.readback --root .. --verify "$out/proofs" kv-decode
```

In `$out/proofs/kv-decode`, compare `R15.json` with `R16.json`. The matching `.lean` files contain the two certificates. In `Alignment.lean`, look for `aligned15`, `aligned16` and `apart15_16`. The first two equate each compiled sample to a separate literal. The third distinguishes them by a nested read index. [The variant experiment](VARIANTS.md) covers the CLI verdict and the event-stream theorem separately.

## Run every command

```sh
python3 factory.py --root .. --jobs 4 clone --https
out=$(mktemp -d)
python3 -m factory.readback --root .. --jobs 4 --out "$out/proofs" --check
python3 -m factory.readback --root .. --jobs 4 --verify "$out/proofs"
```

Use a fresh output directory. Both flags accept a subset of labels from the table below. `--check` also compares the selected results with the published [report](readback.json). `--verify` always checks this report, regenerates the files in a fresh directory and compares the two trees byte for byte. It never compiles the supplied tree. Exit 0 means all expected decisions and comparisons matched, including valid refusals. A failed check returns 1. Argument errors such as an existing output directory return 2. Discard partial output after failure.

## What is proved

- The [runner](../factory/readback/runner.py) reads **142 original inputs and 64 derived inputs** across the 37 paired commands. It checks pinned files against Git and the [recapture manifest](recapture.json), recreates the variants and reissues the certificates. The fresh proofs must match the digests in the [original](profiles.json) or [derived](variants.json) records. This experiment covers one of the existing paths per project.
- For each input, a separate Python projection supplies a [closed Lean literal](../factory/readback/literal.py). Each `aligned` theorem uses `rfl`. The [compiled declaration check](../factory/readback/inspect.lean.in) requires the exact record on the left and forbids references to the sample or alignment modules on the right. Twelve additional equalities cover three payment parameters per record and the Arrow source digest. Of **218 equalities**, 214 depend on no axioms. Four for mixed LoRA use exactly the standard dependencies already present in their input definitions, `propext`, `Classical.choice` and `Quot.sound`.
- Lean proves **756 inequalities** between all unordered pairs of distinct inputs within each command. Python suggests a distinguishing field. The [proof](../factory/readback/alignment.lean.in) uses congruence and a kernel decision on that field. An absent field, reordered list or swapped certificate can matter even when the final output agrees. These results concern the listed inputs. They do not establish that every possible input has a unique representation.
- The [proof driver](../factory/readback/proof.py) compiles `Samples.lean` and `Alignment.lean` with `lean --trust=0`, replays them with `leanchecker` and runs `Inspect.lean`. It checks the transitive dependencies of both modules against the three standard axioms. Separately, `Readback.lean` exports the records into `projections.json`. Each of the 206 outputs must match only its own projected input, with types and array order intact. The 190,588 scalar occurrences count booleans, integers, strings and nulls. Object keys are excluded.

## Coverage by command

The first link shows the independent Python projection and reconstruction. The second opens the Lean exporter. The JSON parser, mapping of raw fields to modeled values, toolchain and completeness of the observations remain trusted. The kernel checks equality to the generated literal. Runtime export and file digests are separate checks. The format identifiers, software versions and original JSON spelling stay external unless noted. This supplemental report and its 598 generated files are separate from the [standard proof ZIP](README.md).

| Command | Lean | Inputs | Equalities | Inequalities | Scalars | Scope and limits |
|---|---|---:|---:|---:|---:|---|
| [continuation](../factory/readback/continuation.py) | [Export](../factory/readback/continuation.lean.in) | 14 | 14 | 91 | 22592 | Optimizer cells, parameter names, learning-rate history and every RNG word. The two profile identifiers are checked separately. Byte patches expand to full generator states. |
| [overlap](../factory/readback/overlap.py) | [Export](../factory/readback/overlap.lean.in) | 11 | 11 | 55 | 1733 | Rank events, split lists, waits, retry indices and timeouts. Missing splits use empty lists. The format and version are checked separately. |
| [receipt-window](../factory/readback/receipt_window.py) | [Export](../factory/readback/receipt_window.lean.in) | 13 | 13 | 78 | 1861 | Block and receipt positions, topics, filters and scan results. Quantities become integers. The envelope requires live logs with removed set to false. |
| [groups](../factory/readback/groups.py) | [Export](../factory/readback/groups.lean.in) | 11 | 11 | 55 | 1348 | Rows, bounds, null counts, selection, physical order and three separate counter sets. SQL, engine versions and file provenance stay outside the value. |
| [kv-decode](../factory/readback/kv_decode.py) | [Export](../factory/readback/kv_decode.lean.in) | 16 | 16 | 120 | 10647 | Every JSON field, including per-layer sources and parent slots. An absent parent differs from parent zero. |
| [window](../factory/readback/window.py) | [Export](../factory/readback/window.lean.in) | 11 | 11 | 55 | 1425 | Shapes, four signed ranges, wrap flags and matrices. Flags use the selected operands in the admitted target graph. The two complete IR texts stay external. |
| [custody](../factory/readback/custody.py) | [Export](../factory/readback/custody.lean.in) | 11 | 11 | 55 | 10473 | Actions, success bits, ABI bytes, logs, balances and supply. The mode is a host check. Byte widths distinguish an empty return, a selector and a full word. |
| [workers](../factory/readback/workers.py) | [Export](../factory/readback/workers.lean.in) | 13 | 13 | 78 | 4753 | Dispatch and reply boundaries, slots, layers and weighted outputs. Version, full group order, AllToAll and int64 are checked before grouping packets. |
| [batchnorm](../factory/readback/batchnorm.py) | [Export](../factory/readback/batchnorm.lean.in) | 3 | 3 | 3 | 154 | Q16 moments, counters, batches and evaluation outputs. A fixed zero update weight differs from cumulative averaging. |
| [intent-batch](../factory/readback/intent_batch.py) | [Export](../factory/readback/intent_batch.lean.in) | 10 | 10 | 45 | 1572 | Order domains, row keys, six ABI arguments, calls, sites and transfers. The delivery selector is checked separately. |
| [lifetime](../factory/readback/lifetime.py) | [Export](../factory/readback/lifetime.lean.in) | 3 | 3 | 3 | 246 | CPU words, storage handles and lifetime events. The two capsule names map to distinct booleans. |
| [mixed](../factory/readback/mixed.py) | [Export](../factory/readback/mixed.lean.in) | 4 | 4 | 6 | 1374 | Exact rational matrices, adapter factors, requests, dispatch and routing names. The unit converts integer ticks to rationals. Assumes the standard CPU linear layer profile. |
| [mxfp4-shards](../factory/readback/mxfp4_shards.py) | [Export](../factory/readback/mxfp4_shards.lean.in) | 3 | 3 | 3 | 1785 | Selected tensor bytes, shape, shard order and probe ticks. Layer picks the tensors. Header spelling, unrelated tensors and container metadata stay external. |
| [narrow](../factory/readback/narrow.py) | [Export](../factory/readback/narrow.lean.in) | 3 | 3 | 3 | 545 | All four-bit lanes, scales, accumulator and output words. Hex case and the file label stay external. |
| [nested](../factory/readback/nested.py) | [Export](../factory/readback/nested.lean.in) | 3 | 6 | 3 | 2506 | Arrow buffers including slice margins, validity, offsets, query and row provenance. The Parquet digest has its own equality. The PyArrow version stays external. |
| [pixels](../factory/readback/pixels.py) | [Export](../factory/readback/pixels.lean.in) | 3 | 3 | 3 | 1659 | RGBA data, register dependencies, shuffle masks and store destinations in two fixed straight-line routines. Excludes alignment, metadata and relative store timing. |
| [public-transfer](../factory/readback/public_transfer.py) | [Export](../factory/readback/public_transfer.lean.in) | 3 | 3 | 3 | 62387 | Public test fragments, tags, widths and offsets. The integer word and explicit byte length preserve trailing zero bytes. |
| [qdq-axis](../factory/readback/qdq_axis.py) | [Export](../factory/readback/qdq_axis.lean.in) | 3 | 3 | 3 | 1626 | Per-axis parameters and measured frames for both optimization settings and the reference engine. Assumes the supplied plan describes the admitted ONNX graphs. |
| [request-fork](../factory/readback/request_fork.py) | [Export](../factory/readback/request_fork.lean.in) | 3 | 3 | 3 | 404 | Both queue branches and the restored snapshot. Request kind fixes the byte width. Responses retain the original byte order. |
| [settlement-retry](../factory/readback/settlement_retry.py) | [Export](../factory/readback/settlement_retry.lean.in) | 3 | 12 | 3 | 1149 | Frames, policy, prior usage and requests. The latter three are separate certificate definitions. Empty extra data is checked and unused reply slots default to timeout. |
| [ties](../factory/readback/ties.py) | [Export](../factory/readback/ties.lean.in) | 5 | 5 | 10 | 1532 | Full checkpoint, tensor views, gradients and both optimizer runs. Strict loading and the fixed SGD configuration are preconditions. |
| [vectored](../factory/readback/vectored.py) | [Export](../factory/readback/vectored.lean.in) | 3 | 3 | 3 | 12593 | Public payload, file, offsets, offered writes and post-read buffers. Empty vectors and padding remain visible. The operating system is external. |
| [vnni](../factory/readback/vnni.py) | [Export](../factory/readback/vnni.lean.in) | 5 | 5 | 10 | 1336 | Physical bytes, accumulators, even and odd lanes and the recorded result. The version tag stays external. |
| [wallet-delivery](../factory/readback/wallet_delivery.py) | [Export](../factory/readback/wallet_delivery.lean.in) | 3 | 3 | 3 | 1127 | Transactions, receipts, logs, waits and balances. Fixed-width hex fields become integers. The wallet profile is checked separately. |
| [weight-sync](../factory/readback/weight_sync.py) | [Export](../factory/readback/weight_sync.lean.in) | 3 | 3 | 3 | 1247 | Versioned BF16 sources, rank slices, activation acknowledgements, sampling ranges and probe results. |
| [iceberg](../factory/readback/iceberg.py) | [Export](../factory/readback/iceberg.lean.in) | 3 | 3 | 3 | 185 | Snapshot and file sequence numbers, position deletes, tasks, opened masks, scans and ordered pages from two readers. |
| [stablecoin-ledger](../factory/readback/stablecoin_ledger.py) | [Export](../factory/readback/stablecoin_ledger.lean.in) | 3 | 3 | 3 | 932 | Chain policy, registry, successive block histories, notifications, posting batches and balances. |
| [kv-cache](../factory/readback/kv_cache.py) | [Export](../factory/readback/kv_cache.lean.in) | 5 | 5 | 10 | 4472 | Layout, declared projections, event order, physical leases, run weights, cache words and scores. Floats use recorded fixed-point values. |
| [tensor-layout](../factory/readback/tensor_layout.py) | [Export](../factory/readback/tensor_layout.lean.in) | 3 | 3 | 3 | 30678 | Batch shape, unpadded scales, packed bytes, ownership, device layout offsets and packed FP4 values. |
| [ai-metering](../factory/readback/ai_metering.py) | [Export](../factory/readback/ai_metering.lean.in) | 4 | 4 | 6 | 199 | Provider and retail rates, separate request attempts, usage statements and customer charges. |
| [nccl-trace](../factory/readback/nccl_trace.py) | [Export](../factory/readback/nccl_trace.lean.in) | 4 | 4 | 6 | 624 | Collective calls and recorder events, process groups, bucket coordinates, names and gradient values. |
| [cctp](../factory/readback/cctp.py) | [Export](../factory/readback/cctp.lean.in) | 3 | 3 | 3 | 270 | Deployment route, burns, destination receipts, full nonces, retries and order postings. |
| [async-nav](../factory/readback/async_nav.py) | [Export](../factory/readback/async_nav.lean.in) | 3 | 3 | 3 | 1185 | Opening positions, requests and settlements by epoch, cutoff and closing positions. |
| [paid-inference](../factory/readback/paid_inference.py) | [Export](../factory/readback/paid_inference.lean.in) | 5 | 5 | 10 | 664 | Requests, payment authorizations, transfers, delivery outcomes, model data and the service ledger. |
| [cdc](../factory/readback/cdc.py) | [Export](../factory/readback/cdc.lean.in) | 3 | 3 | 3 | 423 | Initial rows, committed transaction changes, delivery order, checkpoints, sink writes and snapshots. |
| [fix](../factory/readback/fix.py) | [Export](../factory/readback/fix.lean.in) | 3 | 3 | 3 | 534 | Delivered reports and sequence numbers, execution references, callbacks, active fills and book totals. |
| [rosbag](../factory/readback/rosbag.py) | [Export](../factory/readback/rosbag.lean.in) | 4 | 4 | 6 | 2348 | Source and destination packet order, sensor and transform identities, decoded measurements and reported positions. |
| **Total** | | **206** | **218** | **756** | **190,588** | 37 projects |
