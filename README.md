# LeanFactory

[中文](README.zh-CN.md) · [Research directions (中文)](DIRECTIONS.zh-CN.md) · [Apache-2.0](LICENSE)

<!-- begin generated directory -->

LeanFactory brings together **24 open-source Lean 4 verification libraries** for AI infrastructure, data systems, Ethereum and cryptographic implementations.

This repository pins each library version and provides a single CLI to [replay 56 proofs locally](evidence/README.md). Trace a result to its inputs and assumptions, then run a counterexample to see which change breaks the claim.

[Run guide](PROJECTS.md) · [Compare recordings](evidence/COMPARISONS.md) · [Recapture framework data](evidence/SOURCES.md) · [Download the offline guide](https://github.com/shencebebetterme/LeanFactory/archive/refs/heads/main.zip) and open [directory.html](directory.html)

<details>
<summary>Reading routes</summary>

- **Recheck a packed Llama batch and a local ERC-20 delivery** · `replay`<br>[lora](https://github.com/shencebebetterme/lean-lora/tree/1e172845c65b30f3ff1d759e84c5f9e38d4347ac) → [safetensors](https://github.com/shencebebetterme/lean-safetensors/tree/7c426b87ef479026069ee4f9125c6ab824914205) → [resharding](https://github.com/shencebebetterme/lean-resharding/tree/c703530be3ae6d9425bdab9c54789408254c2dbd) → [seq-packing](https://github.com/shencebebetterme/lean-seq-packing/tree/f45a28b6c6b48d2a6288d8a58ed474e7adb64f25) → [wallet-calls](https://github.com/shencebebetterme/lean-wallet-calls/tree/7c11d2781c265675114b1943216f704dbf6b107d) → [erc7683](https://github.com/shencebebetterme/lean-erc7683/tree/ab5f2c94ada6a2982e3f25ba997ad26967bc734a)
- **From gradient normalization to expert dispatch and return** · `parallel`<br>[seq-packing](https://github.com/shencebebetterme/lean-seq-packing/tree/f45a28b6c6b48d2a6288d8a58ed474e7adb64f25) → [collectives](https://github.com/shencebebetterme/lean-collectives/tree/56d640719b9dc8c62e500e89206d88844a090715) → [moe-routing](https://github.com/shencebebetterme/lean-moe-routing/tree/f24018ccf15d7c2c3e2326e0b2b201d465cdbac8)
- **Follow Parquet row IDs through filtering and nested Arrow writes** · `scan`<br>[parquet](https://github.com/shencebebetterme/lean-parquet/tree/2b3fa2b1b1b7aa7bf13d5c0ae3c460df36bb519c) → [apache-arrow](https://github.com/shencebebetterme/lean-apache-arrow/tree/2b2ae21a3d87f485a3ca153dc2036aaa336e04d3)
- **Start with a wrong address, then follow a token to an expert** · `start`<br>[ai-labs](https://github.com/shencebebetterme/lean-ai-labs/tree/f8a0844a4d06e6664600ec0f2ce3d045dc32e2d8) → [dlpack](https://github.com/shencebebetterme/lean-dlpack/tree/a99baaabe0e45a766a0a267c6b5a302c10f1f343) → [moe-routing](https://github.com/shencebebetterme/lean-moe-routing/tree/f24018ccf15d7c2c3e2326e0b2b201d465cdbac8)
- **Pack examples, merge a LoRA adapter and reload the checkpoint** · `finetune`<br>[seq-packing](https://github.com/shencebebetterme/lean-seq-packing/tree/f45a28b6c6b48d2a6288d8a58ed474e7adb64f25) → [lora](https://github.com/shencebebetterme/lean-lora/tree/1e172845c65b30f3ff1d759e84c5f9e38d4347ac) → [resharding](https://github.com/shencebebetterme/lean-resharding/tree/c703530be3ae6d9425bdab9c54789408254c2dbd)
- **Follow a checkpoint through conversion, repair and routing** · `release`<br>[safetensors](https://github.com/shencebebetterme/lean-safetensors/tree/7c426b87ef479026069ee4f9125c6ab824914205) → [mxfp4-convert](https://github.com/shencebebetterme/lean-mxfp4-convert/tree/b7f123321d0c1b7d7f24e9b47a570b13b7034541) → [quant-audit](https://github.com/shencebebetterme/lean-quant-audit/tree/fbb700c82e8a545f4a450b870c781e44f241e4f4) → [moe-routing](https://github.com/shencebebetterme/lean-moe-routing/tree/f24018ccf15d7c2c3e2326e0b2b201d465cdbac8)
- **Read wallet traces, orders and share accounting** · `ledger`<br>[wallet-calls](https://github.com/shencebebetterme/lean-wallet-calls/tree/7c11d2781c265675114b1943216f704dbf6b107d) → [erc7683](https://github.com/shencebebetterme/lean-erc7683/tree/ab5f2c94ada6a2982e3f25ba997ad26967bc734a) → [agent-payments](https://github.com/shencebebetterme/lean-agent-payments/tree/b2500a1cb320f191173dca551a3c958f5b65c515) → [reorg](https://github.com/shencebebetterme/lean-reorg/tree/8e439b482414fc2dee23c989840d7202feb8c998) → [erc-vaults](https://github.com/shencebebetterme/lean-erc-vaults/tree/1ee6898df802dfd3ddeb975da28c4d6ab0b44b5e)
- **Go from finite tables to an implementation proof** · `source`<br>[crypto-tactics](https://github.com/shencebebetterme/lean-crypto-tactics/tree/a7aa78a741852d194e173ec69c8e1e6b222d63eb) → [ml-dsa-codec](https://github.com/shencebebetterme/lean-ml-dsa-codec/tree/1fc776d7c3184afa87307752991aa765a600fa76) → [ml-kem-ntt](https://github.com/shencebebetterme/lean-ml-kem-ntt/tree/01326e63b2fca69f607035170e34a090504c33c7)

</details>

## Browse by topic

### Training & teaching

| Project | What you can check | Proof & example |
|---|---|---|
| [lean-collectives](https://github.com/shencebebetterme/lean-collectives/tree/56d640719b9dc8c62e500e89206d88844a090715) · New | Check six Gloo operations across three ranks, including uneven AllToAll splits and per-element delivery. | [`accepted_semantics`](https://github.com/shencebebetterme/lean-collectives/blob/56d640719b9dc8c62e500e89206d88844a090715/Collectives.lean#L504) · [Run](PROJECTS.md#lean-collectives) |
| [lean-ai-labs](https://github.com/shencebebetterme/lean-ai-labs/tree/f8a0844a4d06e6664600ec0f2ce3d045dc32e2d8) | Explore eight labs, from nine GPU address probes to a seeded gradient check on PyTorch FX data. | [`need_nine`](https://github.com/shencebebetterme/lean-ai-labs/blob/f8a0844a4d06e6664600ec0f2ce3d045dc32e2d8/MiniGPU/LowerBound.lean#L51) · [Run](PROJECTS.md#lean-ai-labs) |
| [lean-seq-packing](https://github.com/shencebebetterme/lean-seq-packing/tree/f45a28b6c6b48d2a6288d8a58ed474e7adb64f25) · Extended | Check TRL packing, Llama attention isolation and shifted supervision. Check the normalized DDP loss and all 64 probe gradients. | [`objective_equivalence`](https://github.com/shencebebetterme/lean-seq-packing/blob/f45a28b6c6b48d2a6288d8a58ed474e7adb64f25/Packing/SFT/Objective.lean#L115) · [Run](PROJECTS.md#lean-seq-packing) |
| [lean-lora](https://github.com/shencebebetterme/lean-lora/tree/1e172845c65b30f3ff1d759e84c5f9e38d4347ac) | Check a PEFT LoRA merge in either weight layout. Exact outputs agree, but the FP16 example gives 6144 vs 6148. | [`accepts_iff_all_inputs`](https://github.com/shencebebetterme/lean-lora/blob/1e172845c65b30f3ff1d759e84c5f9e38d4347ac/Lora/Merge.lean#L136) · [Run](PROJECTS.md#lean-lora) |
| [lean-resharding](https://github.com/shencebebetterme/lean-resharding/tree/c703530be3ae6d9425bdab9c54789408254c2dbd) · Extended | Check Hugging Face index routes and PyTorch DCP restore bytes. Match AdamW state by parameter name. | [`verify_byte`](https://github.com/shencebebetterme/lean-resharding/blob/c703530be3ae6d9425bdab9c54789408254c2dbd/Reshard/Dense.lean#L177) · [Run](PROJECTS.md#lean-resharding) |

### Data & weights

| Project | What you can check | Proof & example |
|---|---|---|
| [lean-parquet](https://github.com/shencebebetterme/lean-parquet/tree/2b3fa2b1b1b7aa7bf13d5c0ae3c460df36bb519c) · New | Check Parquet row group pruning under SQL null semantics. A timestamp range crosses midnight. | [`accepted_preserves_positions`](https://github.com/shencebebetterme/lean-parquet/blob/2b3fa2b1b1b7aa7bf13d5c0ae3c460df36bb519c/Parquet.lean#L220) · [Run](PROJECTS.md#lean-parquet) |
| [lean-apache-arrow](https://github.com/shencebebetterme/lean-apache-arrow/tree/2b2ae21a3d87f485a3ca153dc2036aaa336e04d3) | Compare Arrow results by ID. All four rows move but the predictions still match. | [`uniqueTake`](https://github.com/shencebebetterme/lean-apache-arrow/blob/2b2ae21a3d87f485a3ca153dc2036aaa336e04d3/Arrow/Replay.lean#L186) · [Run](PROJECTS.md#lean-apache-arrow) |
| [lean-safetensors](https://github.com/shencebebetterme/lean-safetensors/tree/7c426b87ef479026069ee4f9125c6ab824914205) | Check checkpoint bytes and locate BF16 weights whose INT8 magnitude changes from 64 to 63. | [`changed`](https://github.com/shencebebetterme/lean-safetensors/blob/7c426b87ef479026069ee4f9125c6ab824914205/SafeTensors/BF16Matrix.lean#L213) · [Run](PROJECTS.md#lean-safetensors) |
| [lean-dlpack](https://github.com/shencebebetterme/lean-dlpack/tree/a99baaabe0e45a766a0a267c6b5a302c10f1f343) | Check a CPU view and its ownership. Catch an incorrect transpose that stays in bounds. | [`same_reads`](https://github.com/shencebebetterme/lean-dlpack/blob/a99baaabe0e45a766a0a267c6b5a302c10f1f343/DLPack/Handoff.lean#L104) · [Run](PROJECTS.md#lean-dlpack) |
| [lean-mxfp4-convert](https://github.com/shencebebetterme/lean-mxfp4-convert/tree/b7f123321d0c1b7d7f24e9b47a570b13b7034541) | Compare a GPT-OSS gate/up file pair and check the exact affine map on finite BF16 inputs. | [`accepted_bf16`](https://github.com/shencebebetterme/lean-mxfp4-convert/blob/b7f123321d0c1b7d7f24e9b47a570b13b7034541/ModelConversion/Activation.lean#L49) · [Run](PROJECTS.md#lean-mxfp4-convert) |

### Inference & compilers

| Project | What you can check | Proof & example |
|---|---|---|
| [lean-stablehlo](https://github.com/shencebebetterme/lean-stablehlo/tree/99b9a33b6340ed4f934adfdef2a9f89c26ddcf0c) · Extended | Check that a deployment profile implies symbolic reshape, slice and broadcast constraints from a JAX export. | [`Request.same_reads`](https://github.com/shencebebetterme/lean-stablehlo/blob/99b9a33b6340ed4f934adfdef2a9f89c26ddcf0c/StableHLO/Profile.lean#L189) · [Run](PROJECTS.md#lean-stablehlo) |
| [lean-microscaling](https://github.com/shencebebetterme/lean-microscaling/tree/8672a562487d4cbe832f5152f710a57bfbd955ee) | Check each GGML MXFP4 × Q8_0 reduction prefix, even when the last word matches. | [`Capture.accepted`](https://github.com/shencebebetterme/lean-microscaling/blob/8672a562487d4cbe832f5152f710a57bfbd955ee/Microscaling/GGML/Replay.lean#L175) · [Run](PROJECTS.md#lean-microscaling) |
| [lean-quantization](https://github.com/shencebebetterme/lean-quantization/tree/92136b6727f4c9e7e29d3097522c65701ec7ac29) | Decide whether one TOSA rescale can reproduce a full measured INT8 table from ONNX and ORT. | [`word_at`](https://github.com/shencebebetterme/lean-quantization/blob/92136b6727f4c9e7e29d3097522c65701ec7ac29/Quantization/MeasuredTrace.lean#L101) · [Run](PROJECTS.md#lean-quantization) |
| [lean-quant-audit](https://github.com/shencebebetterme/lean-quant-audit/tree/fbb700c82e8a545f4a450b870c781e44f241e4f4) | Verify a stored U8 × S8 repair for all pairings and prove its total absolute residual is minimal. | [`verify_sound`](https://github.com/shencebebetterme/lean-quant-audit/blob/fbb700c82e8a545f4a450b870c781e44f241e4f4/DeploymentAudit/Plan.lean#L236) · [Run](PROJECTS.md#lean-quant-audit) |
| [lean-moe-routing](https://github.com/shencebebetterme/lean-moe-routing/tree/f24018ccf15d7c2c3e2326e0b2b201d465cdbac8) · Extended | Trace expert jobs through two Gloo AllToAll calls, undo the permutation and compare weighted outputs with a single-rank reference. | [`combined_exact`](https://github.com/shencebebetterme/lean-moe-routing/blob/f24018ccf15d7c2c3e2326e0b2b201d465cdbac8/Moe/Parallel.lean#L337) · [Run](PROJECTS.md#lean-moe-routing) |

### Wallets & Web3

| Project | What you can check | Proof & example |
|---|---|---|
| [lean-reorg](https://github.com/shencebebetterme/lean-reorg/tree/8e439b482414fc2dee23c989840d7202feb8c998) · New | Replay a fork, duplicate deliveries and a backfill. Compare the index with a rebuild from canonical logs. | [`recovery_sound`](https://github.com/shencebebetterme/lean-reorg/blob/8e439b482414fc2dee23c989840d7202feb8c998/Reorg/Recovery.lean#L171) · [Run](PROJECTS.md#lean-reorg) |
| [lean-wallet-calls](https://github.com/shencebebetterme/lean-wallet-calls/tree/7c11d2781c265675114b1943216f704dbf6b107d) · Extended | Check EIP-5792 capabilities, atomicRequired and fallback. Trace viem requests to Anvil calls, logs and rollbacks. | [`confirmed_atomic`](https://github.com/shencebebetterme/lean-wallet-calls/blob/7c11d2781c265675114b1943216f704dbf6b107d/Wallet/Evm.lean#L255) · [Run](PROJECTS.md#lean-wallet-calls) |
| [lean-erc7683](https://github.com/shencebebetterme/lean-erc7683/tree/ab5f2c94ada6a2982e3f25ba997ad26967bc734a) | Replay an ERC-7683 resolver order. This escrow model pays 101 and returns 9 only under the order constraints. | [`checked_accounting`](https://github.com/shencebebetterme/lean-erc7683/blob/ab5f2c94ada6a2982e3f25ba997ad26967bc734a/Intents/Check.lean#L65) · [Run](PROJECTS.md#lean-erc7683) |
| [lean-agent-payments](https://github.com/shencebebetterme/lean-agent-payments/tree/b2500a1cb320f191173dca551a3c958f5b65c515) | Replay AP2 and x402 checkout. Recover from a lost acknowledgement without issuing a second permit. | [`permit_once`](https://github.com/shencebebetterme/lean-agent-payments/blob/b2500a1cb320f191173dca551a3c958f5b65c515/Payments/Recovery.lean#L178) · [Run](PROJECTS.md#lean-agent-payments) |
| [lean-erc-vaults](https://github.com/shencebebetterme/lean-erc-vaults/tree/1ee6898df802dfd3ddeb975da28c4d6ab0b44b5e) · Extended | Replay an EVM vault policy for interest, management fees and performance fees. Check conservation and the high-water mark. | [`every_reading`](https://github.com/shencebebetterme/lean-erc-vaults/blob/1ee6898df802dfd3ddeb975da28c4d6ab0b44b5e/Vault/Accrual/Ledger.lean#L227) · [Run](PROJECTS.md#lean-erc-vaults) |
| [lean-eth-requests](https://github.com/shencebebetterme/lean-eth-requests/tree/cc4ef785b08e9edf1b1ad759827ab1b78c29bfc3) | Reconstruct Electra payloads from a local EVM capture and reject empty typed Prague requests. | [`payload_sound`](https://github.com/shencebebetterme/lean-eth-requests/blob/cc4ef785b08e9edf1b1ad759827ab1b78c29bfc3/Prague/Evidence.lean#L33) · [Run](PROJECTS.md#lean-eth-requests) |

### Implementation correctness

| Project | What you can check | Proof & example |
|---|---|---|
| [lean-crypto-tactics](https://github.com/shencebebetterme/lean-crypto-tactics/tree/a7aa78a741852d194e173ec69c8e1e6b222d63eb) | Read Clang’s shuffle mask and prove that every value crosses to the other eight-byte half. | [`check_iff`](https://github.com/shencebebetterme/lean-crypto-tactics/blob/a7aa78a741852d194e173ec69c8e1e6b222d63eb/CryptoAutomation/Shuffle.lean#L22) · [Run](PROJECTS.md#lean-crypto-tactics) |
| [lean-ml-dsa-codec](https://github.com/shencebebetterme/lean-ml-dsa-codec/tree/1fc776d7c3184afa87307752991aa765a600fa76) | Show that re-encoding a successfully parsed ML-DSA signature recovers every input byte. | [`canonical`](https://github.com/shencebebetterme/lean-ml-dsa-codec/blob/1fc776d7c3184afa87307752991aa765a600fa76/MlDsa/Rust.lean#L146) · [Run](PROJECTS.md#lean-ml-dsa-codec) |
| [lean-ml-kem-ntt](https://github.com/shencebebetterme/lean-ml-kem-ntt/tree/01326e63b2fca69f607035170e34a090504c33c7) | Compare recorded RustCrypto public bytes with two ML-KEM packing models. | [`both_encoders`](https://github.com/shencebebetterme/lean-ml-kem-ntt/blob/01326e63b2fca69f607035170e34a090504c33c7/MlKem/Object/PackingReplay.lean#L18) · [Run](PROJECTS.md#lean-ml-kem-ntt) |

<!-- end generated directory -->

## Run one route

Use Git, Bash, Python 3.11+, a C compiler and [Lean 4.35.0](lean-toolchain). Start in this repository. The commands below use a new workspace and public HTTPS clones. After the toolchain is installed and the repositories are cloned, the default checks run offline.

```sh
python3 factory.py list finetune
python3 factory.py --root ../work clone --https finetune
python3 factory.py --root ../work --jobs 1 demo finetune
```

Use a repository name, a route from **Reading routes**, a topic (`training`, `data`, `inference`, `web3` or `implementation`) or a release group (`new`, `extended` or `existing`). No selector means every project. A single route is listed in reading order. Use `--jobs 1` to run it in that order.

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

## Reproduce the portfolio

```sh
./scripts/reproduce.sh ../proof-run --https
```

Choose a fresh output directory. This command tests the hub, builds every [pin](projects.json), checks proof and example links, compares [eleven offline reports](evidence/README.md) byte for byte and runs every project's offline suite. It uses `--lean` for the two RustCrypto projects. Use `--local` to reuse clean sibling checkouts. The complete run targets Linux with standard command-line utilities, including `sha256sum`. No hosted workflow is required.

### Read the generated proof files offline

After the full run, package the checked inputs, proofs and counterexamples from a clean LeanFactory checkout.

```sh
python3 -m factory.bundle --run ../proof-run --out ../verified
```

Open `../verified/lean-proofs/index.html` locally. The bilingual reader shows the hypotheses, witness and conclusion of each case next to its input files and Lean source. The [packager](factory/bundle.py) also writes a ZIP with the checksums and evidence. For a run using `--local`, add `--root ..`. [Read what it verifies](evidence/README.md).

### Joint experiments

Seven experiments connect independent libraries. The [validation record](evidence/README.md) gives the scope of each check.

- [PyTorch training](integrations/README.md) · Both LoRA checkpoints passed the same probe, yet their losses were 3.121 and 3.984. Trace the difference from restored weights to a packed Llama batch.
- [Local Ethereum payments](integrations/README.md) · Both receipts reported success. Check the transfer logs to see why only 999 of the requested 1,000 units arrived on the second chain.

![Compare two LoRA heads at seven supervised positions](directory/preview-en.png)

- [Parquet to Arrow](examples/scan.md) checks that every child maps back to the selected file row and slot. One replay preserves all eight values but assigns four children to row 3 instead of 16.
- [Expert parallelism](examples/exchange.md) follows eight jobs across two Gloo ranks. Both endpoints agree on −5, but the expert should have returned −6. The [worker proof](examples/WorkerExchange.lean) also finds a wrong input masked by ReLU.
- [Chain reorganization](evidence/reorg.json) follows one Ganache transaction from block 3 to block 4. The synthetic wallet and payment checks accept both records. Only the second log belongs to the supplied canonical chain.
- [Training](examples/training.md) follows a merged LoRA projection through a checkpoint layout change and a packed sequence. It compares every causal event using exact arithmetic.
- [Wallets and orders](examples/settlement.md) matches the paid delivery to one call and one receipt. Changing the order ID by one leaves both records individually valid and breaks the match.
- [Expert routing](examples/README.md) follows a one-byte change through integer saturation, top-1 selection, dispatch and expert outputs. Open [index.html](index.html) locally to try it. The page can download an independent proof. Run `lean RouterCase.lean` to check it.

[![Wide, paired and repaired scores and selected experts](lab/route-en.png)](examples/README.md)

## What the audit establishes

The [audit](factory/audit.lean.in) checks each theorem's transitive axiom dependencies in the tracked library modules of the supported Lake layouts. It allows only `propext`, `Classical.choice` and `Quot.sound`. Counts include private and generated theorems. They exclude executable entrypoints, examples, tests and vendored dependencies. The joint proofs have separate records. Declaration counts do not measure coverage of a standard. See each project's README for assumptions and unverified boundaries.

For maintenance, run `./scripts/check.sh` after editing. [The validation notes](evidence/README.md) explain regeneration, optional integrations and browser checks.
