# Validation record · 验证记录

[Project reference](../PROJECTS.md) · [Version lock](../projects.json) · [English directory](../README.md) · [中文黄页](../README.zh-CN.md)

## Reproduce from public sources

```sh
./scripts/reproduce.sh ../proof-run --https
```

Run from the hub with a fresh output path. This clones the locked commits, builds each library, locates the actual proof declarations, executes the examples, replays three joint proofs and compares five deterministic records byte for byte. It saves the generated certificates in `case/` and the offline suite logs in `suites/`. All 21 projects run their own `scripts/check.sh`. The two RustCrypto packages use `--lean` to keep Cargo downloads out of the default run. The hub is audited separately to avoid a circular version pin.

在总仓库根目录执行以上命令，指定一个新目录。脚本公开克隆锁定的提交，构建各库，定位定理，重放演示和三条联合证明，逐字节核对五份报告，再运行全部 21 套离线测试。两个 RustCrypto 包使用 `--lean`。输出目录中的 `case/` 保存证书，`suites/` 保存各仓测试日志。总仓库的证明单独统计。

| Record · 报告 | Rechecked locally · 验证范围 |
|---|---|
| [coverage.json](coverage.json) | 500 tracked library modules and 16,273 theorem declarations, including private and generated lemmas. 全部定理的传递公理依赖检查，计数包含私有和自动生成的引理。 |
| [examples.json](examples.json) | 21 commands and six additional counterexamples. The runner checks exit status and any specified output fragment. 核对源码行、命令、退出码和指定输出片段。 |
| [gallery.json](gallery.json) | The [training proof](../examples/training.md) and its concrete case, two modules with 58 theorem declarations. The UI also displays recorded attention, rounding and wallet examples. [训练联合证明](../examples/training.zh-CN.md)及四张交互结果表。 |
| [settlement.json](settlement.json) | The [paid delivery proof](../examples/settlement.md), one module with 27 theorem declarations. The checker replayed 17 pairs and rejected 132 byte changes while both individual checks still passed. [钱包与订单](../examples/settlement.zh-CN.md)对账及交易归属。 |
| [handoff.json](handoff.json) | Nine modules in the [router replay](../examples/README.md). Swapping in a separately valid certificate fails the checkpoint comparison. [专家路由联测](../examples/README.zh-CN.md)拒绝独立有效但与本次权重不符的证书。 |

Counts are about declarations in these files. For the exact domain of a theorem, follow its source link. The browser, Python adapters, external implementations and their inputs have separate tests. Those tests do not extend the theorem to a deployed system.

声明数量无法衡量标准覆盖率。浏览器、Python 适配器、外部实现与实际输入另做测试。具体适用范围和依赖的假设见各仓的定理与说明。

## Training and Web3 comparisons · 训练与 Web3 对照

The following comparisons ran locally on 2026-12-29 at the pinned revisions. Each optional backend ran in its own environment. The commands and dependency versions are documented in each linked project. No funds moved and no live wallet, hosted deployment or external blockchain was used.

以下对照按锁定版本分别执行。三套 CPU 环境单独安装依赖，Web3 对照只用模拟调用和本地 EVM。可选集成步骤不在默认离线套件内。

