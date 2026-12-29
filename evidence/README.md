# Validation record · 验证记录

[Project reference](../PROJECTS.md) · [Version lock](../projects.json) · [English directory](../README.md) · [中文黄页](../README.zh-CN.md)

## Reproduce from public sources

```sh
./scripts/reproduce.sh ../proof-run --https
```

Run from the hub with a fresh output path. This clones the locked commits, builds each library, locates the actual proof declarations, executes the examples, replays six joint proofs and a fork comparison, then compares eight deterministic records byte for byte. It saves the router certificates in `case/` and the offline suite logs in `suites/`. All 24 projects run their own `scripts/check.sh`. The two RustCrypto packages use `--lean` to keep Cargo downloads out of the default run. The hub is audited separately to avoid a circular version pin.

在总仓库根目录执行以上命令，指定一个新目录。脚本公开克隆锁定的提交，构建各库，定位定理，重放演示和六条联合证明及分叉对照，逐字节核对八份报告，再运行全部 24 套离线测试。两个 RustCrypto 包使用 `--lean`。输出目录中的 `case/` 保存路由证书，`suites/` 保存各仓测试日志。总仓库的证明单独统计。

| Record · 报告 | Rechecked locally · 验证范围 |
|---|---|
| [coverage.json](coverage.json) | 536 tracked library modules and 17,236 theorem declarations, including private and generated lemmas. 全部定理的传递公理依赖检查，计数包含私有和自动生成的引理。 |
| [examples.json](examples.json) | 27 examples and 14 additional counterexamples. The runner checks exit status and any specified output fragment. 核对源码行、命令、退出码和指定输出片段。 |
| [gallery.json](gallery.json) | The [training proof](../examples/training.md) and its concrete case, two modules with 58 theorem declarations. The UI also displays recorded attention, rounding and wallet examples. [训练联合证明](../examples/training.zh-CN.md)及四张交互结果表。 |
| [settlement.json](settlement.json) | The [paid delivery proof](../examples/settlement.md), one module with 27 theorem declarations. The checker replayed 17 pairs and rejected 132 byte changes while both individual checks still passed. [钱包与订单](../examples/settlement.zh-CN.md)对账及交易归属。 |
| [handoff.json](handoff.json) | Nine modules in the [router replay](../examples/README.md). Swapping in a separately valid certificate fails the checkpoint comparison. [专家路由联测](../examples/README.zh-CN.md)拒绝独立有效但与本次权重不符的证书。 |
| [exchange.json](exchange.json) | [Expert dispatch](../examples/exchange.md) with six certificates, two modules and 24 declarations. [联合通信证明](../examples/exchange.zh-CN.md)核对收发和专家结果。 |
| [implementation.json](implementation.json) | Two [integration proofs](../integrations/README.md), six training cases and six wallet cases. [实测指南](../integrations/README.zh-CN.md)涵盖八个模块、200 条含自动生成引理的定理声明和原始文件摘要。可另行复查[完整 EVM 确认及请求编码](../examples/EvmEnvelope.lean)。 |
| [reorg.json](reorg.json) | Re-mined Ganache transaction in synthetic wallet and x402 messages. 两次都能确认，只有第 4 块的日志属于给定规范链。 |

Counts are about declarations in these files. For the exact domain of a theorem, follow its source link. The browser, Python adapters, external implementations and their inputs have separate tests. Those tests do not extend the theorem to a deployed system.

声明数量无法衡量标准覆盖率。浏览器、Python 适配器、外部实现与实际输入另做测试。具体适用范围和依赖的假设见各仓的定理与说明。

## Three implementation comparisons · 三项实现对照

These local runs used public clones at the locked revisions. The default suite rechecks serialized evidence. The [optional setup](../integrations/SETUP.md) regenerates it with the original CPU and Anvil implementations. Resharding also runs its independent optimizer suite during the portfolio replay.

本地实测使用公开克隆的锁定版本。默认脚本离线核对样例和证书，同时运行独立的优化器套件。可选步骤重新运行框架，采集原始执行记录。

