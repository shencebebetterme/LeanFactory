# LeanFactory

[中文](README.zh-CN.md) · [Projects](#browse-by-topic) · [Publications](#publications) · [Joint experiments](#joint-experiments) · [Run guide](PROJECTS.md) · [Research (中文)](DIRECTIONS.zh-CN.md) · [Apache-2.0](LICENSE) · [13 industrial cases](examples/industrial.md)

**[Run an acceptance review on your own data](integrations/ACCEPTANCE.md)** · [Weights and KV reuse](integrations/serving/README.md) · [Iceberg upgrades](integrations/iceberg/README.md) · [CCTP settlement](integrations/rpc/README.md)

<!-- begin generated directory -->

**37 Lean 4 libraries** for AI infrastructure, data pipelines, Ethereum and cryptographic implementations. [Replay 90 checks locally](evidence/README.md).

> **Both DataFusion queries scanned 11 rows. One missed row ID 3.**

Select rows before 1970-01-03 (`R`) at 01:00 (`T`) in the same Parquet file. Moving `IS TRUE` between conditions should preserve every `WHERE` match.

| Filter | Groups | Scan | Row IDs |
|---|---|---:|---|
| [`R AND (T IS TRUE)`](https://github.com/shencebebetterme/lean-parquet/blob/596b55335c4d46d859f77007db90dc3d23ab4c27/examples/groups-safe.json) | 1, 3, 5 | 11 | 3, 9, 10, 16 |
| [`(R IS TRUE) AND T`](https://github.com/shencebebetterme/lean-parquet/blob/596b55335c4d46d859f77007db90dc3d23ab4c27/examples/groups-unsafe.json) | 3, 4, 5 | 11 | 9, 10, 16 |

Group 1 spans 23:00 to 02:00 the next day. Checking only the endpoints misses 01:00. The scan node and the full query ran separately, yielding the group IDs and row IDs respectively.

Run from the hub root with Git, Bash, Python 3.11+, a C compiler and [Lean 4.35.0](lean-toolchain). No DataFusion installation is needed.

```sh
python3 factory.py --root ../one-checkout \
  clone lean-parquet --https
python3 factory.py --root ../one-checkout \
  certify lean-parquet --profile groups
```

`groups` checks three recordings. Exit 0 means both positive cases passed and the second query in the table (`groups-unsafe.json`) was rejected as expected.

[Inspect the proof and assumptions](evidence/PREMISES.md#groups) · [Follow the rows into Arrow](examples/scan.md)

## Browse by topic

[Training & teaching](#training--teaching) · [Data & weights](#data--weights) · [Inference & compilers](#inference--compilers) · [Wallets & Web3](#wallets--web3) · [Storage, billing & industrial data](#storage,-billing--industrial-data) · [Implementation correctness](#implementation-correctness)

Each project compares [two accepted inputs and one rejection](evidence/COMPARISONS.md). Open a project for a walkthrough, **Input** for the rejected record or **Scope** for the assumptions.

### Training & teaching

| Project | What to check and what the recording revealed |
|---|---|
| **[lean-collectives](https://github.com/shencebebetterme/lean-collectives/tree/bdbca11a4524680da9047789a8194b87769707af)**<br>[Run](PROJECTS.md#lean-collectives) · [Input](https://github.com/shencebebetterme/lean-collectives/blob/bdbca11a4524680da9047789a8194b87769707af/examples/overlap-cycle.json) · [Scope](evidence/PREMISES.md#overlap) | **Check progress across three overlapping Gloo groups under blocking waits.**<br>Rank 0 hits a 150 ms timeout, submits the missing call and retries. All six group observations match the good run. |
| **[lean-ai-labs](https://github.com/shencebebetterme/lean-ai-labs/tree/e194a367848575ab1649397b5c38721dad634e11)**<br>[Run](PROJECTS.md#lean-ai-labs) · [Input](https://github.com/shencebebetterme/lean-ai-labs/blob/e194a367848575ab1649397b5c38721dad634e11/examples/batchnorm/checkpoint.json) · [Scope](evidence/PREMISES.md#batchnorm) | **Rebuild PyTorch BatchNorm1d state from the initial buffers and ordered batches.**<br>Checkpointing the layer preserves all 14 training ticks but counts four logical batches twice and changes all four evaluation ticks. |
| **[lean-seq-packing](https://github.com/shencebebetterme/lean-seq-packing/tree/cd3bff7443a3f9d7897119067fc2aaa8f0211a97)**<br>[Run](PROJECTS.md#lean-seq-packing) · [Input](https://github.com/shencebebetterme/lean-seq-packing/blob/cd3bff7443a3f9d7897119067fc2aaa8f0211a97/examples/kv/stale.json) · [Scope](evidence/PREMISES.md#kv-decode) | **Follow Llama DynamicCache through left padding, a row swap, chunked decoding and compaction.**<br>Skipping the last layer's swap changes 40 of 80 logits but preserves all ten greedy choices. |
| **[lean-lora](https://github.com/shencebebetterme/lean-lora/tree/875e25e44dca918b471f59b521c8c7cc9a35cdc0)**<br>[Run](PROJECTS.md#lean-lora) · [Input](https://github.com/shencebebetterme/lean-lora/blob/875e25e44dca918b471f59b521c8c7cc9a35cdc0/examples/mixed-bad.json) · [Scope](evidence/PREMISES.md#mixed) | **Check PEFT mixed adapters and the active stack on one linear layer.**<br>Two misrouted rows preserve all 60 measured outputs. A basis input separates the rational maps, giving 3/2 versus 7/2. |
| **[lean-resharding](https://github.com/shencebebetterme/lean-resharding/tree/3a463d860c070260e4dcf848d63b313bfe4921a6)**<br>[Run](PROJECTS.md#lean-resharding) · [Input](https://github.com/shencebebetterme/lean-resharding/blob/3a463d860c070260e4dcf848d63b313bfe4921a6/examples/continuation/rng-drift.json) · [Scope](evidence/PREMISES.md#continuation) | **Resume a materialized sampler, CPU dropout, StepLR and AdamW under shared deterministic operations.**<br>One stray random draw changes all 17 updated values on the first step. |
| **[lean-weight-sync](https://github.com/shencebebetterme/lean-weight-sync/tree/a22c1e2903c391c7e5f3aa5f31c4e4673a152492)**<br>[Run](PROJECTS.md#lean-weight-sync) · [Input](https://github.com/shencebebetterme/lean-weight-sync/blob/a22c1e2903c391c7e5f3aa5f31c4e4673a152492/examples/bad.json) · [Scope](evidence/PREMISES.md#weight-sync) | **Follow BF16 gate and up projections from training through tensor-parallel loading to sampling.**<br>One rank retains part of the previous release despite a new version label. |
| **[lean-nccl-trace](https://github.com/shencebebetterme/lean-nccl-trace/tree/36139c6dce4747c8015063c5dee66378bed0d176)**<br>[Run](PROJECTS.md#lean-nccl-trace) · [Input](https://github.com/shencebebetterme/lean-nccl-trace/blob/36139c6dce4747c8015063c5dee66378bed0d176/examples/bad.json) · [Scope](evidence/PREMISES.md#nccl-trace) | **Compare PyTorch Flight Recorder collectives with DDP gradient bucket membership.**<br>Changing the parameter order on one rank moves gradients between parameters. Both sums are 40. |

### Data & weights

| Project | What to check and what the recording revealed |
|---|---|
| **[lean-parquet](https://github.com/shencebebetterme/lean-parquet/tree/596b55335c4d46d859f77007db90dc3d23ab4c27)**<br>[Run](PROJECTS.md#lean-parquet) · [Input](https://github.com/shencebebetterme/lean-parquet/blob/596b55335c4d46d859f77007db90dc3d23ab4c27/examples/groups-unsafe.json) · [Scope](evidence/PREMISES.md#groups) | **Compare DataFusion leaf rows with the ordered full scan for one timestamp filter.**<br>Two plans keep three groups and read 11 rows, yet one loses row 3. Leaf execution is measured separately. |
| **[lean-apache-arrow](https://github.com/shencebebetterme/lean-apache-arrow/tree/86683d43c5eb6344d6d3114156dee9ab8496c5fb)**<br>[Run](PROJECTS.md#lean-apache-arrow) · [Input](https://github.com/shencebebetterme/lean-apache-arrow/blob/86683d43c5eb6344d6d3114156dee9ab8496c5fb/examples/nested-local.json) · [Scope](evidence/PREMISES.md#nested) | **Filter sliced nullable lists of structs and check each flattened IPC write by file row, group, row in group and child slot.**<br>Using chunk-local parent indices on the whole table redirects four children from row 16 to row 3 while all eight payloads agree. |
| **[lean-safetensors](https://github.com/shencebebetterme/lean-safetensors/tree/db72acaf03d928368b5cb6b8701448b3f37b4b3a)**<br>[Run](PROJECTS.md#lean-safetensors) · [Input](https://github.com/shencebebetterme/lean-safetensors/blob/db72acaf03d928368b5cb6b8701448b3f37b4b3a/examples/ties/split.json) · [Scope](evidence/PREMISES.md#ties) | **Check a strict Safetensors reload against PyTorch parameter identity and view offsets.**<br>Two leaves share the same storage and preserve all 16 initial values and loss 74, yet SGD changes all 8 results. |
| **[lean-dlpack](https://github.com/shencebebetterme/lean-dlpack/tree/0ea83bacdbf1fd0cc48133157af08f76622c1d6e)**<br>[Run](PROJECTS.md#lean-dlpack) · [Input](https://github.com/shencebebetterme/lean-dlpack/blob/0ea83bacdbf1fd0cc48133157af08f76622c1d6e/examples/lifetime/numpy-bad.json) · [Scope](evidence/PREMISES.md#lifetime) | **Follow serial DLPack adoption, discard and refusal on NumPy CPU.**<br>Returning a view for a copy delays the callback from event 8 to 13 even though all 16 words and the total of three callbacks agree. |
| **[lean-mxfp4-convert](https://github.com/shencebebetterme/lean-mxfp4-convert/tree/adf09eec983af1bf45aac797054413572ec9c729)**<br>[Run](PROJECTS.md#lean-mxfp4-convert) · [Input](https://github.com/shencebebetterme/lean-mxfp4-convert/blob/adf09eec983af1bf45aac797054413572ec9c729/examples/shards/misaligned.json) · [Scope](evidence/PREMISES.md#mxfp4-shards) | **Load GPT-OSS MXFP4 across three uneven K slices with Transformers and Gloo.**<br>Rounding the high-nibble start down to a byte changes 99 of 192 BF16 words. Both all-ones outputs agree, both basis outputs differ. |

### Inference & compilers

| Project | What to check and what the recording revealed |
|---|---|
| **[lean-stablehlo](https://github.com/shencebebetterme/lean-stablehlo/tree/879be2a438140af91371bb5771abf6762b520ca3)**<br>[Run](PROJECTS.md#lean-stablehlo) · [Input](https://github.com/shencebebetterme/lean-stablehlo/blob/879be2a438140af91371bb5771abf6762b520ca3/examples/window/omitted.json) · [Scope](evidence/PREMISES.md#window) | **Check a transposed JAX dynamic write and read across four signed index ranges.**<br>Dropping the write-row correction keeps all 26 output words but changes 18 source addresses on XLA CPU. |
| **[lean-microscaling](https://github.com/shencebebetterme/lean-microscaling/tree/46ee5cfedfd9a4a2ea1918b77f537d89937bbdb2)**<br>[Run](PROJECTS.md#lean-microscaling) · [Input](https://github.com/shencebebetterme/lean-microscaling/blob/46ee5cfedfd9a4a2ea1918b77f537d89937bbdb2/examples/narrow-below.json) · [Scope](evidence/PREMISES.md#narrow) | **Check MXFP4 block dots, a binary32 sum and a binary16 cast on NumPy CPU.**<br>One lane sign changes the nearest half from 3c02 to 3c01 while both narrow stages still round correctly to the same words. |
| **[lean-quantization](https://github.com/shencebebetterme/lean-quantization/tree/1cc0b4125c2c6ecf3dc7b3b4fd906bbc06b36687)**<br>[Run](PROJECTS.md#lean-quantization) · [Input](https://github.com/shencebebetterme/lean-quantization/blob/1cc0b4125c2c6ecf3dc7b3b4fd906bbc06b36687/examples/axis/omitted.json) · [Scope](evidence/PREMISES.md#qdq-axis) | **Check ONNX per-axis INT8 QDQ across Transpose.**<br>Omitting the new axis changes 12 of 18 codes while every calibration output agrees. A second input exposes seven changed values in ORT CPU. |
| **[lean-quant-audit](https://github.com/shencebebetterme/lean-quant-audit/tree/0857e2793bfcd5b00670848fe207c81b99656b3c)**<br>[Run](PROJECTS.md#lean-quant-audit) · [Input](https://github.com/shencebebetterme/lean-quant-audit/blob/0857e2793bfcd5b00670848fe207c81b99656b3c/examples/vnni-bad-count.json) · [Scope](evidence/PREMISES.md#vnni) | **Check both VNNI accumulators against a packed U8 × S8 projection and compare with ONNX Runtime CPU.**<br>Counting 37 logical bytes instead of 48 physical bytes in the cross term adds 21,131 to the result. |
| **[lean-moe-routing](https://github.com/shencebebetterme/lean-moe-routing/tree/08b989a71a9d4b2bfc41b4283ff851e002dcd9f9)**<br>[Run](PROJECTS.md#lean-moe-routing) · [Input](https://github.com/shencebebetterme/lean-moe-routing/blob/08b989a71a9d4b2bfc41b4283ff851e002dcd9f9/examples/workers-bad.json) · [Scope](evidence/PREMISES.md#workers) | **Check each expert's local inputs, weights and ReLU activations against an integer reference.**<br>A wrong read survives three Gloo exchanges and leaves every combined value unchanged. |
| **[lean-kv-cache](https://github.com/shencebebetterme/lean-kv-cache/tree/98cad7d03fc9b451787174b1c2d4ccf403c134fc)**<br>[Run](PROJECTS.md#lean-kv-cache) · [Input](https://github.com/shencebebetterme/lean-kv-cache/blob/98cad7d03fc9b451787174b1c2d4ccf403c134fc/examples/bad.json) · [Scope](evidence/PREMISES.md#kv-cache) | **Check which release populated each physical page read during a Llama prefix hit.**<br>A masked weight change leaves the logits unchanged even when the request reads a stale prefix. |
| **[lean-tensor-layout](https://github.com/shencebebetterme/lean-tensor-layout/tree/63251338b9d0fa69a773517a5e3f7480ca70e58d)**<br>[Run](PROJECTS.md#lean-tensor-layout) · [Input](https://github.com/shencebebetterme/lean-tensor-layout/blob/63251338b9d0fa69a773517a5e3f7480ca70e58d/examples/bad.json) · [Scope](evidence/PREMISES.md#tensor-layout) | **Compare TorchAO NVFP4 scale bytes with the batched addresses reported by CUTLASS.**<br>Flattening matrices before padding can preserve the byte count while moving the second batch's scales. |

### Wallets & Web3

| Project | What to check and what the recording revealed |
|---|---|
| **[lean-reorg](https://github.com/shencebebetterme/lean-reorg/tree/c43220509a3f5d599d795cd6bcada077a3bba93c)**<br>[Run](PROJECTS.md#lean-reorg) · [Input](https://github.com/shencebebetterme/lean-reorg/blob/c43220509a3f5d599d795cd6bcada077a3bba93c/examples/receipt-collision.json) · [Scope](evidence/PREMISES.md#receipt-window) | **Rebuild a filtered log window from complete transaction lists and receipts.**<br>For the second transaction in a Ganache block the receipt gives log indices 0–2 where the range query returns 3–5. |
| **[lean-wallet-calls](https://github.com/shencebebetterme/lean-wallet-calls/tree/c3071bcc39471a8faed146315b0601436099ef97)**<br>[Run](PROJECTS.md#lean-wallet-calls) · [Input](https://github.com/shencebebetterme/lean-wallet-calls/blob/c3071bcc39471a8faed146315b0601436099ef97/examples/delivery/redirected.json) · [Scope](evidence/PREMISES.md#wallet-delivery) | **Follow three Viem waits across an Anvil rollback.**<br>All three receipts succeed and the counter returns to 13, yet a replacement using the same nonce credits item 8 with three units intended for item 9. |
| **[lean-erc7683](https://github.com/shencebebetterme/lean-erc7683/tree/f7f2d0ba7ae826062a64639b9a6acc5629692547)**<br>[Run](PROJECTS.md#lean-erc7683) · [Input](https://github.com/shencebebetterme/lean-erc7683/blob/f7f2d0ba7ae826062a64639b9a6acc5629692547/examples/batch/reused.json) · [Scope](evidence/PREMISES.md#intent-batch) | **Match each payment to one earlier delivery in the same source domain.**<br>Two local pools admit order 42. A relay keyed only by ID reuses delivery 6 while all three isolated histories pass. |
| **[lean-agent-payments](https://github.com/shencebebetterme/lean-agent-payments/tree/d0be7ae8690969621a36015470974f78eb755cb9)**<br>[Run](PROJECTS.md#lean-agent-payments) · [Input](https://github.com/shencebebetterme/lean-agent-payments/blob/d0be7ae8690969621a36015470974f78eb755cb9/examples/settlement-duplicate.json) · [Scope](evidence/PREMISES.md#settlement-retry) | **Check both SQLite journals after each process exit.**<br>A retry after a split commit records 103 cents against 74 reserved and a 100-cent cap. These are local test balances. |
| **[lean-erc-vaults](https://github.com/shencebebetterme/lean-erc-vaults/tree/7e46af4df9fb794a7af451ad9e8e66d4a4c6c432)**<br>[Run](PROJECTS.md#lean-erc-vaults) · [Input](https://github.com/shencebebetterme/lean-erc-vaults/blob/7e46af4df9fb794a7af451ad9e8e66d4a4c6c432/examples/custody-double-refund.evm.json) · [Scope](evidence/PREMISES.md#custody) | **Reconcile all 22 prefixes of a Centrifuge deposit and cancellation with token transfers.**<br>A test escrow duplicates a refund while the token supply still balances. |
| **[lean-eth-requests](https://github.com/shencebebetterme/lean-eth-requests/tree/55da2831869fc86c88d838c9ef527ea38a32caf7)**<br>[Run](PROJECTS.md#lean-eth-requests) · [Input](https://github.com/shencebebetterme/lean-eth-requests/blob/55da2831869fc86c88d838c9ef527ea38a32caf7/examples/fork-stale.json) · [Scope](evidence/PREMISES.md#request-fork) | **Revert and replay a Prague queue in EthereumJS.**<br>Reusing a cached source for slot 3 cites orphan block 20 instead of 30, even with identical EVM log, return and live storage bytes. |
| **[lean-stablecoin-ledger](https://github.com/shencebebetterme/lean-stablecoin-ledger/tree/1074b1eae2fa5b598a7611bdb405cebb888cf927)**<br>[Run](PROJECTS.md#lean-stablecoin-ledger) · [Input](https://github.com/shencebebetterme/lean-stablecoin-ledger/blob/1074b1eae2fa5b598a7611bdb405cebb888cf927/examples/bad.json) · [Scope](evidence/PREMISES.md#stablecoin-ledger) | **Reconcile ERC-20 receipts with merchant accounts across a fork, retries and a refund.**<br>Matching deposits by amount alone credits the wrong order while preserving the total. |
| **[lean-cctp](https://github.com/shencebebetterme/lean-cctp/tree/9fd4e85d32d2a01bcb0083da1b2512a0fe117637)**<br>[Run](PROJECTS.md#lean-cctp) · [Input](https://github.com/shencebebetterme/lean-cctp/blob/9fd4e85d32d2a01bcb0083da1b2512a0fe117637/examples/bad.json) · [Scope](evidence/PREMISES.md#cctp) | **Follow CCTP v2 messages from a source burn to the destination mint and net posting.**<br>Two equal net amounts leave the total unchanged when the wrong message is used for an order. |
| **[lean-async-nav](https://github.com/shencebebetterme/lean-async-nav/tree/b9234b55dcf823b7a6c9b58c59be1c66c8e9e6ba)**<br>[Run](PROJECTS.md#lean-async-nav) · [Input](https://github.com/shencebebetterme/lean-async-nav/blob/b9234b55dcf823b7a6c9b58c59be1c66c8e9e6ba/examples/bad.json) · [Scope](evidence/PREMISES.md#async-nav) | **Reconcile subscription and redemption requests with Lagoon settlement epochs and vault cash flows.**<br>Looking up the latest valuation at claim time misattributes four requests even though the recipients, amounts and balances all agree. |
| **[lean-paid-inference](https://github.com/shencebebetterme/lean-paid-inference/tree/b0f3680049bac3fb5923e46874380de56a51efb1)**<br>[Run](PROJECTS.md#lean-paid-inference) · [Input](https://github.com/shencebebetterme/lean-paid-inference/blob/b0f3680049bac3fb5923e46874380de56a51efb1/examples/bad.json) · [Scope](evidence/PREMISES.md#paid-inference) | **Reconcile x402 authorizations and settlements with ONNX executions and streamed responses.**<br>A client retries two paid jobs after disconnecting. Both charges are correct, but the recovered streams return the results of the opposite jobs. |

### Storage, billing & industrial data

| Project | What to check and what the recording revealed |
|---|---|
| **[lean-iceberg](https://github.com/shencebebetterme/lean-iceberg/tree/aae04b61071303d7ac5c54eb661c441b9be17116)**<br>[Run](PROJECTS.md#lean-iceberg) · [Input](https://github.com/shencebebetterme/lean-iceberg/blob/aae04b61071303d7ac5c54eb661c441b9be17116/examples/bad.json) · [Scope](evidence/PREMISES.md#iceberg) | **Check Iceberg v2 position deletes against source Parquet file identities and positions.**<br>Pushing a filter into PyIceberg 0.10.0 changes the first two positions from 3, 4 to 2, 3. Both pages contain the values 8, 8. |
| **[lean-ai-metering](https://github.com/shencebebetterme/lean-ai-metering/tree/dff0571be71dc0d352cfb8c7a926c517c71f2615)**<br>[Run](PROJECTS.md#lean-ai-metering) · [Input](https://github.com/shencebebetterme/lean-ai-metering/blob/dff0571be71dc0d352cfb8c7a926c517c71f2615/examples/bad.json) · [Scope](evidence/PREMISES.md#ai-metering) | **Match streaming attempts and usage to customer charges after an interrupted response.**<br>An incorrect join preserves the invoice total but assigns charges to the wrong tenant. |
| **[lean-cdc](https://github.com/shencebebetterme/lean-cdc/tree/8538ff70c57351a2916b2fbd23fd24515c1a7219)**<br>[Run](PROJECTS.md#lean-cdc) · [Input](https://github.com/shencebebetterme/lean-cdc/blob/8538ff70c57351a2916b2fbd23fd24515c1a7219/examples/bad.json) · [Scope](evidence/PREMISES.md#cdc) | **Reconcile PostgreSQL logical replication with the transformed inventory after each delivery.**<br>Replaying an old commit changes two tenants' stocks from 30 and 70 to 50 and 50. The total stays 105 and the final tables agree. |
| **[lean-fix](https://github.com/shencebebetterme/lean-fix/tree/4db0b71894b0b5b250ddc4a02d80c7a3cf8a259c)**<br>[Run](PROJECTS.md#lean-fix) · [Input](https://github.com/shencebebetterme/lean-fix/blob/4db0b71894b0b5b250ddc4a02d80c7a3cf8a259c/examples/bad.json) · [Scope](evidence/PREMISES.md#fix) | **Trace FIX execution corrections and resends from QuickFIX/J to a booking ledger.**<br>A correction removes fill 7001 instead of 7002. Final quantity 10 and gross value 10,900 in hundredths still agree. |
| **[lean-rosbag](https://github.com/shencebebetterme/lean-rosbag/tree/dbb6afc4e5f02b3fae5666961567f9eaf16b8c38)**<br>[Run](PROJECTS.md#lean-rosbag) · [Input](https://github.com/shencebebetterme/lean-rosbag/blob/dbb6afc4e5f02b3fae5666961567f9eaf16b8c38/examples/bad.json) · [Scope](evidence/PREMISES.md#rosbag) | **Check calibration identity when replaying ROS 2 recordings from SQLite through MCAP.**<br>Sorting ties by topic assigns point 6 to transform 1 instead of 5. All five world readings remain equal. |

### Implementation correctness

| Project | What to check and what the recording revealed |
|---|---|
| **[lean-crypto-tactics](https://github.com/shencebebetterme/lean-crypto-tactics/tree/62fcb78a0751371bc6312fa494864990cc8db1a9)**<br>[Run](PROJECTS.md#lean-crypto-tactics) · [Input](https://github.com/shencebebetterme/lean-crypto-tactics/blob/62fcb78a0751371bc6312fa494864990cc8db1a9/examples/pixels/swapped.json) · [Scope](evidence/PREMISES.md#pixels) | **Follow both Clang shuffle graphs for a 4×4 RGBA tile.**<br>Swapping two rows in both directions restores every image, yet 32 packed bytes and 32 independently decoded bytes differ in the recording. |
| **[lean-ml-dsa-codec](https://github.com/shencebebetterme/lean-ml-dsa-codec/tree/5ba819704375f8e404eeeda48ab3a66efc5f546d)**<br>[Run](PROJECTS.md#lean-ml-dsa-codec) · [Input](https://github.com/shencebebetterme/lean-ml-dsa-codec/blob/5ba819704375f8e404eeeda48ab3a66efc5f546d/examples/transfer/lexical.json) · [Scope](evidence/PREMISES.md#public-transfer) | **Reassemble three public records from CSV fragments read through SQLite.**<br>Sorting offsets as text places 1024 before 512. All 10,356 bytes are counted, yet their order changes. |
| **[lean-ml-kem-ntt](https://github.com/shencebebetterme/lean-ml-kem-ntt/tree/7ace4308d2d8d0aba0e7f23794eac4cbcd3cdca9)**<br>[Run](PROJECTS.md#lean-ml-kem-ntt) · [Input](https://github.com/shencebebetterme/lean-ml-kem-ntt/blob/7ace4308d2d8d0aba0e7f23794eac4cbcd3cdca9/examples/vectored/retry.json) · [Scope](evidence/PREMISES.md#vectored) | **Reassemble public bytes after a short Linux pwritev and scattered preadv reads.**<br>A retry view starting one byte early preserves every count but changes 27 bytes from offset 743. |

<details>
<summary>Reading routes</summary>

- **Replay framework, storage and ledger handoffs** · `industrial`<br>[weight-sync](https://github.com/shencebebetterme/lean-weight-sync/tree/a22c1e2903c391c7e5f3aa5f31c4e4673a152492) → [iceberg](https://github.com/shencebebetterme/lean-iceberg/tree/aae04b61071303d7ac5c54eb661c441b9be17116) → [stablecoin-ledger](https://github.com/shencebebetterme/lean-stablecoin-ledger/tree/1074b1eae2fa5b598a7611bdb405cebb888cf927) → [kv-cache](https://github.com/shencebebetterme/lean-kv-cache/tree/98cad7d03fc9b451787174b1c2d4ccf403c134fc) → [tensor-layout](https://github.com/shencebebetterme/lean-tensor-layout/tree/63251338b9d0fa69a773517a5e3f7480ca70e58d) → [ai-metering](https://github.com/shencebebetterme/lean-ai-metering/tree/dff0571be71dc0d352cfb8c7a926c517c71f2615) → [nccl-trace](https://github.com/shencebebetterme/lean-nccl-trace/tree/36139c6dce4747c8015063c5dee66378bed0d176) → [cctp](https://github.com/shencebebetterme/lean-cctp/tree/9fd4e85d32d2a01bcb0083da1b2512a0fe117637) → [async-nav](https://github.com/shencebebetterme/lean-async-nav/tree/b9234b55dcf823b7a6c9b58c59be1c66c8e9e6ba) → [paid-inference](https://github.com/shencebebetterme/lean-paid-inference/tree/b0f3680049bac3fb5923e46874380de56a51efb1) → [cdc](https://github.com/shencebebetterme/lean-cdc/tree/8538ff70c57351a2916b2fbd23fd24515c1a7219) → [fix](https://github.com/shencebebetterme/lean-fix/tree/4db0b71894b0b5b250ddc4a02d80c7a3cf8a259c) → [rosbag](https://github.com/shencebebetterme/lean-rosbag/tree/dbb6afc4e5f02b3fae5666961567f9eaf16b8c38)
- **Recheck a packed Llama batch and a local ERC-20 delivery** · `replay`<br>[lora](https://github.com/shencebebetterme/lean-lora/tree/875e25e44dca918b471f59b521c8c7cc9a35cdc0) → [safetensors](https://github.com/shencebebetterme/lean-safetensors/tree/db72acaf03d928368b5cb6b8701448b3f37b4b3a) → [resharding](https://github.com/shencebebetterme/lean-resharding/tree/3a463d860c070260e4dcf848d63b313bfe4921a6) → [seq-packing](https://github.com/shencebebetterme/lean-seq-packing/tree/cd3bff7443a3f9d7897119067fc2aaa8f0211a97) → [wallet-calls](https://github.com/shencebebetterme/lean-wallet-calls/tree/c3071bcc39471a8faed146315b0601436099ef97) → [erc7683](https://github.com/shencebebetterme/lean-erc7683/tree/f7f2d0ba7ae826062a64639b9a6acc5629692547)
- **From gradient normalization to expert dispatch and return** · `parallel`<br>[seq-packing](https://github.com/shencebebetterme/lean-seq-packing/tree/cd3bff7443a3f9d7897119067fc2aaa8f0211a97) → [collectives](https://github.com/shencebebetterme/lean-collectives/tree/bdbca11a4524680da9047789a8194b87769707af) → [moe-routing](https://github.com/shencebebetterme/lean-moe-routing/tree/08b989a71a9d4b2bfc41b4283ff851e002dcd9f9)
- **Follow Parquet row IDs through filtering and nested Arrow writes** · `scan`<br>[parquet](https://github.com/shencebebetterme/lean-parquet/tree/596b55335c4d46d859f77007db90dc3d23ab4c27) → [apache-arrow](https://github.com/shencebebetterme/lean-apache-arrow/tree/86683d43c5eb6344d6d3114156dee9ab8496c5fb)
- **Compare wallet confirmations with a receipt scan after a chain reorganization** · `branch`<br>[wallet-calls](https://github.com/shencebebetterme/lean-wallet-calls/tree/c3071bcc39471a8faed146315b0601436099ef97) → [reorg](https://github.com/shencebebetterme/lean-reorg/tree/c43220509a3f5d599d795cd6bcada077a3bba93c)
- **Start with a wrong address, then follow a token to an expert** · `start`<br>[ai-labs](https://github.com/shencebebetterme/lean-ai-labs/tree/e194a367848575ab1649397b5c38721dad634e11) → [dlpack](https://github.com/shencebebetterme/lean-dlpack/tree/0ea83bacdbf1fd0cc48133157af08f76622c1d6e) → [moe-routing](https://github.com/shencebebetterme/lean-moe-routing/tree/08b989a71a9d4b2bfc41b4283ff851e002dcd9f9)
- **Pack examples, merge a LoRA adapter and reload the checkpoint** · `finetune`<br>[seq-packing](https://github.com/shencebebetterme/lean-seq-packing/tree/cd3bff7443a3f9d7897119067fc2aaa8f0211a97) → [lora](https://github.com/shencebebetterme/lean-lora/tree/875e25e44dca918b471f59b521c8c7cc9a35cdc0) → [resharding](https://github.com/shencebebetterme/lean-resharding/tree/3a463d860c070260e4dcf848d63b313bfe4921a6)
- **Follow a checkpoint through conversion, repair and routing** · `release`<br>[safetensors](https://github.com/shencebebetterme/lean-safetensors/tree/db72acaf03d928368b5cb6b8701448b3f37b4b3a) → [mxfp4-convert](https://github.com/shencebebetterme/lean-mxfp4-convert/tree/adf09eec983af1bf45aac797054413572ec9c729) → [quant-audit](https://github.com/shencebebetterme/lean-quant-audit/tree/0857e2793bfcd5b00670848fe207c81b99656b3c) → [moe-routing](https://github.com/shencebebetterme/lean-moe-routing/tree/08b989a71a9d4b2bfc41b4283ff851e002dcd9f9)
- **Read wallet traces, orders and share accounting** · `ledger`<br>[wallet-calls](https://github.com/shencebebetterme/lean-wallet-calls/tree/c3071bcc39471a8faed146315b0601436099ef97) → [erc7683](https://github.com/shencebebetterme/lean-erc7683/tree/f7f2d0ba7ae826062a64639b9a6acc5629692547) → [agent-payments](https://github.com/shencebebetterme/lean-agent-payments/tree/d0be7ae8690969621a36015470974f78eb755cb9) → [reorg](https://github.com/shencebebetterme/lean-reorg/tree/c43220509a3f5d599d795cd6bcada077a3bba93c) → [erc-vaults](https://github.com/shencebebetterme/lean-erc-vaults/tree/7e46af4df9fb794a7af451ad9e8e66d4a4c6c432)
- **Go from finite tables to an implementation proof** · `source`<br>[crypto-tactics](https://github.com/shencebebetterme/lean-crypto-tactics/tree/62fcb78a0751371bc6312fa494864990cc8db1a9) → [ml-dsa-codec](https://github.com/shencebebetterme/lean-ml-dsa-codec/tree/5ba819704375f8e404eeeda48ab3a66efc5f546d) → [ml-kem-ntt](https://github.com/shencebebetterme/lean-ml-kem-ntt/tree/7ace4308d2d8d0aba0e7f23794eac4cbcd3cdca9)

</details>

<details>
<summary>Library capabilities and selected theorems</summary>

Each project links to one theorem. The [run guide](PROJECTS.md) lists the commands that `demo` runs. For the featured comparisons above, follow **Scope** in each row.

- **[reorg](https://github.com/shencebebetterme/lean-reorg/tree/c43220509a3f5d599d795cd6bcada077a3bba93c)** · [`recovery_sound`](https://github.com/shencebebetterme/lean-reorg/blob/c43220509a3f5d599d795cd6bcada077a3bba93c/Reorg/Recovery.lean#L171)<br>Replay a fork, duplicate deliveries and a backfill. Compare the index with a rebuild from canonical logs.
- **[parquet](https://github.com/shencebebetterme/lean-parquet/tree/596b55335c4d46d859f77007db90dc3d23ab4c27)** · [`accepted_preserves_positions`](https://github.com/shencebebetterme/lean-parquet/blob/596b55335c4d46d859f77007db90dc3d23ab4c27/Parquet.lean#L220)<br>Check Parquet row group pruning under SQL null semantics. A timestamp range crosses midnight.
- **[collectives](https://github.com/shencebebetterme/lean-collectives/tree/bdbca11a4524680da9047789a8194b87769707af)** · [`accepted_semantics`](https://github.com/shencebebetterme/lean-collectives/blob/bdbca11a4524680da9047789a8194b87769707af/Collectives.lean#L504)<br>Check six Gloo operations across three ranks, including uneven AllToAll splits and per-element delivery.
- **[ai-labs](https://github.com/shencebebetterme/lean-ai-labs/tree/e194a367848575ab1649397b5c38721dad634e11)** · [`need_nine`](https://github.com/shencebebetterme/lean-ai-labs/blob/e194a367848575ab1649397b5c38721dad634e11/MiniGPU/LowerBound.lean#L51)<br>Explore eight labs, from nine GPU address probes to a seeded gradient check on PyTorch FX data.
- **[seq-packing](https://github.com/shencebebetterme/lean-seq-packing/tree/cd3bff7443a3f9d7897119067fc2aaa8f0211a97)** · [`objective_equivalence`](https://github.com/shencebebetterme/lean-seq-packing/blob/cd3bff7443a3f9d7897119067fc2aaa8f0211a97/Packing/SFT/Objective.lean#L115)<br>Check TRL packing, Llama attention isolation and shifted supervision. Check the normalized DDP loss and all 64 probe gradients.
- **[lora](https://github.com/shencebebetterme/lean-lora/tree/875e25e44dca918b471f59b521c8c7cc9a35cdc0)** · [`accepts_iff_all_inputs`](https://github.com/shencebebetterme/lean-lora/blob/875e25e44dca918b471f59b521c8c7cc9a35cdc0/Lora/Merge.lean#L136)<br>Check a PEFT LoRA merge in either weight layout. Exact outputs agree, but the FP16 example gives 6144 vs 6148.
- **[resharding](https://github.com/shencebebetterme/lean-resharding/tree/3a463d860c070260e4dcf848d63b313bfe4921a6)** · [`verify_byte`](https://github.com/shencebebetterme/lean-resharding/blob/3a463d860c070260e4dcf848d63b313bfe4921a6/Reshard/Dense.lean#L177)<br>Check Hugging Face index routes and PyTorch DCP restore bytes. Match AdamW state by parameter name.
- **[apache-arrow](https://github.com/shencebebetterme/lean-apache-arrow/tree/86683d43c5eb6344d6d3114156dee9ab8496c5fb)** · [`uniqueTake`](https://github.com/shencebebetterme/lean-apache-arrow/blob/86683d43c5eb6344d6d3114156dee9ab8496c5fb/Arrow/Replay.lean#L186)<br>Compare Arrow results by ID. All four rows move but the predictions still match.
- **[safetensors](https://github.com/shencebebetterme/lean-safetensors/tree/db72acaf03d928368b5cb6b8701448b3f37b4b3a)** · [`changed`](https://github.com/shencebebetterme/lean-safetensors/blob/db72acaf03d928368b5cb6b8701448b3f37b4b3a/SafeTensors/BF16Matrix.lean#L213)<br>Check checkpoint bytes and locate BF16 weights whose INT8 magnitude changes from 64 to 63.
- **[dlpack](https://github.com/shencebebetterme/lean-dlpack/tree/0ea83bacdbf1fd0cc48133157af08f76622c1d6e)** · [`same_reads`](https://github.com/shencebebetterme/lean-dlpack/blob/0ea83bacdbf1fd0cc48133157af08f76622c1d6e/DLPack/Handoff.lean#L104)<br>Check a CPU view and its ownership. Catch an incorrect transpose that stays in bounds.
- **[mxfp4-convert](https://github.com/shencebebetterme/lean-mxfp4-convert/tree/adf09eec983af1bf45aac797054413572ec9c729)** · [`accepted_bf16`](https://github.com/shencebebetterme/lean-mxfp4-convert/blob/adf09eec983af1bf45aac797054413572ec9c729/ModelConversion/Activation.lean#L49)<br>Compare a GPT-OSS gate/up file pair and check the exact affine map on finite BF16 inputs.
- **[stablehlo](https://github.com/shencebebetterme/lean-stablehlo/tree/879be2a438140af91371bb5771abf6762b520ca3)** · [`Request.same_reads`](https://github.com/shencebebetterme/lean-stablehlo/blob/879be2a438140af91371bb5771abf6762b520ca3/StableHLO/Profile.lean#L189)<br>Check that a deployment profile implies symbolic reshape, slice and broadcast constraints from a JAX export.
- **[microscaling](https://github.com/shencebebetterme/lean-microscaling/tree/46ee5cfedfd9a4a2ea1918b77f537d89937bbdb2)** · [`Capture.accepted`](https://github.com/shencebebetterme/lean-microscaling/blob/46ee5cfedfd9a4a2ea1918b77f537d89937bbdb2/Microscaling/GGML/Replay.lean#L175)<br>Check each GGML MXFP4 × Q8_0 reduction prefix, even when the last word matches.
- **[quantization](https://github.com/shencebebetterme/lean-quantization/tree/1cc0b4125c2c6ecf3dc7b3b4fd906bbc06b36687)** · [`word_at`](https://github.com/shencebebetterme/lean-quantization/blob/1cc0b4125c2c6ecf3dc7b3b4fd906bbc06b36687/Quantization/MeasuredTrace.lean#L101)<br>Decide whether one TOSA rescale can reproduce a full measured INT8 table from ONNX and ORT.
- **[quant-audit](https://github.com/shencebebetterme/lean-quant-audit/tree/0857e2793bfcd5b00670848fe207c81b99656b3c)** · [`verify_sound`](https://github.com/shencebebetterme/lean-quant-audit/blob/0857e2793bfcd5b00670848fe207c81b99656b3c/DeploymentAudit/Plan.lean#L236)<br>Verify a stored U8 × S8 repair for all pairings and prove its total absolute residual is minimal.
- **[moe-routing](https://github.com/shencebebetterme/lean-moe-routing/tree/08b989a71a9d4b2bfc41b4283ff851e002dcd9f9)** · [`combined_exact`](https://github.com/shencebebetterme/lean-moe-routing/blob/08b989a71a9d4b2bfc41b4283ff851e002dcd9f9/Moe/Parallel.lean#L337)<br>Trace expert jobs through two Gloo AllToAll calls, undo the permutation and compare weighted outputs with a single-rank reference.
- **[wallet-calls](https://github.com/shencebebetterme/lean-wallet-calls/tree/c3071bcc39471a8faed146315b0601436099ef97)** · [`confirmed_atomic`](https://github.com/shencebebetterme/lean-wallet-calls/blob/c3071bcc39471a8faed146315b0601436099ef97/Wallet/Evm.lean#L255)<br>Check EIP-5792 capabilities, atomicRequired and fallback. Trace viem requests to Anvil calls, logs and rollbacks.
- **[erc7683](https://github.com/shencebebetterme/lean-erc7683/tree/f7f2d0ba7ae826062a64639b9a6acc5629692547)** · [`checked_accounting`](https://github.com/shencebebetterme/lean-erc7683/blob/f7f2d0ba7ae826062a64639b9a6acc5629692547/Intents/Check.lean#L65)<br>Replay an ERC-7683 resolver order. This escrow model pays 101 and returns 9 only under the order constraints.
- **[agent-payments](https://github.com/shencebebetterme/lean-agent-payments/tree/d0be7ae8690969621a36015470974f78eb755cb9)** · [`permit_once`](https://github.com/shencebebetterme/lean-agent-payments/blob/d0be7ae8690969621a36015470974f78eb755cb9/Payments/Recovery.lean#L178)<br>Replay AP2 and x402 checkout. Recover from a lost acknowledgement without issuing a second permit.
- **[erc-vaults](https://github.com/shencebebetterme/lean-erc-vaults/tree/7e46af4df9fb794a7af451ad9e8e66d4a4c6c432)** · [`every_reading`](https://github.com/shencebebetterme/lean-erc-vaults/blob/7e46af4df9fb794a7af451ad9e8e66d4a4c6c432/Vault/Accrual/Ledger.lean#L227)<br>Replay an EVM vault policy for interest, management fees and performance fees. Check conservation and the high-water mark.
- **[eth-requests](https://github.com/shencebebetterme/lean-eth-requests/tree/55da2831869fc86c88d838c9ef527ea38a32caf7)** · [`payload_sound`](https://github.com/shencebebetterme/lean-eth-requests/blob/55da2831869fc86c88d838c9ef527ea38a32caf7/Prague/Evidence.lean#L33)<br>Reconstruct Electra payloads from a local EVM capture and reject empty typed Prague requests.
- **[crypto-tactics](https://github.com/shencebebetterme/lean-crypto-tactics/tree/62fcb78a0751371bc6312fa494864990cc8db1a9)** · [`check_iff`](https://github.com/shencebebetterme/lean-crypto-tactics/blob/62fcb78a0751371bc6312fa494864990cc8db1a9/CryptoAutomation/Shuffle.lean#L22)<br>Read Clang’s shuffle mask and prove that every value crosses to the other eight-byte half.
- **[ml-dsa-codec](https://github.com/shencebebetterme/lean-ml-dsa-codec/tree/5ba819704375f8e404eeeda48ab3a66efc5f546d)** · [`canonical`](https://github.com/shencebebetterme/lean-ml-dsa-codec/blob/5ba819704375f8e404eeeda48ab3a66efc5f546d/MlDsa/Rust.lean#L146)<br>Show that re-encoding a successfully parsed ML-DSA signature recovers every input byte.
- **[ml-kem-ntt](https://github.com/shencebebetterme/lean-ml-kem-ntt/tree/7ace4308d2d8d0aba0e7f23794eac4cbcd3cdca9)** · [`both_encoders`](https://github.com/shencebebetterme/lean-ml-kem-ntt/blob/7ace4308d2d8d0aba0e7f23794eac4cbcd3cdca9/MlKem/Object/PackingReplay.lean#L18)<br>Compare recorded RustCrypto public bytes with two ML-KEM packing models.
- **[weight-sync](https://github.com/shencebebetterme/lean-weight-sync/tree/a22c1e2903c391c7e5f3aa5f31c4e4673a152492)** · [`sound`](https://github.com/shencebebetterme/lean-weight-sync/blob/a22c1e2903c391c7e5f3aa5f31c4e4673a152492/WeightSync.lean#L80)<br>Follow BF16 gate and up projections from training through tensor-parallel loading to sampling.
- **[iceberg](https://github.com/shencebebetterme/lean-iceberg/tree/aae04b61071303d7ac5c54eb661c441b9be17116)** · [`sound`](https://github.com/shencebebetterme/lean-iceberg/blob/aae04b61071303d7ac5c54eb661c441b9be17116/Iceberg.lean#L203)<br>Check Iceberg v2 position deletes against source Parquet file identities and positions.
- **[stablecoin-ledger](https://github.com/shencebebetterme/lean-stablecoin-ledger/tree/1074b1eae2fa5b598a7611bdb405cebb888cf927)** · [`sound`](https://github.com/shencebebetterme/lean-stablecoin-ledger/blob/1074b1eae2fa5b598a7611bdb405cebb888cf927/StablecoinLedger.lean#L163)<br>Reconcile ERC-20 receipts with merchant accounts across a fork, retries and a refund.
- **[kv-cache](https://github.com/shencebebetterme/lean-kv-cache/tree/98cad7d03fc9b451787174b1c2d4ccf403c134fc)** · [`sound`](https://github.com/shencebebetterme/lean-kv-cache/blob/98cad7d03fc9b451787174b1c2d4ccf403c134fc/KVCache/Replay.lean#L52)<br>Check which release populated each physical page read during a Llama prefix hit.
- **[tensor-layout](https://github.com/shencebebetterme/lean-tensor-layout/tree/63251338b9d0fa69a773517a5e3f7480ca70e58d)** · [`sound`](https://github.com/shencebebetterme/lean-tensor-layout/blob/63251338b9d0fa69a773517a5e3f7480ca70e58d/TensorLayout.lean#L7)<br>Compare TorchAO NVFP4 scale bytes with the batched addresses reported by CUTLASS.
- **[ai-metering](https://github.com/shencebebetterme/lean-ai-metering/tree/dff0571be71dc0d352cfb8c7a926c517c71f2615)** · [`sound`](https://github.com/shencebebetterme/lean-ai-metering/blob/dff0571be71dc0d352cfb8c7a926c517c71f2615/AIMetering.lean#L117)<br>Match streaming attempts and usage to customer charges after an interrupted response.
- **[nccl-trace](https://github.com/shencebebetterme/lean-nccl-trace/tree/36139c6dce4747c8015063c5dee66378bed0d176)** · [`sound`](https://github.com/shencebebetterme/lean-nccl-trace/blob/36139c6dce4747c8015063c5dee66378bed0d176/NCCLTrace.lean#L100)<br>Compare PyTorch Flight Recorder collectives with DDP gradient bucket membership.
- **[cctp](https://github.com/shencebebetterme/lean-cctp/tree/9fd4e85d32d2a01bcb0083da1b2512a0fe117637)** · [`sound`](https://github.com/shencebebetterme/lean-cctp/blob/9fd4e85d32d2a01bcb0083da1b2512a0fe117637/CCTP/Settlement.lean#L145)<br>Follow CCTP v2 messages from a source burn to the destination mint and net posting.
- **[async-nav](https://github.com/shencebebetterme/lean-async-nav/tree/b9234b55dcf823b7a6c9b58c59be1c66c8e9e6ba)** · [`sound`](https://github.com/shencebebetterme/lean-async-nav/blob/b9234b55dcf823b7a6c9b58c59be1c66c8e9e6ba/AsyncNAV.lean#L23)<br>Reconcile subscription and redemption requests with Lagoon settlement epochs and vault cash flows.
- **[paid-inference](https://github.com/shencebebetterme/lean-paid-inference/tree/b0f3680049bac3fb5923e46874380de56a51efb1)** · [`sound`](https://github.com/shencebebetterme/lean-paid-inference/blob/b0f3680049bac3fb5923e46874380de56a51efb1/PaidInference.lean#L35)<br>Reconcile x402 authorizations and settlements with ONNX executions and streamed responses.
- **[cdc](https://github.com/shencebebetterme/lean-cdc/tree/8538ff70c57351a2916b2fbd23fd24515c1a7219)** · [`sound`](https://github.com/shencebebetterme/lean-cdc/blob/8538ff70c57351a2916b2fbd23fd24515c1a7219/CDC.lean#L297)<br>Reconcile PostgreSQL logical replication with the transformed inventory after each delivery.
- **[fix](https://github.com/shencebebetterme/lean-fix/tree/4db0b71894b0b5b250ddc4a02d80c7a3cf8a259c)** · [`sound`](https://github.com/shencebebetterme/lean-fix/blob/4db0b71894b0b5b250ddc4a02d80c7a3cf8a259c/FIX.lean#L94)<br>Trace FIX execution corrections and resends from QuickFIX/J to a booking ledger.
- **[rosbag](https://github.com/shencebebetterme/lean-rosbag/tree/dbb6afc4e5f02b3fae5666961567f9eaf16b8c38)** · [`sound`](https://github.com/shencebebetterme/lean-rosbag/blob/dbb6afc4e5f02b3fae5666961567f9eaf16b8c38/ROSBag/Policy.lean#L55)<br>Check calibration identity when replaying ROS 2 recordings from SQLite through MCAP.

</details>

[Recapture framework data](evidence/SOURCES.md) · [Download the offline guide](https://github.com/shencebebetterme/LeanFactory/archive/refs/heads/main.zip) and open [directory.html](directory.html)

## Publications

These Hexagon preprints by Ce Shen include Lean proofs and examples. The repository links use the revisions in [projects.json](projects.json).

| Preprint (2026) | Repositories |
|---|---|
| [Exact Scale Selection for MXINT8 with lean-microscaling](https://hexagonmath.org/2612.12386v1) | [lean-microscaling](https://github.com/shencebebetterme/lean-microscaling/tree/46ee5cfedfd9a4a2ea1918b77f537d89937bbdb2) |
| [Optimal Repairs for Saturating Byte Dot Products with lean-quantization and lean-quant-audit](https://hexagonmath.org/2612.12388v1) | [lean-quantization](https://github.com/shencebebetterme/lean-quantization/tree/1cc0b4125c2c6ecf3dc7b3b4fd906bbc06b36687)<br>[lean-quant-audit](https://github.com/shencebebetterme/lean-quant-audit/tree/0857e2793bfcd5b00670848fe207c81b99656b3c) |
| [Exact Robust Capacity for Top-k Expert Routing with lean-moe-routing](https://hexagonmath.org/2612.12390v1) | [lean-moe-routing](https://github.com/shencebebetterme/lean-moe-routing/tree/08b989a71a9d4b2bfc41b4283ff851e002dcd9f9) |
| [Reusing RustCrypto ML-KEM Proofs Across Compiler Builds with lean-ml-kem-ntt](https://hexagonmath.org/2612.12391v1) | [lean-ml-kem-ntt](https://github.com/shencebebetterme/lean-ml-kem-ntt/tree/7ace4308d2d8d0aba0e7f23794eac4cbcd3cdca9) |
| [Exact Timestamp Pruning and Nested Row Provenance with lean-parquet and lean-apache-arrow](https://hexagonmath.org/2612.12392v1) | [lean-parquet](https://github.com/shencebebetterme/lean-parquet/tree/596b55335c4d46d859f77007db90dc3d23ab4c27)<br>[lean-apache-arrow](https://github.com/shencebebetterme/lean-apache-arrow/tree/86683d43c5eb6344d6d3114156dee9ab8496c5fb) |
| [A Complete Binary Test for Window Rewrites in lean-stablehlo](https://hexagonmath.org/2612.12393v1) | [lean-stablehlo](https://github.com/shencebebetterme/lean-stablehlo/tree/879be2a438140af91371bb5771abf6762b520ca3) |

<!-- end generated directory -->

## Run one route

[Run the 13 industrial cases or check your own recordings](examples/industrial.md). Select `industrial` to try them together. Start with weight synchronization, Iceberg deletes or merchant reconciliation.

[The Iceberg upgrade experiment](examples/iceberg/README.md) ran 60 scans. Seven of eight incorrect reads preserved page amounts. Lean proves the exact page sizes that expose different keys and amounts for two recorded pairs.

To replay just these 13 projects, run the following in the hub with a fresh output directory. The script clones the pinned versions over HTTPS. Append `--local` to reuse clean siblings.

```sh
JOBS=4 ./scripts/reproduce-industrial.sh ../industrial-review
```

Use Git, Bash, Python 3.11+, a C compiler and [Lean 4.35.0](lean-toolchain). Start in this repository. The commands below use a new workspace and public HTTPS clones. After the toolchain is installed and the repositories are cloned, the default checks run offline.

```sh
python3 factory.py list finetune
python3 factory.py --root ../work clone --https finetune
python3 factory.py --root ../work --jobs 1 demo finetune
```

Use a repository name, a route from **Reading routes**, a topic (`training`, `data`, `inference`, `web3`, `systems` or `implementation`) or a release group (`new`, `extended` or `existing`). No selector means every project. A single route is listed in reading order. Use `--jobs 1` to run it in that order.

- `clone` leaves existing checkouts intact and rejects a mismatched commit or dirty tree. Without `--https` it uses SSH. The default root is the parent directory.
- `demo` builds each selected package and checks the documented commands, exit codes and diagnostic text. New and extended projects include a rejected input.
- `check` builds and audits the selected Lean libraries. Use `--working-tree` only for local development. Stage new sources before auditing. Both `demo` and `check` accept `--report results.json` for a fresh output file.
- `suite --logs ../fresh-logs` runs the projects' local suites. Use the selection before the flag. Only run code you trust.

## Challenge one result

Two four-rank Gloo runs produce identical final sums. The second sends the wrong intermediate values. This check downloads just one project, compares the fresh evidence with the committed record and proves in Lean that the faulty trace breaks both the check and the delivery claim.

```sh
python3 factory.py --root ../one-checkout clone lean-ai-labs --https
python3 factory.py --root ../one-checkout certify lean-ai-labs --profile MiniCollectives \
  --artifacts ../checked-ring --report ../ring.json
```

Open `../checked-ring/MiniCollectives/FactoryControl.lean` to inspect the fault. Use fresh output paths. Omit `--profile` to check every listed path in the selection or use `--profile primary` for one per project. [Exit codes and evidence](evidence/README.md) explain how a verified refusal is reported.

To test whether any two recordings of a command can trade certificates, run `python3 factory.py --root ../one-checkout crosscheck lean-ai-labs --report ../pairs.json`. This runs the project's [BatchNorm comparison](evidence/COMPARISONS.md) with all 81 pairings, including equivalent JSON and two versions of a refusal. [Reading the matrix](evidence/README.md) explains the exit codes.

| Question | Evidence to inspect |
|---|---|
| Can equal outputs hide a bug? | [PEFT and wallet cases](evidence/CONTROL_CASES.md). One weight bit preserved the sampled output and changed 56 of 125 CPU probes. Two wallet records with identical receipts assigned the same log to different calls. |
| Does rejection always refute the claim? | [Change the input](evidence/VARIANTS.md). Nine of 32 rejected variants still satisfy the original conclusion. |
| Did the proof use my input? | [Read back 206 inputs across 37 projects](evidence/READBACK.md). Lean distinguishes every pair of different inputs to the same command by at least one observable. |
| Which assumptions remain? | [Inspect all 90 paths](evidence/PREMISES.md). Each entry separates input checks, their consequences and facts that still require trust. |
| Did the theorem actually use the evidence? | [Reissue 163 certificates](evidence/DERIVATIONS.md) and inspect the compiled proof terms. Seven examples show how a valid proof can mention a witness and a library rule yet ignore both. |

[Recompute selected facts independently](evidence/RECOMPUTE.md) with Git and Python. The two cache records below have identical logits and differ at one read position.

```sh
python3 factory.py --root ../one-checkout clone lean-seq-packing --https
python3 -S -m factory.recompute --root ../one-checkout --check --diff R15 R16 kv-decode
```

## Joint experiments

[Industrial proofs](examples/industrial.md#joint-proofs) trace training releases into inference and reconcile bridge receipts with merchant postings.

Eleven experiments connect independent libraries. The [validation record](evidence/README.md) gives the scope of each check.

### From a file row to a write address

Return to the opening query. The [joint proof](examples/scan.md) derives parent IDs independently from the same timestamps and filter, then checks the Arrow writes. Rows 9 and 10 match the filter but contribute no children.

```mermaid
flowchart TD
    F["Grouped timestamps and filter"] --> P["Parquet pruning"]
    F --> A["Arrow mask"]
    P --> R["Match parent IDs 3, 9, 10, 16"]
    A --> R
    R --> S["Check file row and child slot"]
    S --> X["Row 3 · four children"]
    S --> Y["Row 16 · four children"]
```

[Redirect the writes from row 16 to row 3](examples/Scan.lean) and all eight values still match. Checking the row and slot exposes the four wrong addresses.

### Ten more experiments

- [Training releases and the cache](examples/Rollout.lean) matches every consumed projection word to a training release. A single stale word after a reset leaves all scores unchanged.
- [Bridge to merchant](examples/forwarding/README.md) follows two payments on the same destination token. The local books both pass after swapping two order IDs, and the joint proof identifies both wrong assignments.
- [PyTorch training](integrations/README.md) · Both LoRA checkpoints passed the same probe, yet their losses were 3.121 and 3.984. Trace the difference from restored weights to a packed Llama batch.
- [Local Ethereum payments](integrations/README.md) · Both receipts reported success. Check the transfer logs to see why only 999 of the requested 1,000 units arrived on the second chain.
- [Wallet delivery after a fork](examples/branch.md) follows three Anvil confirmations and two independent receipt queries per branch. A replacement credits item 8 with the three units intended for item 9. All receipts succeed and the total is still 13.
- [Expert parallelism](examples/exchange.md) follows eight jobs across two Gloo ranks. Change −6 to −5 at both ends and the transport check passes. The expert check rejects the edit against the supplied response table. The [worker proof](examples/WorkerExchange.lean) also finds a wrong input masked by ReLU.
- [Chain reorganization](evidence/reorg.json) follows one Ganache transaction from block 3 to block 4. The synthetic wallet and payment checks accept both records. Only the second log belongs to the supplied canonical chain.
- [Training](examples/training.md) follows a merged LoRA projection through a checkpoint layout change and a packed sequence. It compares every causal event using exact arithmetic.
- [Wallets and orders](examples/settlement.md) matches the paid delivery to one call and one receipt. Changing the order ID by one leaves both records individually valid and breaks the match.
- [Expert routing](examples/README.md) follows a one-byte change through integer saturation, top-1 selection, dispatch and expert outputs. Open [index.html](index.html) locally to try it. The page can download an independent proof. Run `lean RouterCase.lean` to check it.

[Preview the offline guide](directory/preview-en.png) · [Compare the routing scores](lab/route-en.png)

## Reproduce the portfolio

```sh
./scripts/reproduce.sh ../proof-run --https
```

Choose a fresh output directory. This command tests the hub, builds every [pin](projects.json), checks proof and example links, compares [fourteen offline reports](evidence/README.md) byte for byte and runs every project's offline suite. It uses `--lean` for the two RustCrypto projects. Use `--local` to reuse clean sibling checkouts. The complete run targets Linux with standard command-line utilities, including `sha256sum`. No hosted workflow is required.

### Read the generated proof files offline

After the full run, package the checked inputs, proofs and counterexamples from a clean LeanFactory checkout.

```sh
python3 -m factory.bundle --run ../proof-run --out ../verified
python3 -m factory.bundle --run ../proof-run --verify ../verified/lean-proofs.zip
```

Open `../verified/lean-proofs/index.html` locally. The bilingual reader shows the hypotheses, witness and conclusion of each case next to its input files and Lean source. The [packager](factory/bundle.py) also writes a ZIP with the checksums and evidence. To check a received ZIP, substitute its path after `--verify`. The comparison uses your own trusted replay and never extracts the submitted file. For `--local` runs add `--root ..` to both commands. [Read what it verifies](evidence/README.md).

## What the audit establishes

The [audit](factory/audit.lean.in) checks each theorem's transitive axiom dependencies in the tracked library modules of the supported Lake layouts. It allows only `propext`, `Classical.choice` and `Quot.sound`. Counts include private and generated theorems. They exclude executable entrypoints, examples, tests and vendored dependencies. The joint proofs have separate records. Declaration counts do not measure coverage of a standard. See each project's README for assumptions and unverified boundaries.

For maintenance, run `./scripts/check.sh` after editing. [The validation notes](evidence/README.md) explain regeneration, optional integrations and browser checks.
