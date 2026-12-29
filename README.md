# Lean Portfolio

[中文黄页](README.zh-CN.md) · [Examples and commands](PROJECTS.md) · [Proof replays](evidence/README.md) · [Research directions (中文)](DIRECTIONS.zh-CN.md) · [Apache 2.0](LICENSE)

**Why does training loss jump from 3.121 to 3.984 when both LoRA checkpoints pass the same probe?** Trace the first mismatched weight through PyTorch DCP and a TRL-packed Llama batch. In a second example a successful viem receipt hides a one-unit shortfall. [Read both experiments](integrations/README.md) or [download the offline guide](https://github.com/shencebebetterme/lean-portfolio/archive/refs/heads/main.zip), unzip it and open [directory.html](directory.html).

[![Compare two LoRA heads at seven supervised positions](directory/preview-en.png)](https://github.com/shencebebetterme/lean-portfolio/archive/refs/heads/main.zip)

<!-- begin generated directory -->

Explore **24 independent Lean projects**. Joint proofs cover [training](examples/training.md), [wallets and orders](examples/settlement.md), and [expert routing](examples/README.md). Each project opens at the checked commit. Follow a theorem to its source or choose **Run** for an example, command and expected result.

## Reading routes

- **Recheck a packed Llama batch and a local ERC-20 delivery** · `replay`<br>[lora](https://github.com/shencebebetterme/lean-lora/tree/2440b53f886183afd0c0aa5fbded9b5e34cfcef4) → [safetensors](https://github.com/shencebebetterme/lean-safetensors/tree/ad8c72bbc45d9155fab1e6bb2e5a4d015ad98f32) → [resharding](https://github.com/shencebebetterme/lean-resharding/tree/b7c6b19c23743e6c135f1b636ffd075be9ce1afa) → [seq-packing](https://github.com/shencebebetterme/lean-seq-packing/tree/f683b1d27d9a5ab514bdf566a95797afd31eba9e) → [wallet-calls](https://github.com/shencebebetterme/lean-wallet-calls/tree/03863c797846a91dc1256088c254e9879e1966eb) → [erc7683](https://github.com/shencebebetterme/lean-erc7683/tree/5b8b0978c26f416aa09b3e07e1c3111b5401bc0a)
- **From gradient normalization to expert dispatch and return** · `parallel`<br>[seq-packing](https://github.com/shencebebetterme/lean-seq-packing/tree/f683b1d27d9a5ab514bdf566a95797afd31eba9e) → [collectives](https://github.com/shencebebetterme/lean-collectives/tree/a8795bda17b7d92183354ff49cd317f109af79d3) → [moe-routing](https://github.com/shencebebetterme/lean-moe-routing/tree/9691529fb3138c0881cd81b7399a6e767c94df5f)
- **Check row group pruning and then match results by ID** · `scan`<br>[parquet](https://github.com/shencebebetterme/lean-parquet/tree/b2c92434aeed64c4a3417876f69767e52be7996e) → [apache-arrow](https://github.com/shencebebetterme/lean-apache-arrow/tree/96947a5c10e0ac3f07822fca166af0af57b7e282)
- **Start with a wrong address, then follow a token to an expert** · `start`<br>[ai-labs](https://github.com/shencebebetterme/lean-ai-labs/tree/ddec1e7951b26320e1d7d94256e63846ae31e6ec) → [dlpack](https://github.com/shencebebetterme/lean-dlpack/tree/bc24607f0ff4c15b8fbbe6db9dc956db68373586) → [moe-routing](https://github.com/shencebebetterme/lean-moe-routing/tree/9691529fb3138c0881cd81b7399a6e767c94df5f)
- **Pack examples, merge a LoRA adapter and reload the checkpoint** · `finetune`<br>[seq-packing](https://github.com/shencebebetterme/lean-seq-packing/tree/f683b1d27d9a5ab514bdf566a95797afd31eba9e) → [lora](https://github.com/shencebebetterme/lean-lora/tree/2440b53f886183afd0c0aa5fbded9b5e34cfcef4) → [resharding](https://github.com/shencebebetterme/lean-resharding/tree/b7c6b19c23743e6c135f1b636ffd075be9ce1afa)
- **Follow a checkpoint through conversion, repair and routing** · `release`<br>[safetensors](https://github.com/shencebebetterme/lean-safetensors/tree/ad8c72bbc45d9155fab1e6bb2e5a4d015ad98f32) → [mxfp4-convert](https://github.com/shencebebetterme/lean-mxfp4-convert/tree/28c0c548601608b700dffde6c69e7c9c037223bf) → [quant-audit](https://github.com/shencebebetterme/lean-quant-audit/tree/87ad7cc9e0e500799b4b9714ab12a296ae9e048b) → [moe-routing](https://github.com/shencebebetterme/lean-moe-routing/tree/9691529fb3138c0881cd81b7399a6e767c94df5f)
- **Read wallet traces, orders and share accounting** · `ledger`<br>[wallet-calls](https://github.com/shencebebetterme/lean-wallet-calls/tree/03863c797846a91dc1256088c254e9879e1966eb) → [erc7683](https://github.com/shencebebetterme/lean-erc7683/tree/5b8b0978c26f416aa09b3e07e1c3111b5401bc0a) → [agent-payments](https://github.com/shencebebetterme/lean-agent-payments/tree/e809b365ff69dbd5a5b9d5009b689841844f954e) → [reorg](https://github.com/shencebebetterme/lean-reorg/tree/b8fbc6f7957a39811f9f69ea4f5da4bb8cebd838) → [erc-vaults](https://github.com/shencebebetterme/lean-erc-vaults/tree/42c70b13cd907595ad81131832e0b057145636ef)
- **Go from finite tables to an implementation proof** · `source`<br>[crypto-tactics](https://github.com/shencebebetterme/lean-crypto-tactics/tree/80bd3902a5379a50b438d66328c0f3707ede5fdf) → [ml-dsa-codec](https://github.com/shencebebetterme/lean-ml-dsa-codec/tree/4eec41f6f2059e4f4f1165deed1429eb821396c2) → [ml-kem-ntt](https://github.com/shencebebetterme/lean-ml-kem-ntt/tree/f5e8c42d8cdcb8823072af8d8e3401f8284c83d2)

## Browse by topic

### Training & teaching

| Project | What you can check | Proof & example |
|---|---|---|
| [lean-collectives](https://github.com/shencebebetterme/lean-collectives/tree/a8795bda17b7d92183354ff49cd317f109af79d3) · New | Check six Gloo operations across three ranks, including uneven AllToAll splits and per-element delivery. | [`accepted_transfer`](https://github.com/shencebebetterme/lean-collectives/blob/a8795bda17b7d92183354ff49cd317f109af79d3/Collectives.lean#L166) · [Run](PROJECTS.md#lean-collectives) |
| [lean-ai-labs](https://github.com/shencebebetterme/lean-ai-labs/tree/ddec1e7951b26320e1d7d94256e63846ae31e6ec) | Eight short labs. See why 512 GPU addresses need at least nine binary probes. | [`need_nine`](https://github.com/shencebebetterme/lean-ai-labs/blob/ddec1e7951b26320e1d7d94256e63846ae31e6ec/MiniGPU/LowerBound.lean#L51) · [Run](PROJECTS.md#lean-ai-labs) |
| [lean-seq-packing](https://github.com/shencebebetterme/lean-seq-packing/tree/f683b1d27d9a5ab514bdf566a95797afd31eba9e) · Extended | Check TRL packing, Llama attention isolation and shifted supervision. Compare DDP loss and gradients. | [`objective_equivalence`](https://github.com/shencebebetterme/lean-seq-packing/blob/f683b1d27d9a5ab514bdf566a95797afd31eba9e/Packing/SFT/Objective.lean#L115) · [Run](PROJECTS.md#lean-seq-packing) |
| [lean-lora](https://github.com/shencebebetterme/lean-lora/tree/2440b53f886183afd0c0aa5fbded9b5e34cfcef4) | Check a PEFT LoRA merge in either weight layout. Exact outputs agree, but the FP16 example gives 6144 vs 6148. | [`accepts_iff_all_inputs`](https://github.com/shencebebetterme/lean-lora/blob/2440b53f886183afd0c0aa5fbded9b5e34cfcef4/Lora/Merge.lean#L136) · [Run](PROJECTS.md#lean-lora) |
| [lean-resharding](https://github.com/shencebebetterme/lean-resharding/tree/b7c6b19c23743e6c135f1b636ffd075be9ce1afa) · Extended | Check Hugging Face index routes and PyTorch DCP restore bytes. Match AdamW state by parameter name. | [`verify_byte`](https://github.com/shencebebetterme/lean-resharding/blob/b7c6b19c23743e6c135f1b636ffd075be9ce1afa/Reshard/Dense.lean#L177) · [Run](PROJECTS.md#lean-resharding) |

### Data & weights

| Project | What you can check | Proof & example |
|---|---|---|
| [lean-parquet](https://github.com/shencebebetterme/lean-parquet/tree/b2c92434aeed64c4a3417876f69767e52be7996e) · New | Check Parquet row group pruning under SQL null semantics. A timestamp range crosses midnight. | [`accepted_preserves_scan`](https://github.com/shencebebetterme/lean-parquet/blob/b2c92434aeed64c4a3417876f69767e52be7996e/Parquet.lean#L164) · [Run](PROJECTS.md#lean-parquet) |
| [lean-apache-arrow](https://github.com/shencebebetterme/lean-apache-arrow/tree/96947a5c10e0ac3f07822fca166af0af57b7e282) | Compare Arrow results by ID. All four rows move but the predictions still match. | [`alignment`](https://github.com/shencebebetterme/lean-apache-arrow/blob/96947a5c10e0ac3f07822fca166af0af57b7e282/Arrow/Keyed.lean#L211) · [Run](PROJECTS.md#lean-apache-arrow) |
| [lean-safetensors](https://github.com/shencebebetterme/lean-safetensors/tree/ad8c72bbc45d9155fab1e6bb2e5a4d015ad98f32) | Check checkpoint bytes and locate BF16 weights whose INT8 magnitude changes from 64 to 63. | [`changed`](https://github.com/shencebebetterme/lean-safetensors/blob/ad8c72bbc45d9155fab1e6bb2e5a4d015ad98f32/SafeTensors/BF16Matrix.lean#L213) · [Run](PROJECTS.md#lean-safetensors) |
| [lean-dlpack](https://github.com/shencebebetterme/lean-dlpack/tree/bc24607f0ff4c15b8fbbe6db9dc956db68373586) | Check a CPU view and its ownership. Catch an incorrect transpose that stays in bounds. | [`every_read`](https://github.com/shencebebetterme/lean-dlpack/blob/bc24607f0ff4c15b8fbbe6db9dc956db68373586/DLPack/Exchange.lean#L80) · [Run](PROJECTS.md#lean-dlpack) |
| [lean-mxfp4-convert](https://github.com/shencebebetterme/lean-mxfp4-convert/tree/28c0c548601608b700dffde6c69e7c9c037223bf) | Verify GPT-OSS gate/up repacking preserves the exact affine map on finite BF16 inputs. | [`accepted_bf16`](https://github.com/shencebebetterme/lean-mxfp4-convert/blob/28c0c548601608b700dffde6c69e7c9c037223bf/ModelConversion/Activation.lean#L49) · [Run](PROJECTS.md#lean-mxfp4-convert) |

### Inference & compilers

| Project | What you can check | Proof & example |
|---|---|---|
| [lean-stablehlo](https://github.com/shencebebetterme/lean-stablehlo/tree/0d2bb3498c9cd3ab375d5350a267b07316dbc0da) · Extended | Check that a deployment profile implies symbolic reshape, slice and broadcast constraints from a JAX export. | [`Request.inputs`](https://github.com/shencebebetterme/lean-stablehlo/blob/0d2bb3498c9cd3ab375d5350a267b07316dbc0da/StableHLO/Profile.lean#L97) · [Run](PROJECTS.md#lean-stablehlo) |
| [lean-microscaling](https://github.com/shencebebetterme/lean-microscaling/tree/8a2569929a7d27fdabb7b46f2fc50120944d687f) | Bound the difference between two successful MXFP4 × Q8_0 reductions of the same blocks. | [`drift`](https://github.com/shencebebetterme/lean-microscaling/blob/8a2569929a7d27fdabb7b46f2fc50120944d687f/Microscaling/GGML/Reduce.lean#L165) · [Run](PROJECTS.md#lean-microscaling) |
| [lean-quantization](https://github.com/shencebebetterme/lean-quantization/tree/e5de9909e497565362a5014043924a3bdb13fd01) | Prove that a single modeled TOSA rescale cannot reproduce ONNX rounding at scale ½ for every INT8 input. | [`no_single_rescale`](https://github.com/shencebebetterme/lean-quantization/blob/e5de9909e497565362a5014043924a3bdb13fd01/Quantization/Obstruction.lean#L49) · [Run](PROJECTS.md#lean-quantization) |
| [lean-quant-audit](https://github.com/shencebebetterme/lean-quant-audit/tree/87ad7cc9e0e500799b4b9714ab12a296ae9e048b) | Verify a stored U8 × S8 repair for all pairings and prove its total absolute residual is minimal. | [`verify_sound`](https://github.com/shencebebetterme/lean-quant-audit/blob/87ad7cc9e0e500799b4b9714ab12a296ae9e048b/DeploymentAudit/Plan.lean#L236) · [Run](PROJECTS.md#lean-quant-audit) |
| [lean-moe-routing](https://github.com/shencebebetterme/lean-moe-routing/tree/9691529fb3138c0881cd81b7399a6e767c94df5f) · Extended | Trace expert jobs through two Gloo AllToAll calls, undo the permutation and compare weighted outputs with a single-rank reference. | [`combined_exact`](https://github.com/shencebebetterme/lean-moe-routing/blob/9691529fb3138c0881cd81b7399a6e767c94df5f/Moe/Parallel.lean#L165) · [Run](PROJECTS.md#lean-moe-routing) |

### Wallets & Web3

| Project | What you can check | Proof & example |
|---|---|---|
| [lean-reorg](https://github.com/shencebebetterme/lean-reorg/tree/b8fbc6f7957a39811f9f69ea4f5da4bb8cebd838) · New | Replay a fork, duplicate deliveries and a backfill. Compare the index with a rebuild from canonical logs. | [`recovery`](https://github.com/shencebebetterme/lean-reorg/blob/b8fbc6f7957a39811f9f69ea4f5da4bb8cebd838/Reorg/Model.lean#L83) · [Run](PROJECTS.md#lean-reorg) |
| [lean-wallet-calls](https://github.com/shencebebetterme/lean-wallet-calls/tree/03863c797846a91dc1256088c254e9879e1966eb) · Extended | Check EIP-5792 capabilities, atomicRequired and fallback. Trace viem requests to Anvil calls, logs and rollbacks. | [`confirmed_atomic`](https://github.com/shencebebetterme/lean-wallet-calls/blob/03863c797846a91dc1256088c254e9879e1966eb/Wallet/Evm.lean#L254) · [Run](PROJECTS.md#lean-wallet-calls) |
| [lean-erc7683](https://github.com/shencebebetterme/lean-erc7683/tree/5b8b0978c26f416aa09b3e07e1c3111b5401bc0a) | Replay an ERC-7683 resolver order. This escrow model pays 101 and returns 9 only under the order constraints. | [`checked_accounting`](https://github.com/shencebebetterme/lean-erc7683/blob/5b8b0978c26f416aa09b3e07e1c3111b5401bc0a/Intents/Check.lean#L48) · [Run](PROJECTS.md#lean-erc7683) |
| [lean-agent-payments](https://github.com/shencebebetterme/lean-agent-payments/tree/e809b365ff69dbd5a5b9d5009b689841844f954e) | Replay AP2 and x402 checkout. Recover from a lost acknowledgement without issuing a second permit. | [`permit_once`](https://github.com/shencebebetterme/lean-agent-payments/blob/e809b365ff69dbd5a5b9d5009b689841844f954e/Payments/Recovery.lean#L178) · [Run](PROJECTS.md#lean-agent-payments) |
| [lean-erc-vaults](https://github.com/shencebebetterme/lean-erc-vaults/tree/42c70b13cd907595ad81131832e0b057145636ef) · Extended | Replay an EVM vault policy for interest, management fees and performance fees. Check conservation and the high-water mark. | [`every_frame`](https://github.com/shencebebetterme/lean-erc-vaults/blob/42c70b13cd907595ad81131832e0b057145636ef/Vault/Accrual/Ledger.lean#L123) · [Run](PROJECTS.md#lean-erc-vaults) |
| [lean-eth-requests](https://github.com/shencebebetterme/lean-eth-requests/tree/16db986a4c34341e9855d50a67a7202b607c8d96) | Locate the first malformed Prague request and see how a type-only entry affects the commitment input. | [`first_fault`](https://github.com/shencebebetterme/lean-eth-requests/blob/16db986a4c34341e9855d50a67a7202b607c8d96/Prague/Diagnostics.lean#L57) · [Run](PROJECTS.md#lean-eth-requests) |

### Implementation correctness

| Project | What you can check | Proof & example |
|---|---|---|
| [lean-crypto-tactics](https://github.com/shencebebetterme/lean-crypto-tactics/tree/80bd3902a5379a50b438d66328c0f3707ede5fdf) | Turn a finite table check into a proof and test the first row where a bad claim fails. | [`range`](https://github.com/shencebebetterme/lean-crypto-tactics/blob/80bd3902a5379a50b438d66328c0f3707ede5fdf/CryptoAutomation/Table.lean#L10) · [Run](PROJECTS.md#lean-crypto-tactics) |
| [lean-ml-dsa-codec](https://github.com/shencebebetterme/lean-ml-dsa-codec/tree/4eec41f6f2059e4f4f1165deed1429eb821396c2) | Show that re-encoding a successfully parsed ML-DSA signature recovers every input byte. | [`canonical`](https://github.com/shencebebetterme/lean-ml-dsa-codec/blob/4eec41f6f2059e4f4f1165deed1429eb821396c2/MlDsa/Rust.lean#L146) · [Run](PROJECTS.md#lean-ml-dsa-codec) |
| [lean-ml-kem-ntt](https://github.com/shencebebetterme/lean-ml-kem-ntt/tree/f5e8c42d8cdcb8823072af8d8e3401f8284c83d2) | Check that the modeled ML-KEM multiplication routine agrees with its polynomial specification. | [`product_correct`](https://github.com/shencebebetterme/lean-ml-kem-ntt/blob/f5e8c42d8cdcb8823072af8d8e3401f8284c83d2/MlKem/Object/Refinement.lean#L74) · [Run](PROJECTS.md#lean-ml-kem-ntt) |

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

## Reproduce the portfolio

```sh
./scripts/reproduce.sh ../proof-run --https
```

Choose a fresh output directory. This command tests the hub, builds every [pin](projects.json), checks proof and example links, compares [eight reports](evidence/README.md) byte for byte and runs every project's offline suite. It uses `--lean` for the two RustCrypto projects. Use `--local` to reuse clean sibling checkouts. The complete run targets Linux with standard command-line utilities, including `sha256sum`. No hosted workflow is required.

Seven experiments connect independent libraries. The [validation record](evidence/README.md) gives the scope of each check.

- [Restored training](integrations/README.md) compares PEFT output heads, DCP restore bytes and gradients on a packed batch, two CPU ranks and individual samples.
- [Payment effects](integrations/README.md) follows the same transaction on two local chains. Both calls request 1000 units. Only 999 arrive on the second chain.

- [Expert parallelism](examples/exchange.md) follows eight jobs across two Gloo ranks. Both endpoints agree on −5, but the expert should have returned −6. Six certificates separate delivery errors from incorrect responses.
- [Chain reorganization](evidence/reorg.json) follows one Ganache transaction from block 3 to block 4. The synthetic wallet and payment checks accept both records. Only the second log belongs to the supplied canonical chain.
- [Training](examples/training.md) follows a merged LoRA projection through a checkpoint layout change and a packed sequence. It compares every causal event using exact arithmetic.
- [Wallets and orders](examples/settlement.md) matches the paid delivery to one call and one receipt. Changing the order ID by one leaves both records individually valid and breaks the match.
- [Expert routing](examples/README.md) follows a one-byte change through integer saturation, top-1 selection, dispatch and expert outputs. Open [index.html](index.html) locally to try it. The page can download an independent proof. Run `lean RouterCase.lean` to check it.

[![Wide, paired and repaired scores and selected experts](lab/route-en.png)](examples/README.md)

## What the audit establishes

The [audit](factory/audit.lean.in) checks each theorem's transitive axiom dependencies in the tracked library modules of the supported Lake layouts. It allows only `propext`, `Classical.choice` and `Quot.sound`. Counts include private and generated theorems. They exclude executable entrypoints, examples, tests and vendored dependencies. The joint proofs have separate records. Declaration counts do not measure coverage of a standard. See each project's README for assumptions and unverified boundaries.

For maintenance, run `./scripts/check.sh` after editing. [The validation notes](evidence/README.md) explain regeneration, optional integrations and browser checks.