| Reader · 入口 | Actual runs · 实际执行 | What the result assumes · 适用范围 |
|---|---|---|
| [Hugging Face → DCP](https://github.com/shencebebetterme/lean-resharding/blob/b7c6b19c23743e6c135f1b636ffd075be9ce1afa/docs/hugging-face.md) · [中文](https://github.com/shencebebetterme/lean-resharding/blob/b7c6b19c23743e6c135f1b636ffd075be9ce1afa/docs/hugging-face.zh-CN.md) | Hub 1.6.0, safetensors 0.7.0 and PyTorch 2.10.0 CPU. Three ranks, five indexed tensors, three requested. 85 observed words and 160 individual byte edits. 另一个两进程样例覆盖九种类型，保留 NaN 载荷和正负零。 | Dense whole weights per file and no casts. DCP still read the correct bytes after two index paths were swapped. 检查器单独核对物理文件和索引。 |
| [TRL → Llama → Gloo](https://github.com/shencebebetterme/lean-seq-packing/blob/f683b1d27d9a5ab514bdf566a95797afd31eba9e/docs/SFT.md) · [中文](https://github.com/shencebebetterme/lean-seq-packing/blob/f683b1d27d9a5ab514bdf566a95797afd31eba9e/docs/SFT.zh-CN.md) | TRL 0.26.2, Transformers 4.57.3 and PyTorch 2.8.0 CPU. 28 model runs, eight negative controls. 全 1 掩码使 21 个参数张量的梯度全部改变。双进程与逐样本计算的最大梯度差为 3.35e−8。 | Eager CPU attention, no dropout or cache. The TRL compatibility warning remains visible. 只核对被观测的可见范围、掩码和归一化，不外推至其他后端。 |
| [viem → Anvil](https://github.com/shencebebetterme/lean-wallet-calls/blob/03863c797846a91dc1256088c254e9879e1966eb/integration/evm/README.md) · [中文](https://github.com/shencebebetterme/lean-wallet-calls/blob/03863c797846a91dc1256088c254e9879e1966eb/integration/evm/README.zh-CN.md) | viem 2.58.15, solc-js 0.8.35, OpenZeppelin 5.6.1 and Anvil 1.7.1. 37 local adapter batches and 28 SDK fallback batches, 138 transactions in total, plus three no-send checks. 另有 568 处变异测试。 | Test provider for native batches and real SDK fallback decisions. Anvil returned −32602, the SDK retried and the local policy rejected the retry. 记录执行与策略许可分别核对。 |

The [joint training case](../examples/ResumeCases.lean) uses its own smaller one-layer Llama. It compares 544 logits across two heads and 12 gradient tensors per head in the second, two-rank batch. The maximum absolute difference between the independently recomputed output gradient and the DDP result is 5.66e−8 or less. The [payment case](../examples/EvmCases.lean) uses two separate destination worlds and one trusted local settlement. No public chain or private credentials were involved.

组合实验另用单层 Llama，两个输出层的 544 个 logits 都可复查。第二批每个模型核对 12 个梯度张量。钱包反例在两条本地链重放相同交易，只将足额交付的结果转给本地结算合约。详情见[实测与证明边界](../integrations/README.zh-CN.md)。离线黄页用 Chromium 在七种宽度和两种语言下检查，覆盖 305 个交互位置，包含七处监督损失和两条链的到账结果。

## Eight checks with replayable certificates · 八项新增验证

**L5** here requires definitions and proofs, executable counterexamples, real framework or standard records, differential or historical cases, and a CLI with tested exit codes and a kernel-replayable certificate. The rating applies only to the stated model. A certificate checks decoded values. It cannot authenticate the capture or extend a theorem to the backend.

这里的 **L5** 依次要求定义与证明、可执行反例、真实框架或标准记录、差分或历史案例，以及带退出码和 Lean 内核证书的命令行。评级限定于下列模型。证书核对解码后的值，采集真实性与后端实现另行判断。各项目链接给出锁定版本的命令和反例。

| Scope · 范围 | Local evidence · 实测 | Trusted boundary · 可信边界 |
|---|---|---|
| [AdamW](../PROJECTS.md#lean-resharding) L5 | PyTorch DCP and positional loads, 12 cases. All five mismatches changed the next step. 同形重排导致的五次错配全部检出。 | Trusted names, layout and complete state, same gradient, inputs, RNG and arithmetic. 逻辑分片，未证明分布式 I/O 或浮点实现。 |
| [Collectives](../PROJECTS.md#lean-collectives) L5 | Six Gloo operations, 216 rounds across 2–4 processes. 六种通信及 42 次元素篡改。 | One completed group, ordered int32/64 buffers, no intermediate overflow. 信任记录完整与组身份，未验证活性。 |
| [Log recovery](../PROJECTS.md#lean-reorg) L5 | Ganache fork replay and 246 differential cases. 同一交易在分叉前后重复入链，脚本注入移除通知和断线。 | Correct retained prefix and complete ordered canonical logs. 不验证共识、最终性或收据包含性。 |
| [Pruning](../PROJECTS.md#lean-parquet) L5 | Four DataFusion 55.0.0 losses at midnight and 228 DuckDB comparisons. 复现 #26451，跳组决策由样例模拟。 | Trusted PyArrow decoding of one int64 or timezone-free timestamp column. 单列快照，未提取引擎内部执行计划。 |
| [DDP](../PROJECTS.md#lean-seq-packing) L5 | Two Gloo ranks against a single CPU reference, including empty and short windows. 核对监督掩码、损失和梯度。 | Fixed token contributions, exact arithmetic and linear averaging. 不验证自动微分、裁剪或优化器。 |
| [Dynamic shapes](../PROJECTS.md#lean-stablehlo) L5 | 105 JAX shapes. 12 matched NumPy, 93 rejected. 反例 `[1,9]` 不满足整除条件。 | Extracted JAX reshape, broadcast and prefix slice template on arithmetic grids. 信任导出约束提取和部署端执行。 |
| [Accrual](../PROJECTS.md#lean-erc-vaults) L5 | 114 local EVM settlements, 18 reverts and 1,200 rational comparisons. 高水位、舍入和重复计费检查。 | Custom fixed-share policy, supplied time and loss. 不是 ERC 强制计费规则，未验证字节码。 |
| [Expert parallelism](../PROJECTS.md#lean-moe-routing) L5 | 13 two-process Gloo cases and 21 mutations. 双向分发与合并结果对照单机。 | Trusted dense scores, gates and responses, exact integer operations. 传输任务编号与标量结果，未验证浮点专家内核。 |

## Earlier training and Web3 comparisons · 先前的训练与 Web3 对照

The following comparisons ran locally on 2026-12-29 at the earlier revisions. Each optional backend ran in its own environment. The commands and dependency versions are documented in each linked project. No funds moved and no live wallet, hosted deployment or external blockchain was used.

以下对照按当时版本分别执行。三套 CPU 环境单独安装依赖，Web3 对照只用模拟调用和本地 EVM。可选集成步骤不在默认离线套件内。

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
| [Routing](https://github.com/shencebebetterme/lean-moe-routing/blob/9691529fb3138c0881cd81b7399a6e767c94df5f/examples/onnx.json) | ONNX Runtime 1.24.4 CPU with optimizations both on and off and NumPy 2.4.3 matched 40 traces, 650 tokens and 2,470 assignments. | Integer scores and supplied responses. The error box is an input assumption. |
| [GGML](https://github.com/shencebebetterme/lean-microscaling/blob/8a2569929a7d27fdabb7b46f2fc50120944d687f/Microscaling/GGML/README.md) | 2,781 finite prefixes matched the pinned generic CPU path. A separate explicit FMA variant matched 2,782. A scale sweep covered 63,488 finite binary16 encodings. | The two paths model different rounding schedules. Neither result certifies a deployed binary. |
| [Payments](https://github.com/shencebebetterme/lean-agent-payments/blob/e809b365ff69dbd5a5b9d5009b689841844f954e/docs/durable.md) | The SQLite comparison covered 300 histories, 4,629 steps and six process exits. The SDK replay for recovery covered 66 histories and 4,857 events. | Synthetic requests, simulated settlement, trusted log and atomic receiver-side deduplication. |
| [Vaults](https://github.com/shencebebetterme/lean-erc-vaults/blob/42c70b13cd907595ad81131832e0b057145636ef/docs/cancellation.md) | The ERC-7887 comparison covered 4,195 histories. The local Centrifuge v3.3.0 EVM run matched 130 calls, including 42 reverts. | Zero request ID and 1:1 rates, with local substitutes for external services. |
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
python3 -m factory.exchange --root ../work --out ../next-records/exchange.json
python3 -m factory.implementation --root ../work --out ../next-records/implementation.json
python3 ../work/lean-reorg/scripts/bridge.py | python3 -m json.tool > ../next-records/reorg.json
```

After installing the reviewed JSON files in `evidence/`, run the following from the hub. The two Node checks use `playwright-core` and a local Chromium executable specified by `CHROMIUM`. Pass `--previews` to the directory check to refresh the illustrated README headers. The PyYAML check inspects all 15 workflow files across the 25 repositories locally. Only manual dispatch is enabled.

将审核过的八份 JSON 文件放入 `evidence/` 后，以下命令可重建并核验文档、库链接和浏览器交互。浏览器测试依赖 `playwright-core` 和 `CHROMIUM` 指定的可执行程序。黄页测试加 `--previews` 可重绘中英文首页预览图。PyYAML 在本地核对 25 个仓库的 15 份工作流，确认只有手动触发入口。

```sh
python3 -m factory.catalog
python3 -m factory.render
./scripts/check.sh
python3 -m factory.validate_tree ../work --yaml
node tests/directory.cjs
node tests/browser.cjs
```
