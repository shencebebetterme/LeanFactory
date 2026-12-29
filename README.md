# Lean Portfolio

[中文黄页](README.zh-CN.md) · [Examples and commands](PROJECTS.md) · [Proof replays](evidence/README.md) · [Research directions (中文)](DIRECTIONS.zh-CN.md) · [Apache 2.0](LICENSE)

**Can a wrong copy pass the first test?** Every weight gets written exactly once and the first prediction agrees. On the next token, the projection returns **−6.5 instead of −8**. [See the three-project proof](examples/training.md) or [download the offline guide](https://github.com/shencebebetterme/lean-portfolio/archive/refs/heads/main.zip). Unzip it and open [directory.html](directory.html) locally. Use the language switch for English.

[![The project directory showing the first supervised error in a restored projection](directory/preview-en.png)](https://github.com/shencebebetterme/lean-portfolio/archive/refs/heads/main.zip)

<!-- begin generated directory -->

Explore **21 independent Lean projects**. Joint proofs cover [training](examples/training.md), [wallets and orders](examples/settlement.md), and [expert routing](examples/README.md). Each project opens at the checked commit. Follow a theorem to its source or choose **Run** for an example, command and expected result.

## Reading routes

- **Start with a wrong address, then follow a token to an expert** · `start`<br>[ai-labs](https://github.com/shencebebetterme/lean-ai-labs/tree/4c1f2dc7a3ae1eebccdef65274d6b1e020d3227e) → [dlpack](https://github.com/shencebebetterme/lean-dlpack/tree/c742add9a1c9fc9d29d5ae0cb5897301df544469) → [moe-routing](https://github.com/shencebebetterme/lean-moe-routing/tree/a03dabbf1db480d0878d4504c966c22efe106fdc)
- **Pack examples, merge a LoRA adapter and reload the checkpoint** · `finetune`<br>[packing](https://github.com/shencebebetterme/lean-packing/tree/40dcd75c2bd843bf999dbeee76994bfb82c2f802) → [lora](https://github.com/shencebebetterme/lean-lora/tree/8672d04ab10740c70f4638162dc808b8775cea96) → [reshard](https://github.com/shencebebetterme/lean-reshard/tree/725b22ea4f2636a3c09579db333473e5e878832a)
- **Follow a checkpoint through conversion, repair and routing** · `release`<br>[safetensors](https://github.com/shencebebetterme/lean-safetensors/tree/1b64edc6dd2838f5bc3bee3d59a0d74caf87d2c5) → [mxfp4-convert](https://github.com/shencebebetterme/lean-mxfp4-convert/tree/25e2f4383f39c41ab51ebbb95c20ebd41390d9fe) → [quant-audit](https://github.com/shencebebetterme/lean-quant-audit/tree/6b4f5a4131ea8ff3b807cea388a33871bb00a807) → [moe-routing](https://github.com/shencebebetterme/lean-moe-routing/tree/a03dabbf1db480d0878d4504c966c22efe106fdc)
- **Read wallet traces, orders and share accounting** · `ledger`<br>[wallet](https://github.com/shencebebetterme/lean-wallet/tree/bae4f45a8aef89a80aba58b74dd02c41698d0629) → [intents](https://github.com/shencebebetterme/lean-intents/tree/222207204c40b384bba2683387e1d78ae1d270a9) → [agent-payments](https://github.com/shencebebetterme/lean-agent-payments/tree/5501a774bbc9aad4153cfcb392d9194a3593a262) → [erc-vaults](https://github.com/shencebebetterme/lean-erc-vaults/tree/7936bd2d533bdd9139b15c63b218673132c588af)
- **Go from finite tables to an implementation proof** · `source`<br>[crypto-automation](https://github.com/shencebebetterme/lean-crypto-automation/tree/4d69a254eb0b8d3fb7f4e559e0a9dcd013536c82) → [ml-dsa-codec](https://github.com/shencebebetterme/lean-ml-dsa-codec/tree/e6bac7889a4038b31dcdde55cb76b3a418100e12) → [ml-kem-ntt](https://github.com/shencebebetterme/lean-ml-kem-ntt/tree/a8ce5015f7f4da270cf409a3c4158a788dd3d18e)

## Browse by topic

### Training & teaching

| Project | What you can check | Proof & example |
|---|---|---|
| [lean-ai-labs](https://github.com/shencebebetterme/lean-ai-labs/tree/4c1f2dc7a3ae1eebccdef65274d6b1e020d3227e) | Eight short labs. See why 512 GPU addresses need at least nine binary probes. | [`need_nine`](https://github.com/shencebebetterme/lean-ai-labs/blob/4c1f2dc7a3ae1eebccdef65274d6b1e020d3227e/MiniGPU/LowerBound.lean#L51) · [Run](PROJECTS.md#lean-ai-labs) |
| [lean-packing](https://github.com/shencebebetterme/lean-packing/tree/40dcd75c2bd843bf999dbeee76994bfb82c2f802) · New | Check cu_seqlens, position resets, causal attention and shifted loss against separate unpadded samples. | [`packing_equivalence`](https://github.com/shencebebetterme/lean-packing/blob/40dcd75c2bd843bf999dbeee76994bfb82c2f802/Packing/Equivalence.lean#L58) · [Run](PROJECTS.md#lean-packing) |
| [lean-lora](https://github.com/shencebebetterme/lean-lora/tree/8672d04ab10740c70f4638162dc808b8775cea96) · New | Check a PEFT LoRA merge in either weight layout. Exact outputs agree, but the FP16 example gives 6144 vs 6148. | [`accepts_iff_all_inputs`](https://github.com/shencebebetterme/lean-lora/blob/8672d04ab10740c70f4638162dc808b8775cea96/Lora/Merge.lean#L136) · [Run](PROJECTS.md#lean-lora) |
| [lean-reshard](https://github.com/shencebebetterme/lean-reshard/tree/725b22ea4f2636a3c09579db333473e5e878832a) · New | Reconstruct checkpoint shards by global coordinate. Replay six PyTorch DCP reads from two writers to three readers. | [`checkRanks_local_reassembles`](https://github.com/shencebebetterme/lean-reshard/blob/725b22ea4f2636a3c09579db333473e5e878832a/Reshard/Distributed.lean#L72) · [Run](PROJECTS.md#lean-reshard) |

### Data & weights

| Project | What you can check | Proof & example |
|---|---|---|
| [lean-apache-arrow](https://github.com/shencebebetterme/lean-apache-arrow/tree/03ec77e92d0355669540bbee49064ad977bda4b6) | Compare Arrow results by ID. All four rows move but the predictions still match. | [`alignment`](https://github.com/shencebebetterme/lean-apache-arrow/blob/03ec77e92d0355669540bbee49064ad977bda4b6/Arrow/Keyed.lean#L211) · [Run](PROJECTS.md#lean-apache-arrow) |
| [lean-safetensors](https://github.com/shencebebetterme/lean-safetensors/tree/1b64edc6dd2838f5bc3bee3d59a0d74caf87d2c5) | Check checkpoint bytes and locate BF16 weights whose INT8 magnitude changes from 64 to 63. | [`changed`](https://github.com/shencebebetterme/lean-safetensors/blob/1b64edc6dd2838f5bc3bee3d59a0d74caf87d2c5/SafeTensors/BF16Matrix.lean#L213) · [Run](PROJECTS.md#lean-safetensors) |
| [lean-dlpack](https://github.com/shencebebetterme/lean-dlpack/tree/c742add9a1c9fc9d29d5ae0cb5897301df544469) | Check a CPU view and its ownership. Catch an incorrect transpose that stays in bounds. | [`every_read`](https://github.com/shencebebetterme/lean-dlpack/blob/c742add9a1c9fc9d29d5ae0cb5897301df544469/DLPack/Exchange.lean#L80) · [Run](PROJECTS.md#lean-dlpack) |
| [lean-mxfp4-convert](https://github.com/shencebebetterme/lean-mxfp4-convert/tree/25e2f4383f39c41ab51ebbb95c20ebd41390d9fe) | Verify GPT-OSS gate/up repacking preserves the exact affine map on finite BF16 inputs. | [`accepted_bf16`](https://github.com/shencebebetterme/lean-mxfp4-convert/blob/25e2f4383f39c41ab51ebbb95c20ebd41390d9fe/ModelConversion/Activation.lean#L49) · [Run](PROJECTS.md#lean-mxfp4-convert) |

### Inference & compilers

| Project | What you can check | Proof & example |
|---|---|---|
| [lean-stablehlo](https://github.com/shencebebetterme/lean-stablehlo/tree/7f0b4305106b8c9bcb384eb9efc404fb68674446) | Check static StableHLO rewrites. Find when a grouped-query attention layout selects the wrong head. | [`compatible_iff`](https://github.com/shencebebetterme/lean-stablehlo/blob/7f0b4305106b8c9bcb384eb9efc404fb68674446/StableHLO/GQA.lean#L117) · [Run](PROJECTS.md#lean-stablehlo) |
| [lean-microscaling](https://github.com/shencebebetterme/lean-microscaling/tree/3b2e745df3eb725bef56ff640f32a79d9219e107) | Bound the difference between two successful MXFP4 × Q8_0 reductions of the same blocks. | [`drift`](https://github.com/shencebebetterme/lean-microscaling/blob/3b2e745df3eb725bef56ff640f32a79d9219e107/Microscaling/GGML/Reduce.lean#L165) · [Run](PROJECTS.md#lean-microscaling) |
| [lean-quantization](https://github.com/shencebebetterme/lean-quantization/tree/8344cfbba8ccc2520caba4788a80451295a5ef85) | Prove that a single modeled TOSA rescale cannot reproduce ONNX rounding at scale ½ for every INT8 input. | [`no_single_rescale`](https://github.com/shencebebetterme/lean-quantization/blob/8344cfbba8ccc2520caba4788a80451295a5ef85/Quantization/Obstruction.lean#L49) · [Run](PROJECTS.md#lean-quantization) |
| [lean-quant-audit](https://github.com/shencebebetterme/lean-quant-audit/tree/6b4f5a4131ea8ff3b807cea388a33871bb00a807) | Verify a stored U8 × S8 repair for all pairings and prove its total absolute residual is minimal. | [`verify_sound`](https://github.com/shencebebetterme/lean-quant-audit/blob/6b4f5a4131ea8ff3b807cea388a33871bb00a807/DeploymentAudit/Plan.lean#L236) · [Run](PROJECTS.md#lean-quant-audit) |
| [lean-moe-routing](https://github.com/shencebebetterme/lean-moe-routing/tree/a03dabbf1db480d0878d4504c966c22efe106fdc) | Find the minimum expert capacity that prevents drops under bounded integer score changes. | [`robust_capacity_iff`](https://github.com/shencebebetterme/lean-moe-routing/blob/a03dabbf1db480d0878d4504c966c22efe106fdc/Moe/RobustCapacity.lean#L175) · [Run](PROJECTS.md#lean-moe-routing) |

### Wallets & Web3

| Project | What you can check | Proof & example |
|---|---|---|
| [lean-wallet](https://github.com/shencebebetterme/lean-wallet/tree/bae4f45a8aef89a80aba58b74dd02c41698d0629) · New | Check EIP-5792 capability negotiation, atomicRequired and fallback. Account for three calls across two receipts. | [`confirmed_attribution`](https://github.com/shencebebetterme/lean-wallet/blob/bae4f45a8aef89a80aba58b74dd02c41698d0629/Wallet/Audit.lean#L172) · [Run](PROJECTS.md#lean-wallet) |
| [lean-intents](https://github.com/shencebebetterme/lean-intents/tree/222207204c40b384bba2683387e1d78ae1d270a9) · New | Replay an ERC-7683 resolver order. This escrow model pays 101 and returns 9 only under the order constraints. | [`checked_accounting`](https://github.com/shencebebetterme/lean-intents/blob/222207204c40b384bba2683387e1d78ae1d270a9/Intents/Check.lean#L48) · [Run](PROJECTS.md#lean-intents) |
| [lean-agent-payments](https://github.com/shencebebetterme/lean-agent-payments/tree/5501a774bbc9aad4153cfcb392d9194a3593a262) | Replay AP2 and x402 checkout. Recover from a lost acknowledgement without issuing a second permit. | [`permit_once`](https://github.com/shencebebetterme/lean-agent-payments/blob/5501a774bbc9aad4153cfcb392d9194a3593a262/Payments/Recovery.lean#L178) · [Run](PROJECTS.md#lean-agent-payments) |
| [lean-erc-vaults](https://github.com/shencebebetterme/lean-erc-vaults/tree/7936bd2d533bdd9139b15c63b218673132c588af) · Extended | Track one ERC-7575 share token across two asset entries. Separate quantity conservation from rounding value at fixed prices. | [`every_frame`](https://github.com/shencebebetterme/lean-erc-vaults/blob/7936bd2d533bdd9139b15c63b218673132c588af/Vault/Multi/Accounting.lean#L226) · [Run](PROJECTS.md#lean-erc-vaults) |
| [lean-eth-requests](https://github.com/shencebebetterme/lean-eth-requests/tree/15bbf1a95b05a923cb984df86a4631a6bbd81953) | Locate the first malformed Prague request and see how a type-only entry affects the commitment input. | [`first_fault`](https://github.com/shencebebetterme/lean-eth-requests/blob/15bbf1a95b05a923cb984df86a4631a6bbd81953/Prague/Diagnostics.lean#L57) · [Run](PROJECTS.md#lean-eth-requests) |

### Implementation correctness

| Project | What you can check | Proof & example |
|---|---|---|
| [lean-crypto-automation](https://github.com/shencebebetterme/lean-crypto-automation/tree/4d69a254eb0b8d3fb7f4e559e0a9dcd013536c82) | Turn a finite table check into a proof and test the first row where a bad claim fails. | [`range`](https://github.com/shencebebetterme/lean-crypto-automation/blob/4d69a254eb0b8d3fb7f4e559e0a9dcd013536c82/CryptoAutomation/Table.lean#L10) · [Run](PROJECTS.md#lean-crypto-automation) |
| [lean-ml-dsa-codec](https://github.com/shencebebetterme/lean-ml-dsa-codec/tree/e6bac7889a4038b31dcdde55cb76b3a418100e12) | Show that re-encoding a successfully parsed ML-DSA signature recovers every input byte. | [`canonical`](https://github.com/shencebebetterme/lean-ml-dsa-codec/blob/e6bac7889a4038b31dcdde55cb76b3a418100e12/MlDsa/Rust.lean#L146) · [Run](PROJECTS.md#lean-ml-dsa-codec) |
| [lean-ml-kem-ntt](https://github.com/shencebebetterme/lean-ml-kem-ntt/tree/a8ce5015f7f4da270cf409a3c4158a788dd3d18e) | Check that the modeled ML-KEM multiplication routine agrees with its polynomial specification. | [`product_correct`](https://github.com/shencebebetterme/lean-ml-kem-ntt/blob/a8ce5015f7f4da270cf409a3c4158a788dd3d18e/MlKem/Object/Refinement.lean#L74) · [Run](PROJECTS.md#lean-ml-kem-ntt) |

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

Choose a fresh output directory. This command tests the hub, builds every [pin](projects.json), checks proof and example links, compares [five reports](evidence/README.md) byte for byte and runs every project's offline suite. It uses `--lean` for the two RustCrypto projects. Use `--local` to reuse clean sibling checkouts. The complete run targets Linux with standard command-line utilities, including `sha256sum`. No hosted workflow is required.

Three replayable examples connect independent libraries.

- [Training](examples/training.md) follows a merged LoRA projection through a checkpoint layout change and a packed sequence. It compares every causal event using exact arithmetic.
- [Wallets and orders](examples/settlement.md) matches the paid delivery to one call and one receipt. Changing the order ID by one leaves both records individually valid and breaks the match.
- [Expert routing](examples/README.md) follows a one-byte change through integer saturation, top-1 selection, dispatch and expert outputs. Open [index.html](index.html) locally to try it. The page can download an independent proof. Run `lean RouterCase.lean` to check it.

[![Wide, paired and repaired scores and selected experts](lab/route-en.png)](examples/README.md)

## What the audit establishes

The [audit](factory/audit.lean.in) checks each theorem's transitive axiom dependencies in the tracked library modules of the supported Lake layouts. It allows only `propext`, `Classical.choice` and `Quot.sound`. Counts include private and generated theorems. They exclude executable entrypoints, examples, tests and vendored dependencies. The joint proofs have separate records. Declaration counts do not measure coverage of a standard. See each project's README for assumptions and unverified boundaries.

For maintenance, run `./scripts/check.sh` after editing. [The validation notes](evidence/README.md) explain regeneration, optional integrations and browser checks.