| Project | Default tests | Optional comparison | Scope |
|---|---|---|---|
| [Checkpoint Resharding](../PROJECTS.md#lean-resharding) | 14,630 small layouts and 97 damaged plans | PyTorch 2.10 CPU/Gloo, 1,516 plans and 7,687 reads matched field by field. Two writers to three readers restored 35 values. | Complete rectangular partitions, immutable source values. |
| [Sequence Packing](../PROJECTS.md#lean-seq-packing) | 511 ordered partitions and 5,621 mutations | Transformers 4.57.3 and PyTorch 2.8.0 matched 127 CPU traces, with attention and loss comparisons including gradients. | Full unpadded next-token supervision. No GPU execution guarantee. |
| [LoRA](../PROJECTS.md#lean-lora) | 160 exact rational cases, 480 mutated claims and seven generated certificates | PEFT 0.22.0 reproduced four projections. For one FP16 probe, merging first gave 6144, the separate branch gave 6148 and exact arithmetic gave 6147. | Fixed bias, evaluation mode. The exact proof does not assume floating-point reassociation. |
| [Wallet Calls](../PROJECTS.md#lean-wallet-calls) | Eight fixtures and 1,947 generated records | viem stub with eight native traces and six two-call fallback combinations. | Host-supplied journal and upgrade evidence. |
| [ERC-7683 Intents](../PROJECTS.md#lean-erc7683) | 4,681 short event sequences and 234 numeric combinations | viem matched six fixtures and 35 ABI request/response pairs. | One order and a prefunded escrow, with externally established finality. |
| [Vaults](../PROJECTS.md#lean-erc-vaults) | 4,165 ERC-7575 histories and 20,504 calls. Rejected 48 malformed inputs and 20 modified transcripts. | 113 local EVM calls including 24 reverts. The nine-step example retained 12 units of rounding value. | External share token, direct owner exits. Fixed positive prices are needed for the cross-asset value statement. |
| [Directory](../tests/directory.cjs) | The offline checks independently recompute the two projection paths and all 256 rounding results. | Chromium verified seven viewport widths, both languages, command copying, keyboard controls, all project links and 296 displayed cases. | Display of recorded Lean results, without browser-side execution of Lean. |

## Other recorded comparisons

The observations below were recorded before the license-only commits. The earlier vault row describes ERC-7887. See the table above for ERC-7575. Project-level comparisons are scoped to the specific inputs and backends shown.

以下记录来自单独添加许可证之前的对照实验。金库旧记录针对 ERC-7887，ERC-7575 结果见上表。

| Experiment | Observation | Boundary |
|---|---|---|
| [GPT-OSS projection](https://github.com/shencebebetterme/lean-mxfp4-convert/blob/28c0c548601608b700dffde6c69e7c9c037223bf/examples/gpt_oss.json) | Converted and recovered 16,588,800 coefficients of layer 0, expert 0. Injecting the wrong scale layout changed 236,900 bytes. The Safetensors 0.8.0 check round-tripped all six fields of the test fixture. | A single projection and a specified layout. The incorrect layout was injected locally. |
| [DLPack](https://github.com/shencebebetterme/lean-dlpack/blob/bc24607f0ff4c15b8fbbe6db9dc956db68373586/tests/numpy_diff.py) | NumPy 2.2.3 transferred 910 capsules with 14 dtypes and 10,780 address comparisons. | Host-supplied CPU allocation bounds. Native deleter behavior is outside the proof. |
| [Deployment](https://github.com/shencebebetterme/lean-quant-audit/blob/87ad7cc9e0e500799b4b9714ab12a296ae9e048b/scripts/replay_quantization.py) | Six ONNX tests passed. Stored oneDNN prefill and decode increments matched after repair under all 24 primary orders. The MLAS comparison matched 2,002 recorded rows. | Local contributions from captured traces. Runtime fusion and kernel selection depend on the backend. |
| [Routing](https://github.com/shencebebetterme/lean-moe-routing/blob/17709e7dafcd98d0a5112b86d830fdf0bfa07dd5/examples/onnx.json) | ONNX Runtime 1.24.4 CPU with optimizations both on and off and NumPy 2.4.3 matched 40 traces, 650 tokens and 2,470 assignments. | Integer scores and supplied responses. The error box is an input assumption. |
| [GGML](https://github.com/shencebebetterme/lean-microscaling/blob/8a2569929a7d27fdabb7b46f2fc50120944d687f/Microscaling/GGML/README.md) | 2,781 finite prefixes matched the pinned generic CPU path. A separate explicit FMA variant matched 2,782. A scale sweep covered 63,488 finite binary16 encodings. | The two paths model different rounding schedules. Neither result certifies a deployed binary. |
| [Payments](https://github.com/shencebebetterme/lean-agent-payments/blob/e809b365ff69dbd5a5b9d5009b689841844f954e/docs/durable.md) | The SQLite comparison covered 300 histories, 4,629 steps and six process exits. The SDK replay for recovery covered 66 histories and 4,857 events. | Synthetic requests, simulated settlement, trusted log and atomic receiver-side deduplication. |
| [Vaults](https://github.com/shencebebetterme/lean-erc-vaults/blob/e3bea58dc6956408bee24e02692bdebd50f62761/docs/cancellation.md) | The ERC-7887 comparison covered 4,195 histories. The local Centrifuge v3.3.0 EVM run matched 130 calls, including 42 reverts. | Zero request ID and 1:1 rates, with local substitutes for external services. |
| [AI Labs](https://github.com/shencebebetterme/lean-ai-labs/blob/ddec1e7951b26320e1d7d94256e63846ae31e6ec/tests/reference.py) | Independent Python computations matched 2,647 sample rows. The suite checked 18 guides and eight bilingual Lean snippets. | The browser replays saved examples. Each lesson states its own simplified model. |
| [Router lab](../tests/browser.cjs) | Five viewport widths and both languages passed. The browser exercised 392,448 score cases and downloaded two Lean proofs. Both compiled. Changing the claimed winner caused a rejection. | JavaScript evaluates the display formulas. The downloaded Lean file checks its concrete row independently. |

## Maintenance · 维护

After reviewing a deliberate pin change, edit [the lock](../projects.json) and [reader metadata](../factory/guide.py). Generate fresh reports before replacing any evidence. The commands assume all selected repositories are present at their clean pins. Output files and directories must be new.

审核版本变更后，更新版本锁和项目说明。先在新目录生成报告并检查差异，再替换存档。运行以下命令前，确保工作目录包含所有锁定版本且没有未提交修改。

```sh
mkdir ../next-records
python3 factory.py --root ../work check --report ../next-records/coverage.json
python3 factory.py --root ../work demo --report ../next-records/examples.json
python3 -m factory.handoff --root ../work --out ../next-records/case > ../next-records/handoff.json
python3 -m factory.gallery --root ../work --out ../next-records/gallery.json
python3 -m factory.settlement --root ../work --out ../next-records/settlement.json
```

After installing the reviewed JSON files in `evidence/`, run the following from the hub. The two Node checks use `playwright-core` and a local Chromium executable specified by `CHROMIUM`. Pass `--previews` to the directory check to refresh the illustrated README headers. The PyYAML check inspects all 15 workflow files across the 22 repositories locally. Only manual dispatch is enabled.

将审核过的五份 JSON 文件放入 `evidence/` 后，以下命令可重建并核验文档、库链接和浏览器交互。浏览器测试依赖 `playwright-core` 和 `CHROMIUM` 指定的可执行程序。黄页测试加 `--previews` 可重绘中英文首页预览图。PyYAML 在本地核对 22 个仓库的 15 份工作流，确认只有手动触发入口。

```sh
python3 -m factory.catalog
python3 -m factory.render
./scripts/check.sh
python3 -m factory.validate_tree ../work --yaml
node tests/directory.cjs
node tests/browser.cjs
```
