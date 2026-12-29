# Lean Portfolio

[中文黄页](README.zh-CN.md) · [Examples and commands](PROJECTS.md) · [Proof replays](evidence/README.md) · [Research directions (中文)](DIRECTIONS.zh-CN.md) · [Apache 2.0](LICENSE)

**Why does training loss jump from 3.121 to 3.984 when both LoRA checkpoints pass the same probe?** Trace the first mismatched weight through PyTorch DCP and a TRL-packed Llama batch. In a second example a successful viem receipt hides a one-unit shortfall. [Read both experiments](integrations/README.md) or [download the offline guide](https://github.com/shencebebetterme/lean-portfolio/archive/refs/heads/main.zip), unzip it and open [directory.html](directory.html).

[![Compare two LoRA heads at seven supervised positions](directory/preview-en.png)](https://github.com/shencebebetterme/lean-portfolio/archive/refs/heads/main.zip)

<!-- begin generated directory -->

Explore **24 independent Lean projects**. Joint proofs cover [training](examples/training.md), [wallets and orders](examples/settlement.md), and [expert routing](examples/README.md). Each project opens at the checked commit. Follow a theorem to its source or choose **Run** for an example, command and expected result.

The [L5 audit](evidence/README.md) covers 40 paths in 24 projects, including 16 [additional replays](evidence/profiles.json). The [reference](PROJECTS.md) lists each path’s assumptions, inputs and certificate command. You can also [recapture framework records](evidence/SOURCES.md).

## Reading routes

- **Recheck a packed Llama batch and a local ERC-20 delivery** · `replay`<br>[lora](https://github.com/shencebebetterme/lean-lora/tree/958f3220d787da78baba040b922064b3d786ccff) → [safetensors](https://github.com/shencebebetterme/lean-safetensors/tree/e12743b500bab53581501ebbebb59abaac7caff1) → [resharding](https://github.com/shencebebetterme/lean-resharding/tree/cae6772deed2d8537b8418984a0937ead5b42931) → [seq-packing](https://github.com/shencebebetterme/lean-seq-packing/tree/b954e609f5f86f77d7654e86680ff47a917c7f77) → [wallet-calls](https://github.com/shencebebetterme/lean-wallet-calls/tree/56d27992c702175073e4348d1801edaaa120acc0) → [erc7683](https://github.com/shencebebetterme/lean-erc7683/tree/d117d0cd8d96d31fc7f123c6e23c65f1b9df9439)
- **From gradient normalization to expert dispatch and return** · `parallel`<br>[seq-packing](https://github.com/shencebebetterme/lean-seq-packing/tree/b954e609f5f86f77d7654e86680ff47a917c7f77) → [collectives](https://github.com/shencebebetterme/lean-collectives/tree/a6560f293dd2f159ce8b1eb6dae21c5432d11f7c) → [moe-routing](https://github.com/shencebebetterme/lean-moe-routing/tree/1b55da7f4bec1f03bb88ac9588cb51d3936a5566)
- **Check row group pruning and then match results by ID** · `scan`<br>[parquet](https://github.com/shencebebetterme/lean-parquet/tree/d7409d3d741213cfa7847e04bffa8d962731dea3) → [apache-arrow](https://github.com/shencebebetterme/lean-apache-arrow/tree/a375c66c4a07b7a750b2895303c8b7109fb3f52d)
- **Start with a wrong address, then follow a token to an expert** · `start`<br>[ai-labs](https://github.com/shencebebetterme/lean-ai-labs/tree/d262cf83c90456449ac7bafe664464ced4383759) → [dlpack](https://github.com/shencebebetterme/lean-dlpack/tree/27c4b4b095608813eeaca165b0566a3f207de90a) → [moe-routing](https://github.com/shencebebetterme/lean-moe-routing/tree/1b55da7f4bec1f03bb88ac9588cb51d3936a5566)
- **Pack examples, merge a LoRA adapter and reload the checkpoint** · `finetune`<br>[seq-packing](https://github.com/shencebebetterme/lean-seq-packing/tree/b954e609f5f86f77d7654e86680ff47a917c7f77) → [lora](https://github.com/shencebebetterme/lean-lora/tree/958f3220d787da78baba040b922064b3d786ccff) → [resharding](https://github.com/shencebebetterme/lean-resharding/tree/cae6772deed2d8537b8418984a0937ead5b42931)
- **Follow a checkpoint through conversion, repair and routing** · `release`<br>[safetensors](https://github.com/shencebebetterme/lean-safetensors/tree/e12743b500bab53581501ebbebb59abaac7caff1) → [mxfp4-convert](https://github.com/shencebebetterme/lean-mxfp4-convert/tree/e5cc4aa63218b83cac869d3abfebf6686d23f7af) → [quant-audit](https://github.com/shencebebetterme/lean-quant-audit/tree/84115752e0b092d2825ec52550498cca8dfedb4e) → [moe-routing](https://github.com/shencebebetterme/lean-moe-routing/tree/1b55da7f4bec1f03bb88ac9588cb51d3936a5566)
- **Read wallet traces, orders and share accounting** · `ledger`<br>[wallet-calls](https://github.com/shencebebetterme/lean-wallet-calls/tree/56d27992c702175073e4348d1801edaaa120acc0) → [erc7683](https://github.com/shencebebetterme/lean-erc7683/tree/d117d0cd8d96d31fc7f123c6e23c65f1b9df9439) → [agent-payments](https://github.com/shencebebetterme/lean-agent-payments/tree/3aa769c524b6d03cdff7f883cd6a3ef109b03c08) → [reorg](https://github.com/shencebebetterme/lean-reorg/tree/2f5661f8282d3b4d9f6d41a8546f05c4d616c14e) → [erc-vaults](https://github.com/shencebebetterme/lean-erc-vaults/tree/7d6b5fc294c9186021085d73c98309c2faa2b207)
- **Go from finite tables to an implementation proof** · `source`<br>[crypto-tactics](https://github.com/shencebebetterme/lean-crypto-tactics/tree/dd063b95d8e9b47a1d501bbdfdd2bffaa7157df4) → [ml-dsa-codec](https://github.com/shencebebetterme/lean-ml-dsa-codec/tree/5a496bdff7cf75208bd3d501a5c75f6ae38bf463) → [ml-kem-ntt](https://github.com/shencebebetterme/lean-ml-kem-ntt/tree/c3de70ddcfd96cb2a8e6045a3eaceb2dfe70f225)

## Browse by topic

### Training & teaching

| Project | What you can check | Proof & example |
|---|---|---|
| [lean-collectives](https://github.com/shencebebetterme/lean-collectives/tree/a6560f293dd2f159ce8b1eb6dae21c5432d11f7c) · New | Check six Gloo operations across three ranks, including uneven AllToAll splits and per-element delivery. | [`accepted_semantics`](https://github.com/shencebebetterme/lean-collectives/blob/a6560f293dd2f159ce8b1eb6dae21c5432d11f7c/Collectives.lean#L504) · [Run](PROJECTS.md#lean-collectives) |
| [lean-ai-labs](https://github.com/shencebebetterme/lean-ai-labs/tree/d262cf83c90456449ac7bafe664464ced4383759) | Explore eight labs, from nine GPU address probes to a seeded gradient check on PyTorch FX data. | [`need_nine`](https://github.com/shencebebetterme/lean-ai-labs/blob/d262cf83c90456449ac7bafe664464ced4383759/MiniGPU/LowerBound.lean#L51) · [Run](PROJECTS.md#lean-ai-labs) |
| [lean-seq-packing](https://github.com/shencebebetterme/lean-seq-packing/tree/b954e609f5f86f77d7654e86680ff47a917c7f77) · Extended | Check TRL packing, Llama attention isolation and shifted supervision. Check the normalized DDP loss and all 64 probe gradients. | [`objective_equivalence`](https://github.com/shencebebetterme/lean-seq-packing/blob/b954e609f5f86f77d7654e86680ff47a917c7f77/Packing/SFT/Objective.lean#L115) · [Run](PROJECTS.md#lean-seq-packing) |
| [lean-lora](https://github.com/shencebebetterme/lean-lora/tree/958f3220d787da78baba040b922064b3d786ccff) | Check a PEFT LoRA merge in either weight layout. Exact outputs agree, but the FP16 example gives 6144 vs 6148. | [`accepts_iff_all_inputs`](https://github.com/shencebebetterme/lean-lora/blob/958f3220d787da78baba040b922064b3d786ccff/Lora/Merge.lean#L136) · [Run](PROJECTS.md#lean-lora) |
| [lean-resharding](https://github.com/shencebebetterme/lean-resharding/tree/cae6772deed2d8537b8418984a0937ead5b42931) · Extended | Check Hugging Face index routes and PyTorch DCP restore bytes. Match AdamW state by parameter name. | [`verify_byte`](https://github.com/shencebebetterme/lean-resharding/blob/cae6772deed2d8537b8418984a0937ead5b42931/Reshard/Dense.lean#L177) · [Run](PROJECTS.md#lean-resharding) |

### Data & weights

| Project | What you can check | Proof & example |
|---|---|---|
| [lean-parquet](https://github.com/shencebebetterme/lean-parquet/tree/d7409d3d741213cfa7847e04bffa8d962731dea3) · New | Check Parquet row group pruning under SQL null semantics. A timestamp range crosses midnight. | [`accepted_preserves_positions`](https://github.com/shencebebetterme/lean-parquet/blob/d7409d3d741213cfa7847e04bffa8d962731dea3/Parquet.lean#L220) · [Run](PROJECTS.md#lean-parquet) |
| [lean-apache-arrow](https://github.com/shencebebetterme/lean-apache-arrow/tree/a375c66c4a07b7a750b2895303c8b7109fb3f52d) | Compare Arrow results by ID. All four rows move but the predictions still match. | [`uniqueTake`](https://github.com/shencebebetterme/lean-apache-arrow/blob/a375c66c4a07b7a750b2895303c8b7109fb3f52d/Arrow/Replay.lean#L186) · [Run](PROJECTS.md#lean-apache-arrow) |
| [lean-safetensors](https://github.com/shencebebetterme/lean-safetensors/tree/e12743b500bab53581501ebbebb59abaac7caff1) | Check checkpoint bytes and locate BF16 weights whose INT8 magnitude changes from 64 to 63. | [`changed`](https://github.com/shencebebetterme/lean-safetensors/blob/e12743b500bab53581501ebbebb59abaac7caff1/SafeTensors/BF16Matrix.lean#L213) · [Run](PROJECTS.md#lean-safetensors) |
| [lean-dlpack](https://github.com/shencebebetterme/lean-dlpack/tree/27c4b4b095608813eeaca165b0566a3f207de90a) | Check a CPU view and its ownership. Catch an incorrect transpose that stays in bounds. | [`same_reads`](https://github.com/shencebebetterme/lean-dlpack/blob/27c4b4b095608813eeaca165b0566a3f207de90a/DLPack/Handoff.lean#L104) · [Run](PROJECTS.md#lean-dlpack) |
| [lean-mxfp4-convert](https://github.com/shencebebetterme/lean-mxfp4-convert/tree/e5cc4aa63218b83cac869d3abfebf6686d23f7af) | Compare a GPT-OSS gate/up file pair and check the exact affine map on finite BF16 inputs. | [`accepted_bf16`](https://github.com/shencebebetterme/lean-mxfp4-convert/blob/e5cc4aa63218b83cac869d3abfebf6686d23f7af/ModelConversion/Activation.lean#L49) · [Run](PROJECTS.md#lean-mxfp4-convert) |

### Inference & compilers

| Project | What you can check | Proof & example |
|---|---|---|
| [lean-stablehlo](https://github.com/shencebebetterme/lean-stablehlo/tree/d6d40d8276515fb05a810761f3de6b046d87fe55) · Extended | Check that a deployment profile implies symbolic reshape, slice and broadcast constraints from a JAX export. | [`Request.same_reads`](https://github.com/shencebebetterme/lean-stablehlo/blob/d6d40d8276515fb05a810761f3de6b046d87fe55/StableHLO/Profile.lean#L189) · [Run](PROJECTS.md#lean-stablehlo) |
| [lean-microscaling](https://github.com/shencebebetterme/lean-microscaling/tree/50a073d1b4421382bf1457f2d1a9a3611f726a3b) | Check each GGML MXFP4 × Q8_0 reduction prefix, even when the last word matches. | [`Capture.accepted`](https://github.com/shencebebetterme/lean-microscaling/blob/50a073d1b4421382bf1457f2d1a9a3611f726a3b/Microscaling/GGML/Replay.lean#L175) · [Run](PROJECTS.md#lean-microscaling) |
| [lean-quantization](https://github.com/shencebebetterme/lean-quantization/tree/80a0762caa76248488e14ea2bf269e8315626941) | Decide whether one TOSA rescale can reproduce a full measured INT8 table from ONNX and ORT. | [`word_at`](https://github.com/shencebebetterme/lean-quantization/blob/80a0762caa76248488e14ea2bf269e8315626941/Quantization/MeasuredTrace.lean#L101) · [Run](PROJECTS.md#lean-quantization) |
| [lean-quant-audit](https://github.com/shencebebetterme/lean-quant-audit/tree/84115752e0b092d2825ec52550498cca8dfedb4e) | Verify a stored U8 × S8 repair for all pairings and prove its total absolute residual is minimal. | [`verify_sound`](https://github.com/shencebebetterme/lean-quant-audit/blob/84115752e0b092d2825ec52550498cca8dfedb4e/DeploymentAudit/Plan.lean#L236) · [Run](PROJECTS.md#lean-quant-audit) |
| [lean-moe-routing](https://github.com/shencebebetterme/lean-moe-routing/tree/1b55da7f4bec1f03bb88ac9588cb51d3936a5566) · Extended | Trace expert jobs through two Gloo AllToAll calls, undo the permutation and compare weighted outputs with a single-rank reference. | [`combined_exact`](https://github.com/shencebebetterme/lean-moe-routing/blob/1b55da7f4bec1f03bb88ac9588cb51d3936a5566/Moe/Parallel.lean#L337) · [Run](PROJECTS.md#lean-moe-routing) |

### Wallets & Web3

| Project | What you can check | Proof & example |
|---|---|---|
| [lean-reorg](https://github.com/shencebebetterme/lean-reorg/tree/2f5661f8282d3b4d9f6d41a8546f05c4d616c14e) · New | Replay a fork, duplicate deliveries and a backfill. Compare the index with a rebuild from canonical logs. | [`recovery_sound`](https://github.com/shencebebetterme/lean-reorg/blob/2f5661f8282d3b4d9f6d41a8546f05c4d616c14e/Reorg/Recovery.lean#L171) · [Run](PROJECTS.md#lean-reorg) |
| [lean-wallet-calls](https://github.com/shencebebetterme/lean-wallet-calls/tree/56d27992c702175073e4348d1801edaaa120acc0) · Extended | Check EIP-5792 capabilities, atomicRequired and fallback. Trace viem requests to Anvil calls, logs and rollbacks. | [`confirmed_atomic`](https://github.com/shencebebetterme/lean-wallet-calls/blob/56d27992c702175073e4348d1801edaaa120acc0/Wallet/Evm.lean#L255) · [Run](PROJECTS.md#lean-wallet-calls) |
| [lean-erc7683](https://github.com/shencebebetterme/lean-erc7683/tree/d117d0cd8d96d31fc7f123c6e23c65f1b9df9439) | Replay an ERC-7683 resolver order. This escrow model pays 101 and returns 9 only under the order constraints. | [`checked_accounting`](https://github.com/shencebebetterme/lean-erc7683/blob/d117d0cd8d96d31fc7f123c6e23c65f1b9df9439/Intents/Check.lean#L65) · [Run](PROJECTS.md#lean-erc7683) |
| [lean-agent-payments](https://github.com/shencebebetterme/lean-agent-payments/tree/3aa769c524b6d03cdff7f883cd6a3ef109b03c08) | Replay AP2 and x402 checkout. Recover from a lost acknowledgement without issuing a second permit. | [`permit_once`](https://github.com/shencebebetterme/lean-agent-payments/blob/3aa769c524b6d03cdff7f883cd6a3ef109b03c08/Payments/Recovery.lean#L178) · [Run](PROJECTS.md#lean-agent-payments) |
| [lean-erc-vaults](https://github.com/shencebebetterme/lean-erc-vaults/tree/7d6b5fc294c9186021085d73c98309c2faa2b207) · Extended | Replay an EVM vault policy for interest, management fees and performance fees. Check conservation and the high-water mark. | [`every_reading`](https://github.com/shencebebetterme/lean-erc-vaults/blob/7d6b5fc294c9186021085d73c98309c2faa2b207/Vault/Accrual/Ledger.lean#L227) · [Run](PROJECTS.md#lean-erc-vaults) |
| [lean-eth-requests](https://github.com/shencebebetterme/lean-eth-requests/tree/22a67c9c13f231588c930cefdee2b6b5b156b5b6) | Reconstruct Electra payloads from a local EVM capture and reject empty typed Prague requests. | [`payload_sound`](https://github.com/shencebebetterme/lean-eth-requests/blob/22a67c9c13f231588c930cefdee2b6b5b156b5b6/Prague/Evidence.lean#L33) · [Run](PROJECTS.md#lean-eth-requests) |

### Implementation correctness

| Project | What you can check | Proof & example |
|---|---|---|
| [lean-crypto-tactics](https://github.com/shencebebetterme/lean-crypto-tactics/tree/dd063b95d8e9b47a1d501bbdfdd2bffaa7157df4) | Read Clang’s shuffle mask and prove that every value crosses to the other eight-byte half. | [`check_iff`](https://github.com/shencebebetterme/lean-crypto-tactics/blob/dd063b95d8e9b47a1d501bbdfdd2bffaa7157df4/CryptoAutomation/Shuffle.lean#L22) · [Run](PROJECTS.md#lean-crypto-tactics) |
| [lean-ml-dsa-codec](https://github.com/shencebebetterme/lean-ml-dsa-codec/tree/5a496bdff7cf75208bd3d501a5c75f6ae38bf463) | Show that re-encoding a successfully parsed ML-DSA signature recovers every input byte. | [`canonical`](https://github.com/shencebebetterme/lean-ml-dsa-codec/blob/5a496bdff7cf75208bd3d501a5c75f6ae38bf463/MlDsa/Rust.lean#L146) · [Run](PROJECTS.md#lean-ml-dsa-codec) |
| [lean-ml-kem-ntt](https://github.com/shencebebetterme/lean-ml-kem-ntt/tree/c3de70ddcfd96cb2a8e6045a3eaceb2dfe70f225) | Compare recorded RustCrypto public bytes with two ML-KEM packing models. | [`both_encoders`](https://github.com/shencebebetterme/lean-ml-kem-ntt/blob/c3de70ddcfd96cb2a8e6045a3eaceb2dfe70f225/MlKem/Object/PackingReplay.lean#L18) · [Run](PROJECTS.md#lean-ml-kem-ntt) |

<!-- end generated directory -->

## Run one route

Use Git, Bash, Python 3.11+, a C compiler and [Lean 4.35.0](lean-toolchain). Start in this repository. The commands below use a new workspace and public HTTPS clones. After the toolchain is installed and the repositories are cloned, the default checks run offline.

```sh
python3 factory.py list finetune
python3 factory.py --root ../work clone --https finetune
python3 factory.py --root ../work --jobs 1 demo finetune
```

Use a repository name, a route from the table above, a topic (`training`, `data`, `inference`, `web3` or `implementation`) or a release group (`new`, `extended` or `existing`). No selector means every project. A single route is listed in reading order. Use `--jobs 1` to run it in that order.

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

Choose a fresh output directory. This command tests the hub, builds every [pin](projects.json), checks proof and example links, compares [ten offline reports](evidence/README.md) byte for byte and runs every project's offline suite. It uses `--lean` for the two RustCrypto projects. Use `--local` to reuse clean sibling checkouts. The complete run targets Linux with standard command-line utilities, including `sha256sum`. No hosted workflow is required.

### Read the generated proof files offline

After the full run, package the checked inputs, proofs and counterexamples from a clean portfolio checkout.

```sh
python3 -m factory.bundle --run ../proof-run --out ../verified
```

Open `../verified/lean-proofs/index.html` locally. The bilingual reader shows the hypotheses, witness and conclusion of each case next to its input files and Lean source. The [packager](factory/bundle.py) also writes a ZIP with the checksums and evidence. For a run using `--local`, add `--root ..`. [Read what it verifies](evidence/README.md).

### Joint experiments

Seven experiments connect independent libraries. The [validation record](evidence/README.md) gives the scope of each check.

- [Restored training](integrations/README.md) compares PEFT output heads, DCP restore bytes and gradients on a packed batch, two CPU ranks and individual samples.
- [Payment effects](integrations/README.md) follows the same transaction on two local chains. Both calls request 1000 units. Only 999 arrive on the second chain.

- [Expert parallelism](examples/exchange.md) follows eight jobs across two Gloo ranks. Both endpoints agree on −5, but the expert should have returned −6. Ten certificate checks also expose a swapped job ID hidden by equal responses.
- [Chain reorganization](evidence/reorg.json) follows one Ganache transaction from block 3 to block 4. The synthetic wallet and payment checks accept both records. Only the second log belongs to the supplied canonical chain.
- [Training](examples/training.md) follows a merged LoRA projection through a checkpoint layout change and a packed sequence. It compares every causal event using exact arithmetic.
- [Wallets and orders](examples/settlement.md) matches the paid delivery to one call and one receipt. Changing the order ID by one leaves both records individually valid and breaks the match.
- [Expert routing](examples/README.md) follows a one-byte change through integer saturation, top-1 selection, dispatch and expert outputs. Open [index.html](index.html) locally to try it. The page can download an independent proof. Run `lean RouterCase.lean` to check it.

[![Wide, paired and repaired scores and selected experts](lab/route-en.png)](examples/README.md)

## What the audit establishes

The [audit](factory/audit.lean.in) checks each theorem's transitive axiom dependencies in the tracked library modules of the supported Lake layouts. It allows only `propext`, `Classical.choice` and `Quot.sound`. Counts include private and generated theorems. They exclude executable entrypoints, examples, tests and vendored dependencies. The joint proofs have separate records. Declaration counts do not measure coverage of a standard. See each project's README for assumptions and unverified boundaries.

For maintenance, run `./scripts/check.sh` after editing. [The validation notes](evidence/README.md) explain regeneration, optional integrations and browser checks.
