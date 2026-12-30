# What does the certificate prove?

[中文](PREMISES.zh-CN.md) · [Proof paths](DERIVATIONS.md) · [Primary cases](certificates.json) · [Additional cases](profiles.json) · [Validation record](README.md)

Start with a project or command. Each entry separates the facts checked on the input, the inference made by the theorem and the assumptions that remain. Source links point to the exact commits and lines.

**90 paths use 74 distinct library theorems.** The two Qwen cases use one counting rule. Each industrial study checks its baseline and two further successful runs under the same rule. The starting cases have 105 references to 104 distinct input files. The [163 compiled proofs](derivations.json) also cover additional recordings and generated variations.

A direct comparison can establish an equality on a run. A projection may only select one fact from a larger checked statement. To assess a stronger claim, read the linked definition and theorem together. The kernel checks the formal statement. The mapping from a runtime event to a recorded value still needs evidence.

| Primary case | Other paths in the same project |
| --- | --- |
| [lean-reorg](#lean-reorg) | [receipt-window](#receipt-window) |
| [lean-parquet](#lean-parquet) | [groups](#groups) |
| [lean-collectives](#lean-collectives) | [overlap](#overlap) |
| [lean-ai-labs](#lean-ai-labs) | [MiniGPU](#minigpu) · [MiniTensor](#minitensor) · [MiniFloat](#minifloat) · [MiniCompiler](#minicompiler) · [MiniCollectives](#minicollectives) · [MiniAttention](#miniattention) · [MiniKVCache](#minikvcache) · [batchnorm](#batchnorm) |
| [lean-seq-packing](#lean-seq-packing) | [kv-decode](#kv-decode) |
| [lean-lora](#lean-lora) | [mixed](#mixed) |
| [lean-resharding](#lean-resharding) | [continuation](#continuation) |
| [lean-apache-arrow](#lean-apache-arrow) | [nested](#nested) |
| [lean-safetensors](#lean-safetensors) | [qwen](#qwen) · [qwen-wide](#qwen-wide) · [ties](#ties) |
| [lean-dlpack](#lean-dlpack) | [lifetime](#lifetime) |
| [lean-mxfp4-convert](#lean-mxfp4-convert) | [row-words](#row-words) · [mxfp4-shards](#mxfp4-shards) |
| [lean-stablehlo](#lean-stablehlo) | [window](#window) |
| [lean-microscaling](#lean-microscaling) | [narrow](#narrow) |
| [lean-quantization](#lean-quantization) | [qdq-axis](#qdq-axis) |
| [lean-quant-audit](#lean-quant-audit) | [vnni](#vnni) |
| [lean-moe-routing](#lean-moe-routing) | [workers](#workers) |
| [lean-wallet-calls](#lean-wallet-calls) | [wallet](#wallet) · [viem-allowed](#viem-allowed) · [viem-blocked](#viem-blocked) · [wallet-delivery](#wallet-delivery) |
| [lean-erc7683](#lean-erc7683) | [intent-batch](#intent-batch) |
| [lean-agent-payments](#lean-agent-payments) | [settlement-retry](#settlement-retry) |
| [lean-erc-vaults](#lean-erc-vaults) | [custody](#custody) |
| [lean-eth-requests](#lean-eth-requests) | [encode](#encode) · [produce](#produce) · [queues](#queues) · [request-fork](#request-fork) |
| [lean-crypto-tactics](#lean-crypto-tactics) | [pixels](#pixels) |
| [lean-ml-dsa-codec](#lean-ml-dsa-codec) | [public-transfer](#public-transfer) |
| [lean-ml-kem-ntt](#lean-ml-kem-ntt) | [vectored](#vectored) |
| [lean-weight-sync](#lean-weight-sync) | [weight-sync](#weight-sync) |
| [lean-iceberg](#lean-iceberg) | [iceberg](#iceberg) |
| [lean-stablecoin-ledger](#lean-stablecoin-ledger) | [stablecoin-ledger](#stablecoin-ledger) |
| [lean-kv-cache](#lean-kv-cache) | [kv-cache](#kv-cache) |
| [lean-tensor-layout](#lean-tensor-layout) | [tensor-layout](#tensor-layout) |
| [lean-ai-metering](#lean-ai-metering) | [ai-metering](#ai-metering) |
| [lean-nccl-trace](#lean-nccl-trace) | [nccl-trace](#nccl-trace) |
| [lean-cctp](#lean-cctp) | [cctp](#cctp) |
| [lean-async-nav](#lean-async-nav) | [async-nav](#async-nav) |
| [lean-paid-inference](#lean-paid-inference) | [paid-inference](#paid-inference) |
| [lean-cdc](#lean-cdc) | [cdc](#cdc) |
| [lean-fix](#lean-fix) | [fix](#fix) |
| [lean-rosbag](#lean-rosbag) | [rosbag](#rosbag) |

## Reproduce a result

Run from the trusted hub. The following commands reissue the primary certificate for training recovery and the certificates for the continuation experiment. The [replay guide](DERIVATIONS.md) explains the output and how to select other projects.

```sh
python3 factory.py --root .. clone lean-resharding --https
python3 -S -m factory.derivations --root .. --check lean-resharding
```

## lean-reorg

[`Reorg.recovery_sound`](https://github.com/shencebebetterme/lean-reorg/blob/c43220509a3f5d599d795cd6bcada077a3bba93c/Reorg/Recovery.lean#L171) · [Check or supporting lemma](https://github.com/shencebebetterme/lean-reorg/blob/c43220509a3f5d599d795cd6bcada077a3bba93c/Reorg/Recovery.lean#L72) · [`fork-replay.json`](https://github.com/shencebebetterme/lean-reorg/blob/c43220509a3f5d599d795cd6bcada077a3bba93c/examples/fork-replay.json)

- **Checked premise** (`accepted`) Ganache block links and log positions are checked. Checkpoint and backfill must each match their canonical segment by strict order and two-way membership, intervening actions stay at or above the cutoff, and late actions can only repeat entries or remove absent ones.
- **Result** (`consistent`) Strict order and mutual inclusion give equality of each segment. Rollback erases intervening effects, and the backfill followed by any prefix of stable deliveries yields the full window rebuild.
- **Scope** The caller supplies the canonical chain and complete block logs for one filter. The harness injects removals, outages and delivery order, and the proof does not validate old-branch ancestry or finality.

### receipt-window

[`Reorg.Receipts.audit_sound`](https://github.com/shencebebetterme/lean-reorg/blob/c43220509a3f5d599d795cd6bcada077a3bba93c/Reorg/Receipts.lean#L147) · [Check or supporting lemma](https://github.com/shencebebetterme/lean-reorg/blob/c43220509a3f5d599d795cd6bcada077a3bba93c/Reorg/ReceiptModel.lean#L148) · [`receipt-window.json`](https://github.com/shencebebetterme/lean-reorg/blob/c43220509a3f5d599d795cd6bcada077a3bba93c/examples/receipt-window.json)

- **Checked premise** (`ReceiptReplay.checked`) Ganache blocks and receipts are checked for consecutive heights, parent links, a receipt per transaction and block-wide log indices. The scan must be strictly ordered, contain only receipt logs passing the address and positional topic filter, and match the sum of per-receipt counts.
- **Result** (`ReceiptReplay.result`) Strict order rules out duplicates, equal subset size rules out omissions, and unique ordering yields exact equality with the filtered receipt rebuild. For any old index, rollback from the first height and a scan leave the lower entries followed by the rebuilt window.
- **Scope** Canonical blocks, transaction lists and receipt logs must be authentic and complete. Lower entries are preserved without checking their accuracy, and rollback also drops old entries above the query end.

## lean-parquet

[`Parquet.accepted_preserves_positions`](https://github.com/shencebebetterme/lean-parquet/blob/37e96f3da6a4a5e53770e781884398dc962c0303/Parquet.lean#L220) · [Check or supporting lemma](https://github.com/shencebebetterme/lean-parquet/blob/37e96f3da6a4a5e53770e781884398dc962c0303/Parquet.lean#L157) · [`mixed-groups.json`](https://github.com/shencebebetterme/lean-parquet/blob/37e96f3da6a4a5e53770e781884398dc962c0303/examples/mixed-groups.json)

- **Checked premise** (`accepted`) The four-group JSON yields a plan skipping only group 0. Statistics must cover every row and rule out a true predicate in each skipped group.
- **Result** (`rowIds`) Induction on three-valued SQL predicates justifies exclusion, discarding time-of-day bounds across midnight. Induction over groups then preserves group and row positions, order and multiplicity of matches.
- **Scope** The proof covers the supplied plan. File decoding is external and the model uses nullable microsecond timestamps without time zones.

### groups

[`Parquet.Multi.sound`](https://github.com/shencebebetterme/lean-parquet/blob/37e96f3da6a4a5e53770e781884398dc962c0303/ParquetGroups.lean#L237) · [Check or supporting lemma](https://github.com/shencebebetterme/lean-parquet/blob/37e96f3da6a4a5e53770e781884398dc962c0303/ParquetGroups.lean#L203) · [`groups-safe.json`](https://github.com/shencebebetterme/lean-parquet/blob/37e96f3da6a4a5e53770e781884398dc962c0303/examples/groups-safe.json)

- **Checked premise** (`GroupReplay.checked`) Checks cover seven groups, row IDs, statistics, skip reasons, counters and whole-group scan order. DataFusion results are recomputed on their respective inputs and DuckDB is compared directly with the unpruned baseline.
- **Result** (`GroupReplay.result`) Cumulative group lengths reconstruct IDs and local exclusions prove that either placement of IS TRUE preserves the independently numbered full scan in order. Each ID has one owner and no value covered by skipped statistics can match.
- **Scope** File decoding and the mapping from plan to predicate are trusted. The scan and final results come from separate runs, with retained groups inferred from scanned IDs.

## lean-collectives

[`Collectives.accepted_semantics`](https://github.com/shencebebetterme/lean-collectives/blob/bdbca11a4524680da9047789a8194b87769707af/Collectives.lean#L504) · [Check or supporting lemma](https://github.com/shencebebetterme/lean-collectives/blob/bdbca11a4524680da9047789a8194b87769707af/Collectives.lean#L90) · [`gloo.json`](https://github.com/shencebebetterme/lean-collectives/blob/bdbca11a4524680da9047789a8194b87769707af/examples/gloo.json)

- **Checked premise** (`Replay.verdict`) Each of six rounds checks operation, integer type, sizes and broadcast root across three ranks in group order. Four operations check outputs against input-based predictions, while AllToAll and Send/Recv check counts and blocks per directed pair.
- **Result** (`Replay.semantics`) Round and length bounds establish that every event and summand exists. Matching blocks whose lengths cover the buffer yield the entire receiver sequence in source order, including empty blocks.
- **Scope** Trust complete, correctly attributed records for one group, with one other peer per direction for Send/Recv. Integer sums must be representable, but intermediate overflow and network internals remain outside the model.

### overlap

[`Collectives.Overlap.sound`](https://github.com/shencebebetterme/lean-collectives/blob/bdbca11a4524680da9047789a8194b87769707af/Overlap.lean#L446) · [Check or supporting lemma](https://github.com/shencebebetterme/lean-collectives/blob/bdbca11a4524680da9047789a8194b87769707af/Overlap.lean#L434) · [`overlap.json`](https://github.com/shencebebetterme/lean-collectives/blob/bdbca11a4524680da9047789a8194b87769707af/examples/overlap.json)

- **Checked premise** (`OverlapReplay.checked`) Checks cover each group's communication and each rank's membership, handle pairing and issue order within groups. Greedy search must cover all calls when every first wait requires completion.
- **Result** (`OverlapReplay.result`) A ready call stays ready as other calls finish. This yields an execution covering each call once and a next step from every unfinished set, even when timeouts can return while retries still wait.
- **Scope** Assume complete ordered rank streams, accurate timeout observations, nonblocking posts and independent buffers. The ideal model gives no real backend guarantee of deadlock freedom or timely completion.

## lean-ai-labs

[`MiniAutodiff.Capture.check_iff`](https://github.com/shencebebetterme/lean-ai-labs/blob/e194a367848575ab1649397b5c38721dad634e11/MiniAutodiff/Capture.lean#L100) · [Check or supporting lemma](https://github.com/shencebebetterme/lean-ai-labs/blob/e194a367848575ab1649397b5c38721dad634e11/MiniAutodiff/Capture.lean#L40) · [`autodiff.json`](https://github.com/shencebebetterme/lean-ai-labs/blob/e194a367848575ab1649397b5c38721dad634e11/examples/autodiff.json)

- **Checked premise** (`Recorded.replay`) Reconstruct the scalar expression from PyTorch FX additions and multiplications. Check the forward value and initial gradient length directly, then compare the measured gradients with reverse accumulation from the initial buffer using seed −3.
- **Result** (`Recorded.valid`) Reverse accumulation gives the forward derivative scaled by the seed, yielding coefficients 42 and −36 here. Polynomial expansion shows that for any integer step along a single input axis, subtracting the constant and linear terms leaves a multiple of the squared step.
- **Scope** Trust extraction of the FX graph, initial buffer and observations. The proof uses integer polynomials and does not cover general floating-point rounding.

### MiniGPU

[`MiniGPU.Capture.sound`](https://github.com/shencebebetterme/lean-ai-labs/blob/e194a367848575ab1649397b5c38721dad634e11/MiniGPU/Capture.lean#L26) · [Check or supporting lemma](https://github.com/shencebebetterme/lean-ai-labs/blob/e194a367848575ab1649397b5c38721dad634e11/MiniGPU/Tile.lean#L49) · [`MiniGPU.json`](https://github.com/shencebebetterme/lean-ai-labs/blob/e194a367848575ab1649397b5c38721dad634e11/examples/observations/MiniGPU.json)

- **Checked premise** (`Observed.checked`) Nine PyTorch CPU probes cover a 128 × 4 tile. Each uses 127 and 128 for one address bit, and the checker compares every observed position with the tiled layout.
- **Result** (`Observed.conclusion`) Nine bits identify each of the 512 slots. The nine_iff lemma proves that every fixed read map consistent with the observations equals the tiled map, without assuming a permutation.
- **Scope** Trust per-position capture and bit order, with a single fixed map across probes. Data-dependent addressing and GPU execution are outside the check.

### MiniTensor

[`MiniTensor.Capture.sound`](https://github.com/shencebebetterme/lean-ai-labs/blob/e194a367848575ab1649397b5c38721dad634e11/MiniTensor/Capture.lean#L23) · [Check or supporting lemma](https://github.com/shencebebetterme/lean-ai-labs/blob/e194a367848575ab1649397b5c38721dad634e11/MiniTensor/AttentionScore.lean#L29) · [`MiniTensor.json`](https://github.com/shencebebetterme/lean-ai-labs/blob/e194a367848575ab1649397b5c38721dad634e11/examples/observations/MiniTensor.json)

- **Checked premise** (`Observed.checked`) Read a 2 × 2 key matrix from seven integers at offset 1 with strides (3, 1). Check the four PyTorch scores observed for the two standard basis queries.
- **Result** (`Observed.conclusion`) The select lemma shows that a basis dot product picks out one entry, so each observed column equals its corresponding key row. Taking dot products with those columns gives the scores for every two-dimensional integer query.
- **Scope** Trust the storage contents, view layout and query order. The extension concerns linear combinations of the measured rows, with no observation of other framework queries.

### MiniFloat

[`MiniFloat.Capture.sound`](https://github.com/shencebebetterme/lean-ai-labs/blob/e194a367848575ab1649397b5c38721dad634e11/MiniFloat/Capture.lean#L23) · [Check or supporting lemma](https://github.com/shencebebetterme/lean-ai-labs/blob/e194a367848575ab1649397b5c38721dad634e11/MiniFloat/E2M1.lean#L42) · [`MiniFloat.json`](https://github.com/shencebebetterme/lean-ai-labs/blob/e194a367848575ab1649397b5c38721dad634e11/examples/observations/MiniFloat.json)

- **Checked premise** (`Observed.checked`) Check the 98 E2M1 codes produced by ml_dtypes for both signs of magnitude i/8 with i from 0 through 48, including positive and negative zero.
- **Result** (`Observed.conclusion`) Agreement with convert is checked directly. The nearest_even lemma analyzes seven midpoints and compares all eight candidate magnitudes to prove minimum distance and even-code selection when distinct magnitudes tie.
- **Scope** Trust the input grid, signs and captured four-bit codes. The certificate covers these 98 observations and gives no guarantee for arbitrary floating-point inputs.

### MiniCompiler

[`MiniCompiler.Capture.sound`](https://github.com/shencebebetterme/lean-ai-labs/blob/e194a367848575ab1649397b5c38721dad634e11/MiniCompiler/Capture.lean#L20) · [Check or supporting lemma](https://github.com/shencebebetterme/lean-ai-labs/blob/e194a367848575ab1649397b5c38721dad634e11/MiniCompiler/Half.lean#L10) · [`MiniCompiler.json`](https://github.com/shencebebetterme/lean-ai-labs/blob/e194a367848575ab1649397b5c38721dad634e11/examples/observations/MiniCompiler.json)

- **Checked premise** (`Observed.checked`) Run a Clang-compiled C division-by-two function on all integers from −128 to 127. Compare each return value with an arithmetic shift after adding one to negative inputs.
- **Result** (`Observed.conclusion`) The biased_exact lemma proves truncation toward zero, and shift_exact characterizes when the uncorrected shift also agrees. Exactly the 64 negative odd inputs in the table fail that condition.
- **Scope** Trust host integer calls and input order. Lean uses unbounded integers and proves neither compiler correctness nor the behavior of negative shifts on every C platform.

### MiniCollectives

[`MiniCollectives.Capture.sound`](https://github.com/shencebebetterme/lean-ai-labs/blob/e194a367848575ab1649397b5c38721dad634e11/MiniCollectives/Capture.lean#L28) · [Check or supporting lemma](https://github.com/shencebebetterme/lean-ai-labs/blob/e194a367848575ab1649397b5c38721dad634e11/MiniCollectives/Capture.lean#L12) · [`MiniCollectives.json`](https://github.com/shencebebetterme/lean-ai-labs/blob/e194a367848575ab1649397b5c38721dad634e11/examples/observations/MiniCollectives.json)

- **Checked premise** (`Observed.checked`) Use the four Gloo ranks’ round-zero tokens as inputs and check every token and running total against a stride-one ring. Agreement between a separate all_reduce and the last ring totals is checked directly.
- **Result** (`Observed.conclusion`) Induction in token_origin identifies the input position whose value each token matches. The all_reduce lemma proves that three rounds give every rank the input sum, so the checked equality also gives 8 for each reference value.
- **Scope** Trust rank and round capture and assume synchronous rounds with exact integer addition. Two ranks start with 2, so a value alone cannot identify the actual sender.

### MiniAttention

[`MiniAttention.Capture.sound`](https://github.com/shencebebetterme/lean-ai-labs/blob/e194a367848575ab1649397b5c38721dad634e11/MiniAttention/Capture.lean#L31) · [Check or supporting lemma](https://github.com/shencebebetterme/lean-ai-labs/blob/e194a367848575ab1649397b5c38721dad634e11/MiniAttention/Online.lean#L79) · [`MiniAttention.json`](https://github.com/shencebebetterme/lean-ai-labs/blob/e194a367848575ab1649397b5c38721dad634e11/examples/observations/MiniAttention.json)

- **Checked premise** (`Observed.checked`) Check that live scores respect the cap and each PyTorch CPU chunk state matches the prediction scaled to its own peak. Also check the recorded merge against applying merge to those two observed states.
- **Result** (`Observed.conclusion`) The merge_scale lemma proves that division by powers of two is exact when aligning peaks, so the merged state equals a single scaled pass over the concatenation. Cross multiplication preserves normalization, with mass 5 and weighted sum −4 here.
- **Scope** Trust masks and chunk capture under the exact power-of-two weight model. The cross product does not define a ratio at zero mass, and floating-point softmax is outside the proof.

### MiniKVCache

[`MiniKVCache.Capture.sound`](https://github.com/shencebebetterme/lean-ai-labs/blob/e194a367848575ab1649397b5c38721dad634e11/MiniKVCache/Capture.lean#L34) · [Check or supporting lemma](https://github.com/shencebebetterme/lean-ai-labs/blob/e194a367848575ab1649397b5c38721dad634e11/MiniKVCache/Pages.lean#L48) · [`MiniKVCache.json`](https://github.com/shencebebetterme/lean-ai-labs/blob/e194a367848575ab1649397b5c38721dad634e11/examples/observations/MiniKVCache.json)

- **Checked premise** (`Observed.checked`) Select the destination from the PyTorch pre-write snapshot and write instruction. Check that no other owner references it and that the entire post-write page table and physical pool match the copy-on-write model.
- **Result** (`Observed.conclusion`) The store_correct lemma splits on the owner and uses exclusive access to the destination to derive a one-position logical update. After writing 99 here, the other owner still reads 11 and 12.
- **Scope** Trust capture of the table, pool and write instruction. The certificate covers one write with two owners and two two-element pages, excluding concurrency and allocator behavior.

### batchnorm

[`MiniAutodiff.BatchNorm.sound`](https://github.com/shencebebetterme/lean-ai-labs/blob/e194a367848575ab1649397b5c38721dad634e11/MiniAutodiff/BatchNorm.lean#L207) · [Check or supporting lemma](https://github.com/shencebebetterme/lean-ai-labs/blob/e194a367848575ab1649397b5c38721dad634e11/MiniAutodiff/BatchNorm.lean#L46) · [`direct.json`](https://github.com/shencebebetterme/lean-ai-labs/blob/e194a367848575ab1649397b5c38721dad634e11/examples/batchnorm/direct.json)

- **Checked premise** (`BatchReplay.checked`) Use merged raw moments to check PyTorch’s post-backward count, mean and running variance updated with unbiased batch variance. Direct checks cover Q16 training and evaluation rounding intervals and equality of the final evaluation and training snapshots.
- **Result** (`BatchReplay.result`) A pairwise squared-difference identity connects local checks to a rational recurrence using the supplied momentum, initial state and batch inputs. Induction proves every prefix state and count, and strict half-tick bounds make training and evaluation outputs unique.
- **Scope** Trust logical batch boundaries and captured snapshots. This covers one non-affine channel with integer inputs and exact Q16 buffers, rejects half-tick ties and excludes gradients and general floating-point behavior.

## lean-seq-packing

[`Packing.Measured.source_mean`](https://github.com/shencebebetterme/lean-seq-packing/blob/cd3bff7443a3f9d7897119067fc2aaa8f0211a97/Packing/Measured.lean#L283) · [Check or supporting lemma](https://github.com/shencebebetterme/lean-seq-packing/blob/cd3bff7443a3f9d7897119067fc2aaa8f0211a97/Packing/Measured.lean#L109) · [`ddp.json`](https://github.com/shencebebetterme/lean-seq-packing/blob/cd3bff7443a3f9d7897119067fc2aaa8f0211a97/examples/measured/ddp.json)

- **Checked premise** (`MeasuredReplay.accepted`) The source window determines labels, accumulation and synchronization. For this update, integer cross-products check microbatch contributions and compare all 65 coordinates of each rank and the independent run with the reduction.
- **Result** (`MeasuredReplay.sourceMean`) DDP averaging cancels the world-size factor. Matching active shifted labels to supervised adjacent tokens within each row gives the exact mean of five pair scores for each coordinate in this sample.
- **Scope** The claim covers loss and gradients for a fixed 8×8 embedding on a 10⁻¹² grid. It trusts the scoring formulas, floating-point evaluation, quantization and hook capture, without verifying general autodiff.

### kv-decode

[`Packing.KV.decode_equivalence`](https://github.com/shencebebetterme/lean-seq-packing/blob/cd3bff7443a3f9d7897119067fc2aaa8f0211a97/Packing/KV.lean#L433) · [Check or supporting lemma](https://github.com/shencebebetterme/lean-seq-packing/blob/cd3bff7443a3f9d7897119067fc2aaa8f0211a97/Packing/KV.lean#L96) · [`swap.json`](https://github.com/shencebebetterme/lean-seq-packing/blob/cd3bff7443a3f9d7897119067fc2aaa8f0211a97/examples/kv/swap.json)

- **Checked premise** (`KVReplay.checked`) Each frame checks parent selection for keys and values in every layer, retained cache and fresh projections. Query tokens, positions, read slots and logits are directly compared with expectations from uncached records and the causal rule.
- **Result** (`KVReplay.result`) Induction over frames recovers the logical cache prefix after removing left padding. Reading each layer's keys and values from physical slots and joining frames yields the full independent event stream and contexts for each request.
- **Scope** Trust request identities, independent references and CPU capture for one KV head on a shared 10⁻⁴ grid. The proof does not derive logits from attention equations, and a wrong selection may still preserve the event stream.

## lean-lora

[`Lora.Peft.certified`](https://github.com/shencebebetterme/lean-lora/blob/875e25e44dca918b471f59b521c8c7cc9a35cdc0/Lora/Peft.lean#L107) · [Check or supporting lemma](https://github.com/shencebebetterme/lean-lora/blob/875e25e44dca918b471f59b521c8c7cc9a35cdc0/Lora/Peft.lean#L88) · [`input.json`](https://github.com/shencebebetterme/lean-lora/blob/875e25e44dca918b471f59b521c8c7cc9a35cdc0/examples/conv1d/input.json) · [`adapter_config.json`](https://github.com/shencebebetterme/lean-lora/blob/875e25e44dca918b471f59b521c8c7cc9a35cdc0/examples/conv1d/adapter_config.json) · [`base.safetensors`](https://github.com/shencebebetterme/lean-lora/blob/875e25e44dca918b471f59b521c8c7cc9a35cdc0/examples/conv1d/base.safetensors) · [`adapter_model.safetensors`](https://github.com/shencebebetterme/lean-lora/blob/875e25e44dca918b471f59b521c8c7cc9a35cdc0/examples/conv1d/adapter_model.safetensors) · [`peft_merged.safetensors`](https://github.com/shencebebetterme/lean-lora/blob/875e25e44dca918b471f59b521c8c7cc9a35cdc0/examples/conv1d/peft_merged.safetensors) · [`run.json`](https://github.com/shencebebetterme/lean-lora/blob/875e25e44dca918b471f59b521c8c7cc9a35cdc0/examples/conv1d/run.json)

- **Checked premise** (`linked`) Decode PEFT factors, original and merged weights, biases, input and observations in storage order. Check the scale of 3/2, every merged coefficient in transposed storage and both observed outputs against the candidate projection.
- **Result** (`capturedMerge`) Entrywise equality determines the merged matrix. Distributivity and associativity show that for every rational input its projection equals the original biased projection plus the scaled adapter output, giving equal decoded outputs at the sample.
- **Scope** Trust configuration parsing, tensor selection from file headers and PEFT capture. The proof covers exact arithmetic for one layer, excluding general floating-point rounding.

### mixed

[`Lora.Mixed.sound`](https://github.com/shencebebetterme/lean-lora/blob/875e25e44dca918b471f59b521c8c7cc9a35cdc0/Lora/Mixed.lean#L236) · [Check or supporting lemma](https://github.com/shencebebetterme/lean-lora/blob/875e25e44dca918b471f59b521c8c7cc9a35cdc0/Lora/Mixed.lean#L192) · [`mixed.json`](https://github.com/shencebebetterme/lean-lora/blob/875e25e44dca918b471f59b521c8c7cc9a35cdc0/examples/mixed.json)

- **Checked premise** (`Observed.checked`) Compare row groups derived from PEFT requests and from adapter names logged by the dispatch hook, then check branch intermediates, scales, delta matrices, merge order, weights and bias. On six rows, directly compare mixed with isolated outputs and stacked with merged outputs, and check the disabled run.
- **Result** (`Observed.conclusion`) Row groups uniquely recover each route, including base-only rows. Linearity and permutation invariance of the delta sum prove that for any rational input, visiting all required branches without repeats implements per-row selection and the merged projection equals the base plus active adapter updates in any order.
- **Scope** Trust the intended requests and hook capture. The scope is one evaluation-mode projection, excluding dropout, adapter bias and general F32 rounding.

## lean-resharding

[`Reshard.Optimizer.next_sharded`](https://github.com/shencebebetterme/lean-resharding/blob/3a463d860c070260e4dcf848d63b313bfe4921a6/Reshard/Optimizer.lean#L265) · [Check or supporting lemma](https://github.com/shencebebetterme/lean-resharding/blob/3a463d860c070260e4dcf848d63b313bfe4921a6/Reshard/Optimizer.lean#L96) · [`adam.json`](https://github.com/shencebebetterme/lean-resharding/blob/3a463d860c070260e4dcf848d63b313bfe4921a6/examples/optimizer/adam.json)

- **Checked premise** (`ResumeCapture.accepted`) The DCP export is checked by fully qualified name for origin, shape, group, options and step. Contiguous shards must reassemble to the saved layout, weights and both moments.
- **Result** (`ResumeCapture.reassembled`) Unique coverage and per-name matches give equal lookups. Induction over shards translates local indices by their offsets, showing that one sharded AdamW step followed by assembly yields the dense update, including moments and counters.
- **Scope** Trust export completeness, attribution and the intended layout. Both runs share inputs, RNG state, a deterministic gradient function and scalar arithmetic, with PyTorch rounding and distributed I/O outside the proof.

### continuation

[`Reshard.Continuation.continuation`](https://github.com/shencebebetterme/lean-resharding/blob/3a463d860c070260e4dcf848d63b313bfe4921a6/Reshard/Continuation.lean#L399) · [Check or supporting lemma](https://github.com/shencebebetterme/lean-resharding/blob/3a463d860c070260e4dcf848d63b313bfe4921a6/Reshard/Continuation.lean#L99) · [`replay.json`](https://github.com/shencebebetterme/lean-resharding/blob/3a463d860c070260e4dcf848d63b313bfe4921a6/examples/continuation/replay.json)

- **Checked premise** (`ContinuationReplay.checked`) checkpointOK inspects only the optimizer and initial checkpoint state. The sampling permutation, cursor, batch size, CPU RNG state and StepLR state must satisfy the model and match after restoration.
- **Result** (`ContinuationReplay.result`) Each step preserves contiguous shards and commutes with assembly. Induction on the step budget gives identical batches, masks, losses, gradients and updated states for every prefix of the remaining epoch.
- **Scope** Both runs use the same data and deterministic engine. The separate measured check directly compares the captured histories, without verifying the CPU RNG algorithm or floating-point kernels.

## lean-apache-arrow

[`Arrow.Replay.uniqueTake`](https://github.com/shencebebetterme/lean-apache-arrow/blob/820932ae8be8b2901b7ad816e5bc03951f316969/Arrow/Replay.lean#L186) · [Check or supporting lemma](https://github.com/shencebebetterme/lean-apache-arrow/blob/820932ae8be8b2901b7ad816e5bc03951f316969/Arrow/Replay.lean#L139) · [`keyed-shuffled.json`](https://github.com/shencebebetterme/lean-apache-arrow/blob/820932ae8be8b2901b7ad816e5bc03951f316969/examples/keyed-shuffled.json)

- **Checked premise** (`ArrowKeyedCase.checkedTake`) The certificate checks decoded buffers and column lengths, requiring identical sets of unique, non-null integer IDs. Pairing by key and restoring source order yields the checked indices 3, 2, 0, 1.
- **Result** (`ArrowKeyedCase.uniqueTake`) The pairing gives an in-bounds permutation that recovers the source IDs. Distinct candidate IDs force every index list recovering that sequence to agree position by position.
- **Scope** Buffer capture and stable ID assignment are trusted. Uniqueness concerns logical IDs, so raw payload bytes beneath nulls can differ.

### nested

[`Arrow.Nested.sound`](https://github.com/shencebebetterme/lean-apache-arrow/blob/820932ae8be8b2901b7ad816e5bc03951f316969/Arrow/Nested.lean#L132) · [Check or supporting lemma](https://github.com/shencebebetterme/lean-apache-arrow/blob/820932ae8be8b2901b7ad816e5bc03951f316969/Arrow/Nested.lean#L55) · [`nested-safe.json`](https://github.com/shencebebetterme/lean-apache-arrow/blob/820932ae8be8b2901b7ad816e5bc03951f316969/examples/nested-safe.json)

- **Checked premise** (`NestedReplay.checked`) After validating the PyArrow buffers and lengths, the checker compares columns for the 21-row timestamp mask, four selected IDs, filtered lists, and the owners and values of eight flattened children.
- **Result** (`NestedReplay.result`) Physical and logical decoding agree. Pairing the separately checked tags and values in order recovers both reference sequences and characterizes child membership in both directions by original group, row and slot.
- **Scope** The example constructs the list column separately. Buffer and tag capture and alignment with Parquet timestamps are trusted, and the IPC implementation remains external.

## lean-safetensors

[`SafeTensors.BF16.Summary.changes`](https://github.com/shencebebetterme/lean-safetensors/blob/db72acaf03d928368b5cb6b8701448b3f37b4b3a/SafeTensors/BF16Policies.lean#L113) · [Check or supporting lemma](https://github.com/shencebebetterme/lean-safetensors/blob/db72acaf03d928368b5cb6b8701448b3f37b4b3a/SafeTensors/BF16Half.lean#L56) · [`qwen-int8.json`](https://github.com/shencebebetterme/lean-safetensors/blob/db72acaf03d928368b5cb6b8701448b3f37b4b3a/docs/qwen-int8.json) · [`qwen-rounding.json`](https://github.com/shencebebetterme/lean-safetensors/blob/db72acaf03d928368b5cb6b8701448b3f37b4b3a/docs/qwen-rounding.json)

- **Checked premise** (`PublishedINT8.valid`) For 168 Qwen summaries the certificate checks scales, half-peak rounding and accuracy. It directly checks the formulas assigning each difference count either zero or the supplied half-peak frequency.
- **Result** (`PublishedINT8.changes`) Coprimality of the peak magnitude with 127 and precision bounds restrict byte changes to half-peak magnitudes with different rounded codes. List induction relates the formulas to byte differences from FP32 division for three alternatives.
- **Scope** A full matrix still requires the reported half-peak frequency and finite, peak-bounded BF16 weights satisfying the accuracy conditions of all four policies.

### qwen

[`SafeTensors.BF16.Block.count`](https://github.com/shencebebetterme/lean-safetensors/blob/db72acaf03d928368b5cb6b8701448b3f37b4b3a/SafeTensors/BF16Block.lean#L119) · [Check or supporting lemma](https://github.com/shencebebetterme/lean-safetensors/blob/db72acaf03d928368b5cb6b8701448b3f37b4b3a/SafeTensors/BF16Block.lean#L46) · [`qwen-int8-block.json`](https://github.com/shencebebetterme/lean-safetensors/blob/db72acaf03d928368b5cb6b8701448b3f37b4b3a/docs/qwen-int8-block.json)

- **Checked premise** (`QwenBlock.validated`) For 896 BF16 weights in Qwen layer 21, row 567, the certificate checks peak, scale, zero point and per-word rounding accuracy. Each ONNX I8 byte is checked directly against modeled FP32 division.
- **Result** (`QwenBlock.changes`) Substituting the checked FP32 results reduces difference counts to rounding at half peak. Three weights have that magnitude, giving 3, 0 and 3 changed bytes for exact ratio, FP64 division and FP32 reciprocal multiplication respectively.
- **Scope** Extraction of corresponding bytes from the weights and ONNX initializer is trusted. The result covers this row and leaves inference execution unverified.

### qwen-wide

[`SafeTensors.BF16.Block.count`](https://github.com/shencebebetterme/lean-safetensors/blob/db72acaf03d928368b5cb6b8701448b3f37b4b3a/SafeTensors/BF16Block.lean#L119) · [Check or supporting lemma](https://github.com/shencebebetterme/lean-safetensors/blob/db72acaf03d928368b5cb6b8701448b3f37b4b3a/SafeTensors/BF16Policies.lean#L36) · [`qwen-int8-block-wide.json`](https://github.com/shencebebetterme/lean-safetensors/blob/db72acaf03d928368b5cb6b8701448b3f37b4b3a/docs/qwen-int8-block-wide.json)

- **Checked premise** (`QwenBlock.validated`) Layer 0, row 1486 supplies another 896 BF16 weights and matching ONNX I8 bytes. The certificate checks FP32 division and policy accuracy per word, plus peak, scale and zero point.
- **Result** (`QwenBlock.changes`) Only one weight has half-peak magnitude, giving 0, 1 and 0 changed bytes for exact ratio, FP64 division and FP32 reciprocal multiplication respectively. A separate check locates the change from 64 to 63 at index 144.
- **Scope** Row extraction and alignment with the ONNX initializer column are trusted. The FP64 result models division by the stored FP32 scale without measuring a deployed operator.

### ties

[`SafeTensors.Ties.sound`](https://github.com/shencebebetterme/lean-safetensors/blob/db72acaf03d928368b5cb6b8701448b3f37b4b3a/SafeTensors/Ties.lean#L345) · [Check or supporting lemma](https://github.com/shencebebetterme/lean-safetensors/blob/db72acaf03d928368b5cb6b8701448b3f37b4b3a/SafeTensors/Ties.lean#L100) · [`tied.json`](https://github.com/shencebebetterme/lean-safetensors/blob/db72acaf03d928368b5cb6b8701448b3f37b4b3a/examples/ties/tied.json)

- **Checked premise** (`TiedReplay.checked`) The full single-key checkpoint is checked and each PyTorch run independently replays its linear loss, gradients and exact SGD step under its own bindings. Head offsets and parameter sharing with the embedding must agree.
- **Result** (`TiedReplay.result`) The same file and access plan yield equal initial values, hence equal losses, gradients and updates. Both views remain equal after any number of steps with a common deterministic backward function and pointwise update.
- **Scope** Object and storage identities, optimizer enumeration and tensor capture are trusted. Exact arithmetic covers two views of one storage and excludes general floating-point rounding and stateful optimizers.

## lean-dlpack

[`DLPack.Handoff.same_reads`](https://github.com/shencebebetterme/lean-dlpack/blob/0ea83bacdbf1fd0cc48133157af08f76622c1d6e/DLPack/Handoff.lean#L104) · [Check or supporting lemma](https://github.com/shencebebetterme/lean-dlpack/blob/0ea83bacdbf1fd0cc48133157af08f76622c1d6e/DLPack/Exchange.lean#L33) · [`transpose.json`](https://github.com/shencebebetterme/lean-dlpack/blob/0ea83bacdbf1fd0cc48133157af08f76622c1d6e/examples/numpy/transpose.json)

- **Checked premise** (`Evidence.decision`) NumPy reverses a slice of a 72-byte array and transposes it. The checker validates the capsule header and checks types, shapes, bounds and address maps from source to capsule and from capsule to receiver.
- **Result** (`Evidence.allReads`) For nonempty views of equal shape, the start and strides on axes longer than one determine every address. Composing both maps proves bytewise address equality and bounds at every valid coordinate, so reads agree on any shared snapshot.
- **Scope** The host supplies the common allocation base, capacity and accurate descriptors. Concurrent writes and object lifetimes are outside the proof.

### lifetime

[`DLPack.Lifetime.sound`](https://github.com/shencebebetterme/lean-dlpack/blob/0ea83bacdbf1fd0cc48133157af08f76622c1d6e/DLPack/Lifetime.lean#L576) · [Check or supporting lemma](https://github.com/shencebebetterme/lean-dlpack/blob/0ea83bacdbf1fd0cc48133157af08f76622c1d6e/DLPack/Lifetime.lean#L87) · [`numpy.json`](https://github.com/shencebebetterme/lean-dlpack/blob/0ea83bacdbf1fd0cc48133157af08f76622c1d6e/examples/lifetime/numpy.json)

- **Checked premise** (`Observed.checked`) A C producer and NumPy record adoption, an unused capsule and a refused import. The scanner checks handle liveness, alias and copy storage IDs, destruction and callback timing event by event, and directly compares each read with the original values.
- **Result** (`Observed.conclusion`) Checks on prefixes and final states imply that each access occurs within its handle lifetime and every handle is dropped once. Each session has one callback after all borrows end, and live independent copies remain readable afterward.
- **Scope** This relies on complete serial traces, accurate IDs, unchanged whole arrays and synchronous cleanup. A logged callback cannot establish that native memory was freed.

## lean-mxfp4-convert

[`ModelConversion.accepted_bf16`](https://github.com/shencebebetterme/lean-mxfp4-convert/blob/adf09eec983af1bf45aac797054413572ec9c729/ModelConversion/Activation.lean#L49) · [Check or supporting lemma](https://github.com/shencebebetterme/lean-mxfp4-convert/blob/adf09eec983af1bf45aac797054413572ec9c729/ModelConversion/Literal.lean#L78) · [`tiled.json`](https://github.com/shencebebetterme/lean-mxfp4-convert/blob/adf09eec983af1bf45aac797054413572ec9c729/examples/pair/tiled.json)

- **Checked premise** (`CheckedPair.decision`) For the GPT-OSS excerpt with 66 rows of five groups each, the checker compares each 16-byte payload and scale code at its target position, checks each row bias, and validates finiteness and prescribed padding.
- **Result** (`CheckedPair.outputs`) Equality of packed groups gives byte equality. Decoding weights and extending the dot product with zeros proves equal exact affine outputs on live rows and zero on padded rows for any BF16 activation that passes the finiteness check.
- **Scope** Safetensors field extraction is trusted. The result covers the selected projection and layout, excluding GPU rounding and whole-model equivalence.

### row-words

[`ModelConversion.accepted_bf16`](https://github.com/shencebebetterme/lean-mxfp4-convert/blob/adf09eec983af1bf45aac797054413572ec9c729/ModelConversion/Activation.lean#L49) · [Check or supporting lemma](https://github.com/shencebebetterme/lean-mxfp4-convert/blob/adf09eec983af1bf45aac797054413572ec9c729/ModelConversion/Whole.lean#L117) · [`tiled.json`](https://github.com/shencebebetterme/lean-mxfp4-convert/blob/adf09eec983af1bf45aac797054413572ec9c729/examples/pair/tiled.json)

- **Checked premise** (`CheckedPair.decision`) Row tables encode the same pair of GPT-OSS excerpt files. Across 128 target rows the checker compares whole FP4 rows, biases and words of four tiled scale codes, including finiteness and padding checks.
- **Result** (`CheckedPair.outputs`) Bit-level decomposition of rows and scale words establishes the layout requirements for every live and padded byte. For any finite BF16 activation, exact affine outputs are preserved on live rows and zero on padded rows.
- **Scope** Both encodings share one sample and rely on field extraction and the specified tile layout. Exact arithmetic excludes hardware accumulation rounding.

### mxfp4-shards

[`ModelConversion.Deploy.sound`](https://github.com/shencebebetterme/lean-mxfp4-convert/blob/adf09eec983af1bf45aac797054413572ec9c729/ModelConversion/Deploy.lean#L304) · [Check or supporting lemma](https://github.com/shencebebetterme/lean-mxfp4-convert/blob/adf09eec983af1bf45aac797054413572ec9c729/ModelConversion/Deploy.lean#L168) · [`split.json`](https://github.com/shencebebetterme/lean-mxfp4-convert/blob/adf09eec983af1bf45aac797054413572ec9c729/examples/shards/split.json)

- **Checked premise** (`ShardReplay.checked`) For shards of widths 21, 53 and 22, checks cover total width, finite transposed BF16 weights, exact values, zero signs and first-shard bias ownership. Gloo observations for all ones and the basis vector at index 21 are replayed separately.
- **Result** (`ShardReplay.result`) Matrix checks alone imply ordered, once-only column coverage. Induction combines the dot products and counts bias once, proving row equality for every integer input and bias multiplier independently of both probes.
- **Scope** File extraction and the mapping from ranks to actual input slices are trusted. The equality uses exact integer sums and gives no guarantee about floating-point reduction rounding.

## lean-stablehlo

[`StableHLO.Profile.Request.same_reads`](https://github.com/shencebebetterme/lean-stablehlo/blob/bb7537cd7a202622318a24384e9e1bae26f6a6e4/StableHLO/Profile.lean#L189) · [Check or supporting lemma](https://github.com/shencebebetterme/lean-stablehlo/blob/bb7537cd7a202622318a24384e9e1bae26f6a6e4/StableHLO/Profile.lean#L49) · [`aligned.json`](https://github.com/shencebebetterme/lean-stablehlo/blob/bb7537cd7a202622318a24384e9e1bae26f6a6e4/examples/profile/aligned.json)

- **Checked premise** (`checked`) The offline JSON supplies export constraints and deployment ranges. At the minimum shape, next width and maximum shape, check batch and block bounds, divisibility, bias broadcasting and prefix slice bounds, explicitly requiring equal source and target layouts.
- **Result** (`reads`) Divisibility of the first two widths gives divisibility of the step, and monotonicity extends the bounds to all 12 shapes. Expanding the batch stride and reducing the bias index modulo its width proves identical in-bounds data and bias addresses for direct and reshaped indexing at every output position.
- **Scope** This certificate omits MLIR binding and code generation checks. It trusts the supplied constraints and assumes deployment enforces the specified arithmetic progressions.

### window

[`StableHLO.Window.sound`](https://github.com/shencebebetterme/lean-stablehlo/blob/bb7537cd7a202622318a24384e9e1bae26f6a6e4/StableHLO/Window.lean#L553) · [Check or supporting lemma](https://github.com/shencebebetterme/lean-stablehlo/blob/bb7537cd7a202622318a24384e9e1bae26f6a6e4/StableHLO/Window.lean#L525) · [`wrapped.json`](https://github.com/shencebebetterme/lean-stablehlo/blob/bb7537cd7a202622318a24384e9e1bae26f6a6e4/examples/window/wrapped.json)

- **Checked premise** (`WindowReplay.checked`) Check fixed matrix sizes, the sampled starts and the conditions for handling negative indices on all four start intervals. Replay the updated cache and slice values and source IDs from JAX CPU against the respective models of the original and transposed graphs.
- **Result** (`WindowReplay.result`) The interval conditions give equal starts after negative-index handling and clamping. Cancelling the transposes proves equality of both outputs for every allowed start tuple and arbitrary data, while injective source IDs identify a unique in-bounds original or patch coordinate for each observation.
- **Scope** The model covers one two-dimensional write followed by a read, excluding aliasing and machine code. Trust graph-to-template mapping, CPU capture and enforcement of the start intervals.

## lean-microscaling

[`MX.GGML.Capture.accepted`](https://github.com/shencebebetterme/lean-microscaling/blob/c7a25c9a7d8365453bc904ad194d8243eb923480/Microscaling/GGML/Replay.lean#L175) · [Check or supporting lemma](https://github.com/shencebebetterme/lean-microscaling/blob/c7a25c9a7d8365453bc904ad194d8243eb923480/Microscaling/GGML/Audit.lean#L26) · [`ggml-cpu.json`](https://github.com/shencebebetterme/lean-microscaling/blob/c7a25c9a7d8365453bc904ad194d8243eb923480/examples/ggml-cpu.json)

- **Checked premise** (`GGMLReplay.verdict`) The GGML CPU trace contains six MXFP4 and Q8_0 block pairs spanning 192 lanes. The checker validates lengths, byte ranges and finite scales, then rounds multiplication and addition separately and compares every FP32 accumulator word.
- **Result** (`GGMLReplay.evidence`) The round trip preserves all input bytes and observed words. Induction on local rounding bounds proves that each nonempty prefix has a finite accumulator within the computed error bound of the exact dot product of the quantized operands.
- **Scope** The capture must be complete and the stated operation order accurate. The bound excludes input quantization error and reordered SIMD reductions.

### narrow

[`MX.Narrow.Record.sound`](https://github.com/shencebebetterme/lean-microscaling/blob/c7a25c9a7d8365453bc904ad194d8243eb923480/Microscaling/Narrow/Dot.lean#L143) · [Check or supporting lemma](https://github.com/shencebebetterme/lean-microscaling/blob/c7a25c9a7d8365453bc904ad194d8243eb923480/Microscaling/Narrow/Dot.lean#L75) · [`narrow-above.json`](https://github.com/shencebebetterme/lean-microscaling/blob/c7a25c9a7d8365453bc904ad194d8243eb923480/examples/narrow-above.json)

- **Checked premise** (`NarrowReplay.checked`) Each of the three NumPy MXFP4 blocks must report an exact FP32 dot product. The checker validates the FP32 total and FP16 cast, then independently tests the cast and a wider run’s comparison word against the exact total using rounding midpoints.
- **Result** (`NarrowReplay.result`) The direct rounding check, midpoint test and uniqueness give identical FP16 words with minimum error among finite candidates and ties to even. Exact 14-bit integer multiply-accumulate permits reordering lanes within blocks and permuting blocks.
- **Scope** The trace must correspond to the reported run. Permutations require exact rescaling and inter-block sums, excluding arbitrary floating-point reassociation and unobserved intermediate steps.

## lean-quantization

[`Quantization.Measured.Trace.word_at`](https://github.com/shencebebetterme/lean-quantization/blob/a879c06724a2625516683b784b7ccac313d7aac3/Quantization/MeasuredTrace.lean#L101) · [Check or supporting lemma](https://github.com/shencebebetterme/lean-quantization/blob/a879c06724a2625516683b784b7ccac313d7aac3/Quantization/MeasuredTrace.lean#L90) · [`fit.json`](https://github.com/shencebebetterme/lean-quantization/blob/a879c06724a2625516683b784b7ccac313d7aac3/examples/measured/fit.json)

- **Checked premise** (`MeasuredReplay.checked`) Build the table from the first 256 ONNX ReferenceEvaluator outputs. Check all 512 INT8 inputs in forward and reverse order, the reference outputs, both ONNX Runtime optimization settings and TOSA outputs, plus the multiplier interval for each code at the chosen shift.
- **Result** (`MeasuredReplay.deployment`) Agreement among recorded backends is checked directly. The interval constraints and exactness of the 64-bit multiply, add and shift imply that each recorded position equals the signed byte produced by the modeled rescaling and clipping.
- **Scope** Trust extraction and capture of one DQ→Q edge. The empirical table has no derivation from floating-point semantics and differs from results computed with the exact scale ratio at −80 and 80 in this sample.

### qdq-axis

[`Quantization.QAxis.Trace.sound`](https://github.com/shencebebetterme/lean-quantization/blob/a879c06724a2625516683b784b7ccac313d7aac3/Quantization/QAxis.lean#L194) · [Check or supporting lemma](https://github.com/shencebebetterme/lean-quantization/blob/a879c06724a2625516683b784b7ccac313d7aac3/Quantization/QAxis.lean#L41) · [`nchw.json`](https://github.com/shencebebetterme/lean-quantization/blob/a879c06724a2625516683b784b7ccac313d7aac3/examples/axis/nchw.json)

- **Checked premise** (`AxisReplay.checked`) Check that the transpose maps destination axis −1 back to source axis 1 and preserves the ordered channel steps and zero points. For calibration and probe inputs, check ONNX reference and runtime codes and dequantized values against the model for each side.
- **Result** (`AxisReplay.result`) Decomposing and recombining indices proves a bijection of addresses, identical channels and in-bounds parameter access. Substituting equal channel parameters shows that QDQ before or after the transpose gives identical codes and values for every input on the 1/16 grid.
- **Scope** Trust graph parsing and runtime capture. The scope is static ranks 2–6, at most 64 elements and specified power-of-two scales, excluding other rounding rules.

## lean-quant-audit

[`DeploymentAudit.Capture.agrees`](https://github.com/shencebebetterme/lean-quant-audit/blob/f0189bc9d044d8d8f13e84469170fe7aa7c205be/DeploymentAudit/Capture.lean#L58) · [Check or supporting lemma](https://github.com/shencebebetterme/lean-quant-audit/blob/f0189bc9d044d8d8f13e84469170fe7aa7c205be/DeploymentAudit/Capture.lean#L32) · [`fanout.json`](https://github.com/shencebebetterme/lean-quant-audit/blob/f0189bc9d044d8d8f13e84469170fe7aa7c205be/examples/fanout.json) · [`fanout.repaired.json`](https://github.com/shencebebetterme/lean-quant-audit/blob/f0189bc9d044d8d8f13e84469170fe7aa7c205be/examples/fanout.repaired.json) · [`rows.json`](https://github.com/shencebebetterme/lean-quant-audit/blob/f0189bc9d044d8d8f13e84469170fe7aa7c205be/examples/rows.json) · [`cpu.json`](https://github.com/shencebebetterme/lean-quant-audit/blob/f0189bc9d044d8d8f13e84469170fe7aa7c205be/examples/cpu.json)

- **Checked premise** (`ProjectionEvidence.sampled`) Check the original and canonical repair for compatible interfaces, split weights, Gather indices and residual cost. Compare all 12 ONNX Runtime CPU outputs of the repaired graph on four rows directly with the original exact dot products.
- **Result** (`ProjectionEvidence.observations`) Bounds on both passes and the Gather correspondence prove that the 32-bit sum equals the original dot product for every legal U8 row, even with independent permutations of paired elements in each pass. Every recorded cell therefore agrees with every allowed packing.
- **Scope** Trust extraction of matrices and indices from the graph and the CPU capture. The guarantee for other inputs applies to the two-pass arithmetic model.

### vnni

[`DeploymentAudit.VNNI.sound`](https://github.com/shencebebetterme/lean-quant-audit/blob/f0189bc9d044d8d8f13e84469170fe7aa7c205be/DeploymentAudit/VNNI.lean#L122) · [Check or supporting lemma](https://github.com/shencebebetterme/lean-quant-audit/blob/f0189bc9d044d8d8f13e84469170fe7aa7c205be/DeploymentAudit/VNNI.lean#L55) · [`vnni.json`](https://github.com/shencebebetterme/lean-quant-audit/blob/f0189bc9d044d8d8f13e84469170fe7aa7c205be/examples/vnni.json)

- **Checked premise** (`VNNIReplay.checked`) Check that the U8 row and S8 column share a permutation, use their own zero points to pad 37 entries to 48 and use 48 in the cross term. Replay the packed bytes against both register banks after each block, the C kernel’s merge and scalar results, and the independent ONNX Runtime CPU output.
- **Result** (`VNNIReplay.result`) Induction over blocks yields the dot products modulo 2³² for every prefix and register lane. Joint permutation, padding cancellation and signed bounds give the centered dot product for both observations and for every same-length U8 row under the same packing in the model.
- **Scope** The CLI covers one row and one column of length 1–128. The proof trusts register and scalar capture and decoding and leaves the compiler and processor unverified.

## lean-moe-routing

[`Moe.EP.Trace.restored_exact`](https://github.com/shencebebetterme/lean-moe-routing/blob/1dfb99c121947d89104201c2a5a2b1c347bb621e/Moe/Parallel.lean#L296) · [Check or supporting lemma](https://github.com/shencebebetterme/lean-moe-routing/blob/1dfb99c121947d89104201c2a5a2b1c347bb621e/Moe/Parallel.lean#L119) · [`ep.json`](https://github.com/shencebebetterme/lean-moe-routing/blob/1dfb99c121947d89104201c2a5a2b1c347bb621e/examples/ep.json) · [`ep-transport.json`](https://github.com/shencebebetterme/lean-moe-routing/blob/1dfb99c121947d89104201c2a5a2b1c347bb621e/examples/ep-transport.json)

- **Checked premise** (`Captured.verdict`) Scores determine the top-k experts. Checks cover padded slots, gates and the blocks and contents of both exchanges, requiring inverse indexing of sent IDs paired with replies to match the indexed restored values.
- **Result** (`Captured.restored`) Partitioning by source and destination gives a permutation of all job IDs paired with their table values. Each ID identifies one job, so restored scalars match dense table lookups in job order.
- **Scope** Trust the scores, gates, dense response table and pairing of the two exchange logs. Expert arithmetic, machine integer overflow and network implementation remain external.

### workers

[`Moe.Workers.Trace.sound`](https://github.com/shencebebetterme/lean-moe-routing/blob/1dfb99c121947d89104201c2a5a2b1c347bb621e/Moe/Workers.lean#L494) · [Check or supporting lemma](https://github.com/shencebebetterme/lean-moe-routing/blob/1dfb99c121947d89104201c2a5a2b1c347bb621e/Moe/Workers.lean#L114) · [`workers.json`](https://github.com/shencebebetterme/lean-moe-routing/blob/1dfb99c121947d89104201c2a5a2b1c347bb621e/examples/workers.json)

- **Checked premise** (`WorkerReplay.checked`) Checks cover counts, dispatched features, local expert parameters, ReLU activations and scalar projections in each live slot. Tagged replies must be conserved, and checks bind the inverse, gates and combination to recorded restored values.
- **Result** (`WorkerReplay.result`) Quotient and remainder identify each global expert, and receive offsets track computations. Live runs correspond one-to-one to reference jobs, the inverse covers each reply once, and responses and weighted token sums match the single-process model.
- **Scope** Trust source features, global model parameters, scores, gates and capture. The integer model excludes router score generation, floating-point computation and network liveness.

## lean-wallet-calls

[`Wallet.Evm.Capture.evidence`](https://github.com/shencebebetterme/lean-wallet-calls/blob/c3071bcc39471a8faed146315b0601436099ef97/Wallet/Evidence.lean#L62) · [Check or supporting lemma](https://github.com/shencebebetterme/lean-wallet-calls/blob/c3071bcc39471a8faed146315b0601436099ef97/Wallet/Evm.lean#L133) · [`atomic.json`](https://github.com/shencebebetterme/lean-wallet-calls/blob/c3071bcc39471a8faed146315b0601436099ef97/examples/evm/atomic.json)

- **Checked premise** (`accepted`) The atomic Anvil replay checks the wallet transcript, block order, Multicall encoding, frame inputs and receipt logs. The last status must match transaction outcomes and the derived call journal must equal the wallet journal.
- **Result** (`certified`) Labeling frame logs by call position ties each receipt log to a committed call with matching input. The proof equates confirmation with all transactions succeeding, and the certificate separately computes three commits and log owners 0, 0, 1, 1.
- **Scope** This execution profile trusts the complete local capture, contract identity and tracer conventions. It does not verify EVM bytecode, actual state changes or chain finality.

### wallet

[`Wallet.Recording.evidence`](https://github.com/shencebebetterme/lean-wallet-calls/blob/c3071bcc39471a8faed146315b0601436099ef97/Wallet/Recording.lean#L146) · [Check or supporting lemma](https://github.com/shencebebetterme/lean-wallet-calls/blob/c3071bcc39471a8faed146315b0601436099ef97/Wallet/Receipts.lean#L135) · [`atomic.json`](https://github.com/shencebebetterme/lean-wallet-calls/blob/c3071bcc39471a8faed146315b0601436099ef97/examples/sdk/atomic.json)

- **Checked premise** (`accepted`) EIP-5792 polls are checked against a host journal for batch ID, chain, capabilities and receipt prefixes. Confirmation requires all call indices in order and all receipts successful, and a terminal report must repeat unchanged.
- **Result** (`certified`) Ordered lengths of prefixes of the same list imply that later polls retain earlier receipts. Distinct call indices give each confirmed call one successful journal row, while a separate calculation maps all three sample calls to one transaction.
- **Scope** The host supplies the attribution of calls and logs within transactions, and polling assumes no reorg. Without execution frames, receipts alone cannot detect substitution of a silent call.

### viem-allowed

[`Wallet.Evm.FallbackRun.evidence`](https://github.com/shencebebetterme/lean-wallet-calls/blob/c3071bcc39471a8faed146315b0601436099ef97/Wallet/Retry.lean#L71) · [Check or supporting lemma](https://github.com/shencebebetterme/lean-wallet-calls/blob/c3071bcc39471a8faed146315b0601436099ef97/Wallet/Viem.lean#L60) · [`method-not-found.json`](https://github.com/shencebebetterme/lean-wallet-calls/blob/c3071bcc39471a8faed146315b0601436099ef97/examples/viem/method-not-found.json)

- **Checked premise** (`executed`) The control substitutes -32601 only for the initial wallet response, then Viem submits serial transactions to Anvil. Execution checks require opt-in and a non-atomic request and compare the send plan, hashes, frames, receipts and SDK reports.
- **Result** (`certified`) Matching requests to mined transactions identifies committed slots from successful receipts, and a case split on the two errors determines policy. This fallback is allowed, with mixed status 600, slots 0 and 2 successful and no native batch confirmation.
- **Scope** Coverage is limited to two specified error responses and complete serial submissions. It trusts the local contract, tracer and stable chain and gives no retry guarantee for other SDK versions or errors.

### viem-blocked

[`Wallet.Evm.FallbackRun.evidence`](https://github.com/shencebebetterme/lean-wallet-calls/blob/c3071bcc39471a8faed146315b0601436099ef97/Wallet/Retry.lean#L71) · [Check or supporting lemma](https://github.com/shencebebetterme/lean-wallet-calls/blob/c3071bcc39471a8faed146315b0601436099ef97/Wallet/Viem.lean#L153) · [`anvil.json`](https://github.com/shencebebetterme/lean-wallet-calls/blob/c3071bcc39471a8faed146315b0601436099ef97/examples/viem/anvil.json)

- **Checked premise** (`executed`) After Anvil directly returned -32602, Viem still sent serial transactions. The premise requires matching execution, checking the non-atomic request, opt-in, send order, hashes, frames, receipts and SDK reports independently of retry policy.
- **Result** (`certified`) Invalid parameters fail the unavailable-method condition, so policy rejects this retry. Independent receipt matching still establishes commits at slots 0 and 2, a revert at slot 1, mixed status 600 and no native batch confirmation.
- **Scope** A policy rejection cannot prevent or undo a recorded retry. This proof covers two specified errors and complete local serial execution, trusting the contract, tracer and stable chain.

### wallet-delivery

[`Wallet.Delivery.sound`](https://github.com/shencebebetterme/lean-wallet-calls/blob/c3071bcc39471a8faed146315b0601436099ef97/Wallet/DeliveryProof.lean#L277) · [Check or supporting lemma](https://github.com/shencebebetterme/lean-wallet-calls/blob/c3071bcc39471a8faed146315b0601436099ef97/Wallet/Delivery.lean#L193) · [`reincluded.json`](https://github.com/shencebebetterme/lean-wallet-calls/blob/c3071bcc39471a8faed146315b0601436099ef97/examples/delivery/reincluded.json)

- **Checked premise** (`DeliveryReplay.checked`) The Anvil replay checks transaction positions, nonces, request inputs, successful receipts and counter updates on both branches. Rollback must match the anchor, Viem refreshes must match paired transactions and both receipt depths must meet the threshold.
- **Result** (`DeliveryReplay.result`) Matching each refresh by request position gives the cached depth error for delayed reinclusion. Induction over blocks and reversal of old calls prove agreement with replay at every adopted prefix and yield the final nonce, total and per-item counts.
- **Scope** The caller supplies the adopted branch, complete RPC observations and contract identity. The proof assumes one sender, deterministic transactions at zero gas price and counters without overflow, leaving finality and payment outside its scope.

## lean-erc7683

[`Intents.checked_prefixes`](https://github.com/shencebebetterme/lean-erc7683/blob/f7f2d0ba7ae826062a64639b9a6acc5629692547/Intents/Evidence.lean#L34) · [Check or supporting lemma](https://github.com/shencebebetterme/lean-erc7683/blob/f7f2d0ba7ae826062a64639b9a6acc5629692547/Intents/Check.lean#L29) · [`filled.json`](https://github.com/shencebebetterme/lean-erc7683/blob/f7f2d0ba7ae826062a64639b9a6acc5629692547/examples/filled.json)

- **Checked premise** (`ConcreteIntent.accepted`) For one local EVM order, the checker compares the resolver request, response and assumption acknowledgments against the prescribed ABI encoding. The event sequence must reach closure from a funded state under the delivery, payment and refund rules.
- **Result** (`ConcreteIntent.every_prefix`) Splitting the closed run and tracking each step proves that locked funds, payments and refunds sum to the cap at every prefix. Phase counts bound fills, payments and refunds to one each, and delivered units equal fill count times order size.
- **Scope** The model trusts decoding, funding, timestamps, allowances and cross-chain events. Checking acknowledgments cannot establish those facts, and the proof covers only the chosen settlement rules.

### intent-batch

[`Intents.Batch.sound`](https://github.com/shencebebetterme/lean-erc7683/blob/f7f2d0ba7ae826062a64639b9a6acc5629692547/Intents/Batch.lean#L646) · [Check or supporting lemma](https://github.com/shencebebetterme/lean-erc7683/blob/f7f2d0ba7ae826062a64639b9a6acc5629692547/Intents/Batch.lean#L191) · [`interleaved.json`](https://github.com/shencebebetterme/lean-erc7683/blob/f7f2d0ba7ae826062a64639b9a6acc5629692547/examples/batch/interleaved.json)

- **Checked premise** (`BatchReplay.checked`) Local EVM records require unique order keys by source chain, pool and ID, prefunding, calls ordered per chain and individual closure. Payments cite earlier fills for the same key, pools cannot receive transfers and each post-disbursement balance plus cumulative outflows must equal opening funds.
- **Result** (`BatchReplay.result`) One fill and payment per order and unique sites per chain imply that each delivery receipt is claimed once. Summing individual balances by pool at every prefix and checking them against transfers and balance readings gives the exact outstanding reserve.
- **Scope** The proof trusts complete records, local call ordinals and log pairing, balance readings and exact token transfers. Pool isolation is a model rule, and duplicate claims across independent windows remain possible.

## lean-agent-payments

[`Payments.Checkout.report_safe`](https://github.com/shencebebetterme/lean-agent-payments/blob/d0be7ae8690969621a36015470974f78eb755cb9/Payments/CheckoutEvidence.lean#L196) · [Check or supporting lemma](https://github.com/shencebebetterme/lean-agent-payments/blob/d0be7ae8690969621a36015470974f78eb755cb9/Payments/CheckoutSafety.lean#L69) · [`checkout.json`](https://github.com/shencebebetterme/lean-agent-payments/blob/d0be7ae8690969621a36015470974f78eb755cb9/examples/checkout.json) · [`checkout.sdk.json`](https://github.com/shencebebetterme/lean-agent-payments/blob/d0be7ae8690969621a36015470974f78eb755cb9/examples/checkout.sdk.json)

- **Checked premise** (`ConcreteCheckout.agrees`) The agrees proof matches the full policy replay to recorded AP2 decisions, x402 SDK results and HTTP exchanges actually visited. Opening spend and use count are separately checked against the limits.
- **Result** (`ConcreteCheckout.accounted`) Induction over submissions bounds usage at every step, ties the increase in uses to reservation count and excludes repeated network and transaction pairs in permits. Each permit also needs a bound quote, authorization and a settlement response for the exact amount.
- **Scope** One principal follows one policy serially, with atomic, durable reservation updates. Quotes, host records and simulated service responses are trusted, and actual settlement and delivery remain external.

### settlement-retry

[`Payments.Settlement.sound`](https://github.com/shencebebetterme/lean-agent-payments/blob/d0be7ae8690969621a36015470974f78eb755cb9/Payments/SettlementSafety.lean#L320) · [Check or supporting lemma](https://github.com/shencebebetterme/lean-agent-payments/blob/d0be7ae8690969621a36015470974f78eb755cb9/Payments/Settlement.lean#L110) · [`settlement-retry.json`](https://github.com/shencebebetterme/lean-agent-payments/blob/d0be7ae8690969621a36015470974f78eb755cb9/examples/settlement-retry.json)

- **Checked premise** (`SettlementReplay.checked`) Check opening spend and use count, then predict each step from the model state, request index and exit code. Compare usage, holds, debits and receipts with all nine SQLite snapshots.
- **Result** (`SettlementReplay.insured`) Induction establishes authorized holds and retention of earlier entries, so matching either payment key or business request ID identifies the same debit across snapshots. Usage splits into opening spend, confirmed and unconfirmed debits, and uncharged holds.
- **Scope** The model assumes idempotent billing and trusts one principal’s complete serial history, exit codes, quotes and external verification. Hidden writes, actual settlement and eventual recovery remain outside scope.

## lean-erc-vaults

[`Vault.Accrual.Abi.treasury_balance`](https://github.com/shencebebetterme/lean-erc-vaults/blob/7e46af4df9fb794a7af451ad9e8e66d4a4c6c432/Vault/Accrual/Abi.lean#L96) · [Check or supporting lemma](https://github.com/shencebebetterme/lean-erc-vaults/blob/7e46af4df9fb794a7af451ad9e8e66d4a4c6c432/Vault/Accrual/Abi.lean#L71) · [`accrual.json`](https://github.com/shencebebetterme/lean-erc-vaults/blob/7e46af4df9fb794a7af451ad9e8e66d4a4c6c432/examples/accrual.json) · [`accrual.evm.json`](https://github.com/shencebebetterme/lean-erc-vaults/blob/7e46af4df9fb794a7af451ad9e8e66d4a4c6c432/examples/accrual.evm.json)

- **Checked premise** (`ConcreteVault.Accrual.recorded`) For eight EVM checkpoints, the right conjunct of recorded checks calls, returns or reverts and ordered logs, while agrees checks readings including balances. This reconciliation does not use the deposit equality.
- **Result** (`ConcreteVault.Accrual.reconciled`) At each checkpoint, underlying tokens transferred from the vault to the fee recipient equal the increase in both fees combined. Induction gives the total, with 806 in management fees plus 214 in performance fees matching the final observed balance of 1020.
- **Scope** Trust deployment identity, ABI decoding, readings, the clock and losses, with fixed share supply after deposit and no outside transfers. The local contract sets the fee policy and ERC-4626 supplies the interface.

### custody

[`Vault.Custody.every_prefix`](https://github.com/shencebebetterme/lean-erc-vaults/blob/7e46af4df9fb794a7af451ad9e8e66d4a4c6c432/Vault/Custody/History.lean#L120) · [Check or supporting lemma](https://github.com/shencebebetterme/lean-erc-vaults/blob/7e46af4df9fb794a7af451ad9e8e66d4a4c6c432/Vault/Custody/Abi.lean#L109) · [`custody.evm.json`](https://github.com/shencebebetterme/lean-erc-vaults/blob/7e46af4df9fb794a7af451ad9e8e66d4a4c6c432/examples/custody.evm.json)

- **Checked premise** (`ConcreteVault.Custody.checked`) Starting from checked opening readings, replay 21 steps and compare calls, returns or reverts, logs and post-call readings. Check action bounds, including that fills and cancellations together never exceed the pending amount at a callback.
- **Result** (`ConcreteVault.Custody.result`) Matching log aggregation to ledger updates establishes conservation of each token supply by induction over all prefixes including the initial state. Refunds cannot exceed cancellations and paid shares cannot exceed twice the filled assets.
- **Scope** Trust the local deployment, authorized callbacks and complete readings. The profile covers one depositor, request ID zero, prefunded shares and two shares per asset, with bytecode correctness outside scope.

## lean-eth-requests

[`Prague.Electra.payload_sound`](https://github.com/shencebebetterme/lean-eth-requests/blob/55da2831869fc86c88d838c9ef527ea38a32caf7/Prague/Evidence.lean#L33) · [Check or supporting lemma](https://github.com/shencebebetterme/lean-eth-requests/blob/55da2831869fc86c88d838c9ef527ea38a32caf7/Prague/Diagnostics.lean#L95) · [`evm-electra.json`](https://github.com/shencebebetterme/lean-eth-requests/blob/55da2831869fc86c88d838c9ef527ea38a32caf7/examples/evm-electra.json)

- **Checked premise** (`accepted`) The diagnose function checks nonempty group bodies and strictly increasing type tags, then checks Electra record widths and count limits. The three recorded groups occupy 193, 77 and 117 bytes including tags.
- **Result** (`certified`) Inverting fixed-width decoding and group assembly yields a unique payload within the limits that reproduces the input byte for byte. Tags are distinct and filtering empty groups leaves the commitment input unchanged.
- **Scope** Trust JSON and hex decoding. The commitment equation takes an abstract digest function and does not check an actual header or block validity.

### encode

[`Prague.Electra.Production.encode_sound`](https://github.com/shencebebetterme/lean-eth-requests/blob/55da2831869fc86c88d838c9ef527ea38a32caf7/Prague/Production.lean#L17) · [Check or supporting lemma](https://github.com/shencebebetterme/lean-eth-requests/blob/55da2831869fc86c88d838c9ef527ea38a32caf7/Prague/Electra.lean#L204) · [`evm-encode.json`](https://github.com/shencebebetterme/lean-eth-requests/blob/55da2831869fc86c88d838c9ef527ea38a32caf7/examples/evm-encode.json) · [`evm-encode.observed.json`](https://github.com/shencebebetterme/lean-eth-requests/blob/55da2831869fc86c88d838c9ef527ea38a32caf7/examples/evm-encode.observed.json)

- **Checked premise** (`accepted`) The payload contains one deposit, one withdrawal and two consolidations. The encoder checks all three count limits and the certificate directly compares its bytes with the Lodestar recording.
- **Result** (`certified`) The decoder characterization shows that the recorded bytes recover the supplied payload, and uniqueness rules out every other payload within the limits. Byte equality itself is checked in the premise.
- **Scope** Lodestar decodes the same EVM and EELS bytes, then re-encodes and compares them with the original bytes. This round trip provides a check independent of Lean, with a shared capture source for inputs and outputs.

### produce

[`Prague.Electra.Production.produce_sound`](https://github.com/shencebebetterme/lean-eth-requests/blob/55da2831869fc86c88d838c9ef527ea38a32caf7/Prague/Production.lean#L93) · [Check or supporting lemma](https://github.com/shencebebetterme/lean-eth-requests/blob/55da2831869fc86c88d838c9ef527ea38a32caf7/Prague/Production.lean#L49) · [`evm-produce.json`](https://github.com/shencebebetterme/lean-eth-requests/blob/55da2831869fc86c88d838c9ef527ea38a32caf7/examples/evm-produce.json) · [`evm-produce.observed.json`](https://github.com/shencebebetterme/lean-eth-requests/blob/55da2831869fc86c88d838c9ef527ea38a32caf7/examples/evm-produce.observed.json)

- **Checked premise** (`accepted`) Filter deposit logs by address and first topic, then decode all admitted withdrawal and consolidation calls. The producer output must match EELS deposit extraction, EVM system returns and observed queue tails.
- **Result** (`certified`) Pointwise decoding and list splitting establish deposit order, service counts and decodability of the remaining calls. The emitted requests and tails reconstruct admissions in order, with two of the three recorded consolidations emitted and one retained.
- **Scope** Trust the completeness and order of receipts and logs, caller identities and admission decisions. This check starts after admission and leaves fee eligibility external.

### queues

[`Prague.Electra.Production.queues_sound`](https://github.com/shencebebetterme/lean-eth-requests/blob/55da2831869fc86c88d838c9ef527ea38a32caf7/Prague/Production.lean#L297) · [Check or supporting lemma](https://github.com/shencebebetterme/lean-eth-requests/blob/55da2831869fc86c88d838c9ef527ea38a32caf7/Prague/Production.lean#L161) · [`evm-queues.json`](https://github.com/shencebebetterme/lean-eth-requests/blob/55da2831869fc86c88d838c9ef527ea38a32caf7/examples/evm-queues.json) · [`evm-queues.observed.json`](https://github.com/shencebebetterme/lean-eth-requests/blob/55da2831869fc86c88d838c9ef527ea38a32caf7/examples/evm-queues.observed.json)

- **Checked premise** (`accepted`) Replay three blocks from empty queues and supplied excess values. Exclude system senders from user calls, check value bounds and excess up to 2048, and match per-block reports and final queues to observations.
- **Result** (`certified`) Termination of the integer fee recurrence justifies the price used for quotes and admission. Induction over blocks shows that decoded outputs followed by each final queue recover every admission in order, including duplicates.
- **Scope** Assume complete ordered calls and logs and one system call per queue at each block end. EVM storage authenticity, account balances and gas behavior are outside the proof.

### request-fork

[`Prague.Electra.Fork.sound`](https://github.com/shencebebetterme/lean-eth-requests/blob/55da2831869fc86c88d838c9ef527ea38a32caf7/Prague/Fork.lean#L357) · [Check or supporting lemma](https://github.com/shencebebetterme/lean-eth-requests/blob/55da2831869fc86c88d838c9ef527ea38a32caf7/Prague/Fork.lean#L134) · [`fork.json`](https://github.com/shencebebetterme/lean-eth-requests/blob/55da2831869fc86c88d838c9ef527ea38a32caf7/examples/fork.json)

- **Checked premise** (`ForkReplay.checked`) Start from an empty queue and derive origins from block labels and ordered admissions. Check nonempty branches, unique labels, parents, returned and live rows with origins, queue pointers and restoration of the last common snapshot.
- **Result** (`ForkReplay.result`) Induction shows every prefix of either history matches a rebuild. Emitted rows followed by live rows account for each origin once in order, and disjoint branch labels exclude abandoned origins from the replacement history.
- **Scope** Trust branch choice, block identities, complete ordered admission logs and snapshots, with one system call at each block end. The sample uses local identifiers and does not establish consensus.

## lean-crypto-tactics

[`CryptoAutomation.Shuffle.check_iff`](https://github.com/shencebebetterme/lean-crypto-tactics/blob/62fcb78a0751371bc6312fa494864990cc8db1a9/CryptoAutomation/Shuffle.lean#L22) · [Check or supporting lemma](https://github.com/shencebebetterme/lean-crypto-tactics/blob/62fcb78a0751371bc6312fa494864990cc8db1a9/CryptoAutomation/Shuffle.lean#L15) · [`halves.ll`](https://github.com/shencebebetterme/lean-crypto-tactics/blob/62fcb78a0751371bc6312fa494864990cc8db1a9/examples/shuffle/halves.ll)

- **Checked premise** (`Recorded.verdict`) The script extracts the mask from a single shufflevector emitted by Clang. Lean checks that the mask has exactly 16 entries and that entry i equals i XOR 8.
- **Result** (`Recorded.exchange`) The xor_half lemma identifies this operation with adding 8 to the first eight indices and subtracting 8 from the rest. Applying any value function to the indices proves that the shuffle exchanges halves for any element type.
- **Scope** The proof covers the extracted mask. Parsing LLVM text, compilation and machine code execution require separate checks.

### pixels

[`CryptoAutomation.Pixels.sound`](https://github.com/shencebebetterme/lean-crypto-tactics/blob/62fcb78a0751371bc6312fa494864990cc8db1a9/CryptoAutomation/Pixels.lean#L192) · [Check or supporting lemma](https://github.com/shencebebetterme/lean-crypto-tactics/blob/62fcb78a0751371bc6312fa494864990cc8db1a9/CryptoAutomation/Pixels.lean#L169) · [`top.json`](https://github.com/shencebebetterme/lean-crypto-tactics/blob/62fcb78a0751371bc6312fa494864990cc8db1a9/examples/pixels/top.json)

- **Checked premise** (`PixelReplay.checked`) The checker tests packing and unpacking separately on all 64 coordinates of a 4×4 RGBA tile and checks the bytes observed on the CPU. Unpacking uses independently interleaved reference rows, while the round trip uses the actual packed output.
- **Result** (`PixelReplay.result`) The run_map lemma shows that assigning values before or after the shuffle gives the same result. Both directions therefore respect the layout and invert each other for any pixel values, and the interpreter reproduces all three recorded outputs.
- **Scope** The proof trusts LLVM extraction and CPU capture and assumes four valid, distinct output addresses. Compilation and machine code execution are outside its scope.

## lean-ml-dsa-codec

[`MlDsa.Rust.canonical`](https://github.com/shencebebetterme/lean-ml-dsa-codec/blob/5ba819704375f8e404eeeda48ab3a66efc5f546d/MlDsa/Rust.lean#L146) · [Check or supporting lemma](https://github.com/shencebebetterme/lean-ml-dsa-codec/blob/5ba819704375f8e404eeeda48ab3a66efc5f546d/MlDsa/Rust.lean#L96) · [`signature44.txt`](https://github.com/shencebebetterme/lean-ml-dsa-codec/blob/5ba819704375f8e404eeeda48ab3a66efc5f546d/examples/signature44.txt)

- **Checked premise** (`Recorded.verdict`) The certificate fixes level 44 and all 2,420 bytes of the public record. Lean directly checks that the Rust decoder model parses the three fields and that the response passes its range check.
- **Result** (`Recorded.result`) Successful decoding supplies the fields, and decode_exact relates them to the format specification. The specification’s exactness property and encode_exact then show that re-encoding those fields recovers every original byte.
- **Scope** The case number is only a label. This format round trip relies on hex parsing and the correspondence between the Rust implementation and its Lean model.

### public-transfer

[`MlDsa.Transfer.sound`](https://github.com/shencebebetterme/lean-ml-dsa-codec/blob/5ba819704375f8e404eeeda48ab3a66efc5f546d/MlDsa/Transfer.lean#L279) · [Check or supporting lemma](https://github.com/shencebebetterme/lean-ml-dsa-codec/blob/5ba819704375f8e404eeeda48ab3a66efc5f546d/MlDsa/Transfer.lean#L124) · [`ordered.json`](https://github.com/shencebebetterme/lean-ml-dsa-codec/blob/5ba819704375f8e404eeeda48ab3a66efc5f546d/examples/transfer/ordered.json)

- **Checked premise** (`TransferReplay.checked`) The checker compares three public records in order with 22 fragments read from SQLite after a CSV import. It checks unique source labels, nonempty groups and fragments, matching labels, contiguous offsets, and each group’s total length and combined little-endian integer.
- **Result** (`TransferReplay.result`) The contents_iff lemma shows that matching both length and integer recovers every byte, including trailing zeros. Induction over fragments and rows recovers the original labels, contents and order and proves each offset equals the number of preceding bytes in its group.
- **Scope** The proof trusts the source records, CSV and SQLite capture, and byte conversion. It compares the two supplied datasets and treats payloads as opaque bytes.

## lean-ml-kem-ntt

[`MlKem.Object.PackingReplay.both_encoders`](https://github.com/shencebebetterme/lean-ml-kem-ntt/blob/738b058da222fd13c5f7d97b96f6639873cb8931/MlKem/Object/PackingReplay.lean#L18) · [Check or supporting lemma](https://github.com/shencebebetterme/lean-ml-kem-ntt/blob/738b058da222fd13c5f7d97b96f6639873cb8931/MlKem/Object/PackingReplay.lean#L9) · [`encoding2.json`](https://github.com/shencebebetterme/lean-ml-kem-ntt/blob/738b058da222fd13c5f7d97b96f6639873cb8931/examples/encoding2.json)

- **Checked premise** (`Recorded.encoded`) The capture script obtains two rows from the Lean model and the public output from RustCrypto separately. The certificate directly checks that packing 256 values per row according to the specification and appending the 32-byte suffix yields all 800 recorded bytes.
- **Result** (`Recorded.result`) For two to four rows, the scalar encoder model meets the per-row byte specification and the SSE2 model agrees with it on the same memory. Substituting the checked byte equality shows that both produce this record for any padding bytes.
- **Scope** The case number is only a label. The result starts from the supplied rows and suffix and trusts input capture, code extraction and correspondence with actual execution.

### vectored

[`MlKem.Vectored.sound`](https://github.com/shencebebetterme/lean-ml-kem-ntt/blob/738b058da222fd13c5f7d97b96f6639873cb8931/MlKem/Vectored.lean#L211) · [Check or supporting lemma](https://github.com/shencebebetterme/lean-ml-kem-ntt/blob/738b058da222fd13c5f7d97b96f6639873cb8931/MlKem/Vectored.lean#L84) · [`body.json`](https://github.com/shencebebetterme/lean-ml-kem-ntt/blob/738b058da222fd13c5f7d97b96f6639873cb8931/examples/vectored/body.json)

- **Checked premise** (`VectoredReplay.checked`) The checker prefixes the 800-byte payload with a two-byte big-endian length and checks each write’s offset, vectors and return count. An independent file read must match the bytes written, and each read must respect the remaining file length, buffer capacity and unused-space marker.
- **Result** (`VectoredReplay.result`) Induction over call prefixes places each transferred byte at its position in the original frame. The file and readback therefore equal the full frame, and parsing recovers the payload while preserving any subsequent bytes.
- **Scope** The proof trusts Linux call records and byte parsing. It covers successful sequential operations on one regular file, and the unused-space marker establishes only the final byte value.

## lean-weight-sync

[`WeightSync.sound`](https://github.com/shencebebetterme/lean-weight-sync/blob/1bcc569654850e805458f6e7bcb3c18fe351507b/WeightSync.lean#L80) · [Check or supporting lemma](https://github.com/shencebebetterme/lean-weight-sync/blob/1bcc569654850e805458f6e7bcb3c18fe351507b/WeightSync.lean#L72) · [`baseline.json`](https://github.com/shencebebetterme/lean-weight-sync/blob/1bcc569654850e805458f6e7bcb3c18fe351507b/examples/baseline.json)

- **Checked premise** (`Replay.checked`) Check one release with 64 BF16 words against both local fused buffers and the recorded interval of sampling.
- **Result** (`Replay.result`) Partition the rows by rank and offset to establish unique ownership and exact source reconstruction. Contiguous intervals assign each recorded token position to one release.
- **Scope** CPU workers and a bounded fused projection. Trust the captured trainer words, rank order and forward observations. No guarantee about unobserved layers or GPU execution.

### weight-sync

[`WeightSync.sound`](https://github.com/shencebebetterme/lean-weight-sync/blob/1bcc569654850e805458f6e7bcb3c18fe351507b/WeightSync.lean#L80) · [Check or supporting lemma](https://github.com/shencebebetterme/lean-weight-sync/blob/1bcc569654850e805458f6e7bcb3c18fe351507b/WeightSync.lean#L72) · [`good.json`](https://github.com/shencebebetterme/lean-weight-sync/blob/1bcc569654850e805458f6e7bcb3c18fe351507b/examples/good.json)

- **Checked premise** (`Replay.checked`) Check the two releases, rank acknowledgements, local gate and up slices, and sampling intervals. The probes cover only the supplied inputs.
- **Result** (`Replay.result`) Partition the rows by rank and offset to establish unique ownership and exact source reconstruction. Contiguous intervals assign each recorded token position to one release.
- **Scope** CPU workers and a bounded fused projection. Trust the captured trainer words, rank order and forward observations. No guarantee about unobserved layers or GPU execution.

## lean-iceberg

[`Iceberg.sound`](https://github.com/shencebebetterme/lean-iceberg/blob/8b7da2bc31a2e26d07a694e6f38279d18d8f305c/Iceberg.lean#L203) · [Check or supporting lemma](https://github.com/shencebebetterme/lean-iceberg/blob/8b7da2bc31a2e26d07a694e6f38279d18d8f305c/Iceberg.lean#L186) · [`baseline.json`](https://github.com/shencebebetterme/lean-iceberg/blob/8b7da2bc31a2e26d07a694e6f38279d18d8f305c/examples/baseline.json)

- **Checked premise** (`Replay.checked`) Check the file sequence numbers, later position delete, scan plan, complete output and ordered page in snapshot 303.
- **Result** (`Replay.result`) The scan must match both the attached task plan and the snapshot rule up to permutation, including multiplicity. The page is an exact prefix after sorting by physical identity.
- **Scope** One snapshot and a fixed predicate. Trust the manifest and Parquet readers, including the original row positions. Equality deletes and concurrent commits are outside the proof.

### iceberg

[`Iceberg.sound`](https://github.com/shencebebetterme/lean-iceberg/blob/8b7da2bc31a2e26d07a694e6f38279d18d8f305c/Iceberg.lean#L203) · [Check or supporting lemma](https://github.com/shencebebetterme/lean-iceberg/blob/8b7da2bc31a2e26d07a694e6f38279d18d8f305c/Iceberg.lean#L186) · [`good.json`](https://github.com/shencebebetterme/lean-iceberg/blob/8b7da2bc31a2e26d07a694e6f38279d18d8f305c/examples/good.json)

- **Checked premise** (`Replay.checked`) In snapshot 202 a data file and a position delete share a sequence number. Check the loaded mask, full scan and two-row page against the independent inventory and DuckDB observations.
- **Result** (`Replay.result`) The scan must match both the attached task plan and the snapshot rule up to permutation, including multiplicity. The page is an exact prefix after sorting by physical identity.
- **Scope** One snapshot and a fixed predicate. Trust the manifest and Parquet readers, including the original row positions. Equality deletes and concurrent commits are outside the proof.

## lean-stablecoin-ledger

[`StablecoinLedger.sound`](https://github.com/shencebebetterme/lean-stablecoin-ledger/blob/2bdce568e025b35701201ef26a9be06e42b82b1c/StablecoinLedger.lean#L163) · [Check or supporting lemma](https://github.com/shencebebetterme/lean-stablecoin-ledger/blob/2bdce568e025b35701201ef26a9be06e42b82b1c/StablecoinLedger.lean#L55) · [`baseline.json`](https://github.com/shencebebetterme/lean-stablecoin-ledger/blob/2bdce568e025b35701201ef26a9be06e42b82b1c/examples/baseline.json)

- **Checked premise** (`Replay.checked`) With one confirmation, check the two qualified transfers, one atomic batch and the two posted balances. The notification list can be empty.
- **Result** (`Replay.result`) Check that repeated block hashes retain the same contents. Induct over cuts, carrying the prior qualified rows and cumulative journal. Removing old entries and adding new ones preserves the selected net for any log and order, so a removed log contributes zero.
- **Scope** A local test token and SQLite journal. The supplied canonical history, account registry and recordings are trusted. This check does not establish chain finality or bank settlement.

### stablecoin-ledger

[`StablecoinLedger.sound`](https://github.com/shencebebetterme/lean-stablecoin-ledger/blob/2bdce568e025b35701201ef26a9be06e42b82b1c/StablecoinLedger.lean#L163) · [Check or supporting lemma](https://github.com/shencebebetterme/lean-stablecoin-ledger/blob/2bdce568e025b35701201ef26a9be06e42b82b1c/StablecoinLedger.lean#L55) · [`good.json`](https://github.com/shencebebetterme/lean-stablecoin-ledger/blob/2bdce568e025b35701201ef26a9be06e42b82b1c/examples/good.json)

- **Checked premise** (`Replay.checked`) Check five successive cuts of a two-confirmation history with replayed notifications, replacement blocks and a partial refund. Compare each committed SQLite batch with the change to the qualified set.
- **Result** (`Replay.result`) Check that repeated block hashes retain the same contents. Induct over cuts, carrying the prior qualified rows and cumulative journal. Removing old entries and adding new ones preserves the selected net for any log and order, so a removed log contributes zero.
- **Scope** A local test token and SQLite journal. The supplied canonical history, account registry and recordings are trusted. This check does not establish chain finality or bank settlement.

## lean-kv-cache

[`KVCache.sound`](https://github.com/shencebebetterme/lean-kv-cache/blob/39d346822e029fb05160fdc11a0cf902d68f9551/KVCache/Replay.lean#L52) · [Check or supporting lemma](https://github.com/shencebebetterme/lean-kv-cache/blob/39d346822e029fb05160fdc11a0cf902d68f9551/KVCache/Replay.lean#L19) · [`baseline.json`](https://github.com/shencebebetterme/lean-kv-cache/blob/39d346822e029fb05160fdc11a0cf902d68f9551/examples/baseline.json)

- **Checked premise** (`Replay.checked`) Check version 7 across a fork, two frees and a subsequent prefix hit. Inspect the physical reads, writes and leases of all three runs.
- **Result** (`Replay.result`) Check the declared projection shapes and words against each observed forward pass, and replay each prefix to establish legality at every event. Tracing a reused page back to its writer gives the same release, adapter and prefix. The first run after loading cannot reuse an old prefix.
- **Scope** A recorded CPU cache under a version isolation policy. Trust the block observations and version assignments. Output quality and unobserved device memory accesses are external.

### kv-cache

[`KVCache.sound`](https://github.com/shencebebetterme/lean-kv-cache/blob/39d346822e029fb05160fdc11a0cf902d68f9551/KVCache/Replay.lean#L52) · [Check or supporting lemma](https://github.com/shencebebetterme/lean-kv-cache/blob/39d346822e029fb05160fdc11a0cf902d68f9551/KVCache/Replay.lean#L19) · [`good.json`](https://github.com/shencebebetterme/lean-kv-cache/blob/39d346822e029fb05160fdc11a0cf902d68f9551/examples/good.json)

- **Checked premise** (`Replay.checked`) Follow the reset and the switch from version 7 to 8. Check that the three runs use the active adapter and release with a compatible page history.
- **Result** (`Replay.result`) Check the declared projection shapes and words against each observed forward pass, and replay each prefix to establish legality at every event. Tracing a reused page back to its writer gives the same release, adapter and prefix. The first run after loading cannot reuse an old prefix.
- **Scope** A recorded CPU cache under a version isolation policy. Trust the block observations and version assignments. Output quality and unobserved device memory accesses are external.

## lean-tensor-layout

[`TensorLayout.sound`](https://github.com/shencebebetterme/lean-tensor-layout/blob/63251338b9d0fa69a773517a5e3f7480ca70e58d/TensorLayout.lean#L7) · [Check or supporting lemma](https://github.com/shencebebetterme/lean-tensor-layout/blob/63251338b9d0fa69a773517a5e3f7480ca70e58d/TensorLayout/Audit.lean#L66) · [`baseline.json`](https://github.com/shencebebetterme/lean-tensor-layout/blob/63251338b9d0fa69a773517a5e3f7480ca70e58d/examples/baseline.json)

- **Checked premise** (`Replay.checked`) For two 128 by 64 matrices, check every observed scale address and byte under a whole-tile row extent.
- **Result** (`Replay.result`) Invert a physical slot to obtain a covered logical coordinate. Substituting its forward address proves that every in-range slot contains the required byte and owner, including padding.
- **Scope** The host layout and the recorded scale values. Trust the selected operand and shape. No GPU kernel, numerical error bound or general claim of a defect in either library.

### tensor-layout

[`TensorLayout.sound`](https://github.com/shencebebetterme/lean-tensor-layout/blob/63251338b9d0fa69a773517a5e3f7480ca70e58d/TensorLayout.lean#L7) · [Check or supporting lemma](https://github.com/shencebebetterme/lean-tensor-layout/blob/63251338b9d0fa69a773517a5e3f7480ca70e58d/TensorLayout/Audit.lean#L66) · [`good.json`](https://github.com/shencebebetterme/lean-tensor-layout/blob/63251338b9d0fa69a773517a5e3f7480ca70e58d/examples/good.json)

- **Checked premise** (`Replay.checked`) For two 96 by 64 matrices, compare 768 scale groups and the padding at a physical length of 1,024 bytes.
- **Result** (`Replay.result`) Invert a physical slot to obtain a covered logical coordinate. Substituting its forward address proves that every in-range slot contains the required byte and owner, including padding.
- **Scope** The host layout and the recorded scale values. Trust the selected operand and shape. No GPU kernel, numerical error bound or general claim of a defect in either library.

## lean-ai-metering

[`AIMetering.sound`](https://github.com/shencebebetterme/lean-ai-metering/blob/dff0571be71dc0d352cfb8c7a926c517c71f2615/AIMetering.lean#L117) · [Check or supporting lemma](https://github.com/shencebebetterme/lean-ai-metering/blob/dff0571be71dc0d352cfb8c7a926c517c71f2615/AIMetering/Model.lean#L164) · [`baseline.json`](https://github.com/shencebebetterme/lean-ai-metering/blob/dff0571be71dc0d352cfb8c7a926c517c71f2615/examples/baseline.json)

- **Checked premise** (`Replay.checked`) Check one delivered attempt under the recorded provider and retail tariffs. Provider cost and customer debit are separately priced in integer nanoUSD.
- **Result** (`Replay.result`) Unique attempt identifiers and equality of charge multiplicities imply one expense per physical attempt and one customer debit exactly for each delivered logical request. This also gives the two totals.
- **Scope** Local streaming responses and a fixed tariff. Trust provider usage and the request registry. Absent observations cannot establish a zero cost. No live customer billing.

### ai-metering

[`AIMetering.sound`](https://github.com/shencebebetterme/lean-ai-metering/blob/dff0571be71dc0d352cfb8c7a926c517c71f2615/AIMetering.lean#L117) · [Check or supporting lemma](https://github.com/shencebebetterme/lean-ai-metering/blob/dff0571be71dc0d352cfb8c7a926c517c71f2615/AIMetering/Model.lean#L164) · [`good.json`](https://github.com/shencebebetterme/lean-ai-metering/blob/dff0571be71dc0d352cfb8c7a926c517c71f2615/examples/good.json)

- **Checked premise** (`Replay.checked`) Review three attempts, including an interrupted stream without a final usage event. Check the provider statement, retry linkage and tenant debits. An absent provider row would leave the attempt open.
- **Result** (`Replay.result`) Unique attempt identifiers and equality of charge multiplicities imply one expense per physical attempt and one customer debit exactly for each delivered logical request. This also gives the two totals.
- **Scope** Local streaming responses and a fixed tariff. Trust provider usage and the request registry. Absent observations cannot establish a zero cost. No live customer billing.

## lean-nccl-trace

[`NCCLTrace.sound`](https://github.com/shencebebetterme/lean-nccl-trace/blob/36139c6dce4747c8015063c5dee66378bed0d176/NCCLTrace.lean#L100) · [Check or supporting lemma](https://github.com/shencebebetterme/lean-nccl-trace/blob/36139c6dce4747c8015063c5dee66378bed0d176/NCCLTrace.lean#L92) · [`baseline.json`](https://github.com/shencebebetterme/lean-nccl-trace/blob/36139c6dce4747c8015063c5dee66378bed0d176/examples/baseline.json)

- **Checked premise** (`Replay.checked`) Match one two-member collective to its two buckets, including the parameter and offset at each slot and the measured input and reduced words.
- **Result** (`Replay.result`) For any recorded coordinate, matching slots and complete group membership turn the wire sum into a sum over the named parameter. Multiplying the result by the member count recovers that sum on the exact grid.
- **Scope** The captured CPU Gloo operations and parameter metadata. Trace collection and parameter identity are assumed. GPU execution, progress and NCCL internals are outside the claim.

### nccl-trace

[`NCCLTrace.sound`](https://github.com/shencebebetterme/lean-nccl-trace/blob/36139c6dce4747c8015063c5dee66378bed0d176/NCCLTrace.lean#L100) · [Check or supporting lemma](https://github.com/shencebebetterme/lean-nccl-trace/blob/36139c6dce4747c8015063c5dee66378bed0d176/NCCLTrace.lean#L92) · [`good.json`](https://github.com/shencebebetterme/lean-nccl-trace/blob/36139c6dce4747c8015063c5dee66378bed0d176/examples/good.json)

- **Checked premise** (`Replay.checked`) Check two groups with overlapping membership. Align buckets by collective key, group incidence, size and ordered parameter slots before checking the reduction.
- **Result** (`Replay.result`) For any recorded coordinate, matching slots and complete group membership turn the wire sum into a sum over the named parameter. Multiplying the result by the member count recovers that sum on the exact grid.
- **Scope** The captured CPU Gloo operations and parameter metadata. Trace collection and parameter identity are assumed. GPU execution, progress and NCCL internals are outside the claim.

## lean-cctp

[`CCTP.sound`](https://github.com/shencebebetterme/lean-cctp/blob/916e4856c402afbc9e358824a4958af91d1acc14/CCTP/Settlement.lean#L145) · [Check or supporting lemma](https://github.com/shencebebetterme/lean-cctp/blob/916e4856c402afbc9e358824a4958af91d1acc14/CCTP/Settlement.lean#L50) · [`baseline.json`](https://github.com/shencebebetterme/lean-cctp/blob/916e4856c402afbc9e358824a4958af91d1acc14/examples/baseline.json)

- **Checked premise** (`Replay.checked`) Check one standard transfer with no collected fee, from the source debit through the local destination token balance and the merchant posting.
- **Result** (`Replay.result`) Uniqueness and permutation establish a unique linked receipt and posting per burn. The exact fee split then implies total debits equal total posted units plus collected fees.
- **Scope** Local EVM contracts with test assets. Trust the chosen domains, event extraction and attestation. This replay does not establish consensus or authenticate public transactions.

### cctp

[`CCTP.sound`](https://github.com/shencebebetterme/lean-cctp/blob/916e4856c402afbc9e358824a4958af91d1acc14/CCTP/Settlement.lean#L145) · [Check or supporting lemma](https://github.com/shencebebetterme/lean-cctp/blob/916e4856c402afbc9e358824a4958af91d1acc14/CCTP/Settlement.lean#L50) · [`good.json`](https://github.com/shencebebetterme/lean-cctp/blob/916e4856c402afbc9e358824a4958af91d1acc14/examples/good.json)

- **Checked premise** (`Replay.checked`) Check two mints with equal net proceeds from distinct burns. Match message bodies, executed fees, finality levels, order IDs, nonces and recorded balance deltas.
- **Result** (`Replay.result`) Uniqueness and permutation establish a unique linked receipt and posting per burn. The exact fee split then implies total debits equal total posted units plus collected fees.
- **Scope** Local EVM contracts with test assets. Trust the chosen domains, event extraction and attestation. This replay does not establish consensus or authenticate public transactions.

## lean-async-nav

[`AsyncNAV.sound`](https://github.com/shencebebetterme/lean-async-nav/blob/b9234b55dcf823b7a6c9b58c59be1c66c8e9e6ba/AsyncNAV.lean#L23) · [Check or supporting lemma](https://github.com/shencebebetterme/lean-async-nav/blob/b9234b55dcf823b7a6c9b58c59be1c66c8e9e6ba/AsyncNAV.lean#L10) · [`baseline.json`](https://github.com/shencebebetterme/lean-async-nav/blob/b9234b55dcf823b7a6c9b58c59be1c66c8e9e6ba/examples/baseline.json)

- **Checked premise** (`Replay.checked`) Follow one subscription and one redemption. Check the initial balances, settlement valuation, requests and the transfers recorded at claim time.
- **Result** (`Replay.result`) The original valuation fixes each rounded allocation. Summing the round equations yields cash, supply and marked asset conservation, with bounds on the rounding residuals.
- **Scope** Local EVM and test tokens. Trust supplied asset valuations, contract identities and recorded movements. This experiment does not price the underlying portfolio or establish solvency.

### async-nav

[`AsyncNAV.sound`](https://github.com/shencebebetterme/lean-async-nav/blob/b9234b55dcf823b7a6c9b58c59be1c66c8e9e6ba/AsyncNAV.lean#L23) · [Check or supporting lemma](https://github.com/shencebebetterme/lean-async-nav/blob/b9234b55dcf823b7a6c9b58c59be1c66c8e9e6ba/AsyncNAV.lean#L10) · [`good.json`](https://github.com/shencebebetterme/lean-async-nav/blob/b9234b55dcf823b7a6c9b58c59be1c66c8e9e6ba/examples/good.json)

- **Checked premise** (`Replay.checked`) Follow two rounds with four subscriptions and four redemptions. Compare the reported epochs against the original strikes, including residual cash and shares.
- **Result** (`Replay.result`) The original valuation fixes each rounded allocation. Summing the round equations yields cash, supply and marked asset conservation, with bounds on the rounding residuals.
- **Scope** Local EVM and test tokens. Trust supplied asset valuations, contract identities and recorded movements. This experiment does not price the underlying portfolio or establish solvency.

## lean-paid-inference

[`PaidInference.sound`](https://github.com/shencebebetterme/lean-paid-inference/blob/b0f3680049bac3fb5923e46874380de56a51efb1/PaidInference.lean#L35) · [Check or supporting lemma](https://github.com/shencebebetterme/lean-paid-inference/blob/b0f3680049bac3fb5923e46874380de56a51efb1/PaidInference.lean#L25) · [`baseline.json`](https://github.com/shencebebetterme/lean-paid-inference/blob/b0f3680049bac3fb5923e46874380de56a51efb1/examples/baseline.json)

- **Checked premise** (`Replay.checked`) Check one payment intent, authorization, settlement, stored execution and streamed result for a fixed-price service.
- **Result** (`Replay.result`) The job and settlement identities connect each completed response to its own stored result. The collected units split between delivered and pending intents, so a valid trace may still have undelivered work.
- **Scope** Local HTTP, EVM test tokens and a CPU inference model. Trust authorization verification, event collection and job identity. No real funds or independent proof of model accuracy.

### paid-inference

[`PaidInference.sound`](https://github.com/shencebebetterme/lean-paid-inference/blob/b0f3680049bac3fb5923e46874380de56a51efb1/PaidInference.lean#L35) · [Check or supporting lemma](https://github.com/shencebebetterme/lean-paid-inference/blob/b0f3680049bac3fb5923e46874380de56a51efb1/PaidInference.lean#L25) · [`good.json`](https://github.com/shencebebetterme/lean-paid-inference/blob/b0f3680049bac3fb5923e46874380de56a51efb1/examples/good.json)

- **Checked premise** (`Replay.checked`) Follow four authorizations across two jobs and a stream interruption. Match each paid job and its recorded result to the response delivered on recovery.
- **Result** (`Replay.result`) The job and settlement identities connect each completed response to its own stored result. The collected units split between delivered and pending intents, so a valid trace may still have undelivered work.
- **Scope** Local HTTP, EVM test tokens and a CPU inference model. Trust authorization verification, event collection and job identity. No real funds or independent proof of model accuracy.

## lean-cdc

[`CDC.sound`](https://github.com/shencebebetterme/lean-cdc/blob/8538ff70c57351a2916b2fbd23fd24515c1a7219/CDC.lean#L297) · [Check or supporting lemma](https://github.com/shencebebetterme/lean-cdc/blob/8538ff70c57351a2916b2fbd23fd24515c1a7219/CDC.lean#L247) · [`baseline.json`](https://github.com/shencebebetterme/lean-cdc/blob/8538ff70c57351a2916b2fbd23fd24515c1a7219/examples/baseline.json)

- **Checked premise** (`Replay.checked`) Compare the initial materialization and three successive commits with the source transactions after the inventory key transform.
- **Result** (`Replay.result`) Induction on deliveries relates the cursor to its source prefix. Fresh commits apply the exact change cost. Redeliveries must preserve the full prior cut and trigger zero writes.
- **Scope** One pgoutput stream with the supplied transaction boundaries, key transform, materialized cuts and writes. Trust decoding and completeness. No guarantee about arbitrary SQL or failover.

### cdc

[`CDC.sound`](https://github.com/shencebebetterme/lean-cdc/blob/8538ff70c57351a2916b2fbd23fd24515c1a7219/CDC.lean#L297) · [Check or supporting lemma](https://github.com/shencebebetterme/lean-cdc/blob/8538ff70c57351a2916b2fbd23fd24515c1a7219/CDC.lean#L247) · [`good.json`](https://github.com/shencebebetterme/lean-cdc/blob/8538ff70c57351a2916b2fbd23fd24515c1a7219/examples/good.json)

- **Checked premise** (`Replay.checked`) After the checkpoint at commit 2, the server redelivers commits 1 and 2 before commit 3. Check every observed cut and the number of triggered writes.
- **Result** (`Replay.result`) Induction on deliveries relates the cursor to its source prefix. Fresh commits apply the exact change cost. Redeliveries must preserve the full prior cut and trigger zero writes.
- **Scope** One pgoutput stream with the supplied transaction boundaries, key transform, materialized cuts and writes. Trust decoding and completeness. No guarantee about arbitrary SQL or failover.

## lean-fix

[`FIX.sound`](https://github.com/shencebebetterme/lean-fix/blob/4db0b71894b0b5b250ddc4a02d80c7a3cf8a259c/FIX.lean#L94) · [Check or supporting lemma](https://github.com/shencebebetterme/lean-fix/blob/4db0b71894b0b5b250ddc4a02d80c7a3cf8a259c/FIX/Model.lean#L186) · [`baseline.json`](https://github.com/shencebebetterme/lean-fix/blob/4db0b71894b0b5b250ddc4a02d80c7a3cf8a259c/examples/baseline.json)

- **Checked premise** (`Replay.checked`) Follow the acknowledgement and a single fill, checking the reported identifiers, quantity and booked gross value after each frame.
- **Result** (`Replay.result`) At every possible cut, replay the accepted prefix to reconstruct the active fills. A resend keeps the prior book and has no new callback. A correction must retire the referenced execution.
- **Scope** Synthetic FIX sessions and a local SQLite book. Trust message parsing, session and callback observations. This profile does not model all order types or an exchange matching engine.

### fix

[`FIX.sound`](https://github.com/shencebebetterme/lean-fix/blob/4db0b71894b0b5b250ddc4a02d80c7a3cf8a259c/FIX.lean#L94) · [Check or supporting lemma](https://github.com/shencebebetterme/lean-fix/blob/4db0b71894b0b5b250ddc4a02d80c7a3cf8a259c/FIX/Model.lean#L186) · [`good.json`](https://github.com/shencebebetterme/lean-fix/blob/4db0b71894b0b5b250ddc4a02d80c7a3cf8a259c/examples/good.json)

- **Checked premise** (`Replay.checked`) Check the correction and replay in a seven-frame session. Compare the expected set of still-active execution IDs with the independently recorded booking callbacks and book.
- **Result** (`Replay.result`) At every possible cut, replay the accepted prefix to reconstruct the active fills. A resend keeps the prior book and has no new callback. A correction must retire the referenced execution.
- **Scope** Synthetic FIX sessions and a local SQLite book. Trust message parsing, session and callback observations. This profile does not model all order types or an exchange matching engine.

## lean-rosbag

[`ROSBag.sound`](https://github.com/shencebebetterme/lean-rosbag/blob/dbb6afc4e5f02b3fae5666961567f9eaf16b8c38/ROSBag/Policy.lean#L55) · [Check or supporting lemma](https://github.com/shencebebetterme/lean-rosbag/blob/dbb6afc4e5f02b3fae5666961567f9eaf16b8c38/ROSBag/Policy.lean#L34) · [`baseline.json`](https://github.com/shencebebetterme/lean-rosbag/blob/dbb6afc4e5f02b3fae5666961567f9eaf16b8c38/examples/baseline.json)

- **Checked premise** (`Replay.checked`) Compare a ROS 2 SQLite recording with its MCAP replay when timestamps are distinct. Check the transport, reported readings and source calibration at each point.
- **Result** (`Replay.result`) Reconstruct the last matching pose in both orders and prove that its ID and timestamp support each reading. Independent packets may move if they leave every required binding unchanged.
- **Scope** Synthetic point and transform messages under an explicit tie policy. Trust CDR decoding, topic identity and logging. Physical calibration and robot control are outside this replay.

### rosbag

[`ROSBag.sound`](https://github.com/shencebebetterme/lean-rosbag/blob/dbb6afc4e5f02b3fae5666961567f9eaf16b8c38/ROSBag/Policy.lean#L55) · [Check or supporting lemma](https://github.com/shencebebetterme/lean-rosbag/blob/dbb6afc4e5f02b3fae5666961567f9eaf16b8c38/ROSBag/Policy.lean#L34) · [`good.json`](https://github.com/shencebebetterme/lean-rosbag/blob/dbb6afc4e5f02b3fae5666961567f9eaf16b8c38/examples/good.json)

- **Checked premise** (`Replay.checked`) Follow a timestamp shared by two sensors through the MCAP conversion. A point must use its most recent applicable transform under the specified tie policy.
- **Result** (`Replay.result`) Reconstruct the last matching pose in both orders and prove that its ID and timestamp support each reading. Independent packets may move if they leave every required binding unchanged.
- **Scope** Synthetic point and transform messages under an explicit tie policy. Trust CDR decoding, topic identity and logging. Physical calibration and robot control are outside this replay.
