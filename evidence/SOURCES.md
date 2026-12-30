# Fresh framework records · 从框架重新采集

[Audit · 审计](README.md) · [Capture results · 采集记录](recapture.json) · [Driver · 采集程序](../factory/recapture.py)

The offline reproduction checks the files in Git. The default optional run goes back to ten producers. The extended run covers all 37 projects. Use clean checkouts at [the pinned commits](../projects.json). The first ten require eight isolated Python environments and two local EVM toolchains. No public chain, GPU or credentials are required. Each producer writes to a temporary directory or checks its own output in memory against the saved fixture. A different output fails the run. Do not update the fixtures until you understand the difference.

离线流程验证 Git 中的文件。默认复采十个实际来源，扩展模式对照全部 37 个项目。首组使用[锁定版本](../projects.json)、八套独立的 Python 环境和两套本地 EVM 工具。不需要公链、GPU 或凭据。采集器写入临时目录，或在内存中将实测结果与原样例比对。差异会导致失败，应先查明原因再更新样例。

Use the same environments for the optional [derived-input measurements](VARIANTS.md). [受控变体的框架对照](VARIANTS.zh-CN.md)复用下面的环境。派生输入和原记录分别计数。

## Paired observations · 三份记录对照

For the [paired paths](COMPARISONS.md) the driver also runs the capture commands in the [registry](../factory/pair_cases.py), compares all the new files, and issues two success certificates and one refusal from each fresh recording set. Thirteen of those commands also issue and verify proofs on 31 more fresh inputs. Their exit codes, selected fields, input digests and proof digests must agree with [profiles.json](profiles.json). The live run also reissues 111 format variants and independently reconstructs all 37 `FactoryContrast.lean` and 13 `FactoryRelated.lean` modules from fresh certificates. The offline audit compares both sets of digests. The separate Parquet file and six block ranges feed the scan and fork cases. Source matching checks reproducibility of the observations and exporter. Decoding, runtime behavior and model assumptions remain outside this comparison.

[对照路径](COMPARISONS.md)还会按[命令表](../factory/pair_cases.py)复采，逐字节核对全部相关文件，并从新记录重签两份正例和一份拒绝证书。其中 13 条命令还从 31 份新采集的配套记录签发证书并复验。审计将退出码、关键字段、输入摘要和证书摘要与[路径报告](profiles.json)交叉核对。复采还会从新输入重签 111 份格式变体，并从新证书重建全部 37 份 `FactoryContrast.lean` 和 13 份 `FactoryRelated.lean`，逐份与离线审计的摘要核对。另一个 Parquet 文件和六份区块区间记录用于扫描和分叉联合证明。采集结果可复现，仍需信任输入解码、运行时和模型假设。

## One project · 只跑一个项目

For the four-rank example in the [audit](README.md), run the following from the hub. The last command compares 19 files against both the pinned Git blobs and the working files, then checks the regenerated primary certificate. Run [the targeted certificate audit](README.md) to inspect the separate ring proof and its counterexample. The target and output paths below may be changed.

以下命令从总仓库开始，只下载一个项目及其 CPU 依赖。可复用[单项复验](README.md)里的同一份干净检出。重采四进程 Gloo、BatchNorm 等 CPU 实验，将 19 份文件逐一与锁定提交和实际工作文件比较，重新验证主证书。用单项复验命令可另取环形通信的证书、故障记录和反证。

```sh
python3 factory.py --root ../one-checkout clone lean-ai-labs --https
python3.13 -m venv ../one-env/lean-ai-labs/.venv
../one-env/lean-ai-labs/.venv/bin/python -m pip install -r ../one-checkout/lean-ai-labs/requirements-cpu.txt
python3 -m factory.recapture --root ../one-checkout --venvs ../one-env \
  --project lean-ai-labs --check --out ../labs-live.json
```

Repeat `--project NAME` to select several projects. The driver uses the report order, ignores duplicate selections and rejects combining `--project` with `--all`. Other selections need their respective tools and inputs below. No report is written on a failed comparison.

可重复指定 `--project 名称`，程序按报告顺序运行并去重，不能同时传 `--all`。其他项目需要下文对应的工具和输入。比较失败时不会写出成功报告。

## Setup · 环境

Tested on Linux x86-64 with CPython 3.13.2, Node 24.15.0 and the Lean toolchain pinned in this repository. Run in the hub. Set `root` to the parent of the pinned clones, for example the `work` directory created by `scripts/reproduce.sh`. The Python environment location can be a separate fresh directory. Keep each project's package versions isolated.

验证环境为 Linux x86-64、CPython 3.13.2、Node 24.15.0 和本仓指定的 Lean 版本。下列命令在总仓库执行。`root` 指向各项目的父目录，可复用全量复现产生的 `work`，Python 环境另存于新目录。各项目依赖的 PyTorch 和 NumPy 版本不同。

```sh
set -eu
root=../proof-run/work
envs=../capture-envs
mkdir "$envs"
for item in collectives:gloo moe-routing:torch resharding:torch stablehlo:mlir apache-arrow:inference parquet: seq-packing: ai-labs:cpu; do
  project=lean-${item%:*}
  suffix=${item#*:}
  env="$envs/$project/.venv"
  python3.13 -m venv "$env"
  if [ "$project" = lean-seq-packing ]; then
    "$env/bin/python" -m pip install numpy==2.6.0 transformers==4.57.3 tokenizers==0.22.2 safetensors==0.8.0
    "$env/bin/python" -m pip install --extra-index-url https://download.pytorch.org/whl/cpu torch==2.8.0+cpu
  else
    "$env/bin/python" -m pip install -r "$root/$project/requirements${suffix:+-$suffix}.txt"
  fi
done
for project in lean-reorg lean-erc-vaults; do
  (cd "$root/$project" && npm ci --ignore-scripts --no-audit --no-fund)
done
python3 -m factory.recapture --root "$root" --venvs "$envs" --jobs 2 --check --out ../recapture.json
```

The labs use a separate environment, a host C linker and the Clang bundled with Lean. If `--venvs` is omitted, the driver uses `.venv` in each relevant checkout. The two npm installs above target disposable clones. Use a new report path. The driver pins CPU execution and uses the local loopback device for Gloo. Internet access is needed for the initial clones and package downloads.

教学项目使用单独环境、宿主 C 链接器和 Lean 自带的 Clang。省略 `--venvs` 时读取各项目中的 `.venv`。上面的 npm 安装命令用于可重新创建的检出目录。报告路径必须是新文件。计算限定在 CPU 上，Gloo 使用本地回环接口。首次克隆和安装依赖需要联网。

## What is compared · 逐项核对

| Producer · 来源 | Checked against the saved observations · 实测对照 |
|---|---|
| [Gloo](../PROJECTS.md#lean-collectives) | Whole group, noncontiguous subgroup and overlapping groups. 核对完整组、非连续子组和三个重叠子组的调用顺序。 |
| [AdamW](../PROJECTS.md#lean-resharding) | The exporter checks the DCP and positional histories including five divergent updates. Also compare six CPU continuations. 检查后续更新分歧，另重放六份采样、随机数和调度状态。 |
| [DDP](../PROJECTS.md#lean-seq-packing) | Five DDP backward traces plus eight Llama cache runs. With identical prompts the observed indices reveal a missing or incorrect gather despite equal logits. 覆盖空窗口、尾窗口和反向钩子错误，另用等值历史实测各层 K/V 取行。 |
| [Experts](../PROJECTS.md#lean-moe-routing) | Six dispatch and transport files from two workers, plus five worker and redistribution records. 两进程调度与传输、四进程重分配和等值错配。 |
| [Vault](../PROJECTS.md#lean-erc-vaults) | Compare call logs and the proof, then three custody runs. 本地 EVM 重验调用记录、生成的证明、延迟认领和重复退款。 |
| [Reorg](../PROJECTS.md#lean-reorg) | Ganache history before and after a fork plus incomplete backfill. 在 Ganache 上重新生成分叉前后记录和漏扫样例。 |
| [Eight labs](../PROJECTS.md#lean-ai-labs) | Compare 338 PyTorch backward passes, both FX runs and 14 newly captured observations from seven more experiments. 重采 CPU 布局、张量、E2M1、分块注意力、Clang、四进程 Gloo 与缓存写入正反例。 |
| [Parquet](../PROJECTS.md#lean-parquet) | Reopen the actual file, run DataFusion with pruning off and on and check the row position lost at midnight. 直接核对同次执行的跳组计数和漏行位置。 |
| [StableHLO](../PROJECTS.md#lean-stablehlo) | Export JAX MLIR again, compare the graph, verify accepting and rejecting profiles. 重新导出 MLIR 并核对图、通过和拒绝两项部署配置。 |
| [Arrow](../PROJECTS.md#lean-apache-arrow) | Train and run the Wine example, check IPC indices and ordered Parquet partitions. 重放 Wine 推理，核对分区顺序和 IPC 索引，故障路径有 90 个错位。 |

This first group accounts for 86 files and 189 declarations in the ten primary certificates. The first seven checks regenerate exactly the [offline certificate](certificates.json) for their project. The last three replay a different, file-backed example using the same library rule. The input list records fixture comparisons, including comparisons performed inside the pinned producer. A matching file establishes reproducibility under the named setup. The kernel checks the extracted values. Collection, parsing and runtime behavior remain external.

首组核对 86 份文件，审计十份主证书中的 189 条声明。表中前七项生成的证书与对应[离线证书](certificates.json)逐字节一致。后三项使用同一库定理，另验带文件来源的样例。文件列表包含采集程序内部完成的比对。这些记录说明在指定环境下可以复现。内核验证提取后的值，采集、解析与运行时实现仍在证明之外。

## Fourteen additional producer checks · 第二组十四项

The second group adds eight Python environments, Rust 1.94.0 via rustup, a C compiler, standard Linux build tools and four more npm installs. The local Anvil runner uses the npm binary. On Linux x86-64 with glibc older than 2.35, run `python3 integration/evm/prepare-libc.py` in the wallet clone **after** its npm install. It prepares a private loader for this test. The AP2 runner fetches its pinned SDK, the GGML test downloads three hash-checked upstream files and Cargo may fetch locked crates. Set `GGML_SOURCE` to an absolute local checkout to reuse the same sources.

第二组另需八套 Python 环境、由 rustup 管理的 Rust 1.94.0、C 编译器、常用 Linux 构建工具和四套 npm 依赖。若 Linux x86-64 主机的 glibc 低于 2.35，在钱包项目安装 npm 依赖后执行 `python3 integration/evm/prepare-libc.py`，仅为测试准备私有加载器。AP2 使用固定提交的 SDK，GGML 下载三份校验摘要的上游文件，也可通过 `GGML_SOURCE` 指向本地源码的绝对路径。Cargo 可能下载锁定的依赖。

The new VNNI sweep runs GCC 11.5.0 and ONNX Runtime on an x86-64 host with AVX-512F, VL and VNNI. The shard capture reuses the sequence packing environment for PyTorch 2.8, Transformers and Safetensors. The pixel comparison runs the Lean toolchain's Clang. The public record checks use Python's SQLite module and Linux `preadv` and `pwritev`. The short write is induced by lowering and restoring the capture process's soft file-size limit. These live requirements do not apply to the offline audit.

新增 VNNI 对照使用 GCC 11.5.0 与 ONNX Runtime，主机需支持 AVX-512F、VL 和 VNNI。分片采集复用序列打包环境的 PyTorch 2.8、Transformers 与 Safetensors。像素重排使用 Lean 工具链的 Clang。公开记录的传输核对使用 Python SQLite 模块及 Linux 的 `preadv`、`pwritev`。采集进程暂时降低自身的文件大小软限制，触发短写后恢复限制。离线审计不依赖这些实采条件。

The full MXFP4 run downloads about 17.7 MB of pinned ranges for one GPT-OSS 20B expert projection. It temporarily generates two Lean certificates of about 36 MB each. Replaying original inputs offline is possible after saving the projection and proofs. From the pinned MXFP4 checkout, the commands below require `lake build` and an unused output directory.

完整 MXFP4 复采从锁定版本下载约 17.7 MB 的投影片段，临时生成两份各约 36 MB 的 Lean 证书。要保留文件离线核验，请在该项目的锁定版本运行 `lake build` 后执行以下命令。使用尚不存在的输出目录。

```sh
python3 -S examples/gpt_oss.py --fetch --compare --verify-full --save-full expert-sample
python3 -S scripts/check_pair.py --verify-lean expert-sample/tiled.lean \
  expert-sample/source.safetensors expert-sample/tiled.safetensors
status=0
python3 -S scripts/check_pair.py --verify-lean expert-sample/row-major.lean \
  expert-sample/source.safetensors expert-sample/row-major.safetensors || status=$?
test "$status" = 1
```

The Qwen step reads about 1.5 GB of public model files and reconstructs the reordered ONNX graph. Budget at least 12 GiB RAM and 6 GiB of temporary disk for this step alone. For lower memory use run with `--jobs 1`. Keep weights, generated graphs and full logits outside Git. To use a local cache, place the pinned `model.safetensors`, `model_int8.onnx` and `tokenizer.json` under `$envs/lean-safetensors/qwen-int8` and skip the fetch command.

Qwen 步骤读取约 1.5 GB 的公开模型文件并重建重排后的 ONNX 图。仅此步骤建议保留至少 12 GiB 内存和 6 GiB 临时磁盘空间。内存有限时可用 `--jobs 1`。权重、图和全词表输出留在 Git 之外。使用缓存时将三个指定文件放在 `$envs/lean-safetensors/qwen-int8` 下，跳过下载命令。

```sh
# Continue with the same root and envs variables. 沿用上方的两个路径变量。
for item in lora:requirements-peft dlpack:requirements-numpy mxfp4-convert:requirements-sdk \
  quantization:requirements-backends quant-audit:requirements-onnx microscaling:requirements-interop \
  agent-payments:requirements-ap2 safetensors:tests/requirements; do
  project=lean-${item%:*}
  env="$envs/$project/.venv"
  python3.13 -m venv "$env"
  if [ "$project" = lean-lora ]; then
    "$env/bin/python" -m pip install --extra-index-url https://download.pytorch.org/whl/cpu torch==2.16.0+cpu
  elif [ "$project" = lean-safetensors ]; then
    "$env/bin/python" -m pip install --extra-index-url https://download.pytorch.org/whl/cpu torch==2.10.0+cpu
  fi
  "$env/bin/python" -m pip install -r "$root/$project/${item#*:}.txt"
done
for project in lean-wallet-calls/integration/evm lean-erc7683 lean-eth-requests lean-agent-payments; do
  (cd "$root/$project" && npm ci --include=dev --include=optional --ignore-scripts --no-audit --no-fund)
done
# Use the wallet compatibility step above here if needed.
"$envs/lean-safetensors/.venv/bin/python" "$root/lean-safetensors/examples/qwen_int8.py" \
  --fetch "$envs/lean-safetensors/qwen-int8"
```

| Project · 项目 | Procedure · 核对方式 |
|---|---|
| [PEFT](../PROJECTS.md#lean-lora) | Regenerate six Conv1D files and the half-precision run. [Probe one edited bit](CONTROL_CASES.md) with 125 CPU inputs. 在 125 个输入上对照一位权重变化。 逐字节对照完整投影和半精度反例。 |
| [Wallet](../PROJECTS.md#lean-wallet-calls) | Run 37 native batches and 28 Viem fallback batches on local Anvil. Recreate [three wallet traces and six receipt windows](../examples/branch.md). 重放两种 RPC 错误下的重试，并逐区块核对[新旧分支](../examples/branch.zh-CN.md)的收据和日志。 |
| [Resolver](../PROJECTS.md#lean-erc7683) | Run seven histories on two local EVMs and compare three outcomes. Also recapture five interleavings and five pool cases, including a cross-chain address match. 对照履约、中止、过期、收据复用、同链池隔离和异链同地址。 |
| [Checkout](../PROJECTS.md#lean-agent-payments) | Replay 68 AP2 and x402 SDK traces and two observed reports. SDK 与本地模拟网络，无真实资金。 |
| [Execution requests](../PROJECTS.md#lean-eth-requests) | Regenerate Electra bytes, encoding, production and fee queue history from EVM logs, storage and system calls. 重采主数组与另外三组输入及独立输出。 |
| [DLPack](../PROJECTS.md#lean-dlpack) | Capture NumPy views with and without transpose and three lifetime traces. 分别实测正确视图和漏转置，另记录回调、复制和别名释放。 |
| [MXFP4](../PROJECTS.md#lean-mxfp4-convert) | Decode the small pairs with the Rust SDK. Download pinned ranges, check two complete expert certificates, the full pair report and independent SDK results. 逐一核对完整投影的 16,588,800 个权重。 |
| [GGML](../PROJECTS.md#lean-microscaling) | Compile the upstream C function and FMA variant, then regenerate three prefix traces. 逐字比对三个前缀记录。 |
| [INT8](../PROJECTS.md#lean-quantization) | Regenerate two ONNX graphs, their CPU traces and one fitted TOSA artifact. 复采可行解与冲突证据。 |
| [Repair](../PROJECTS.md#lean-quant-audit) | Run the repaired ONNX graph on CPU and compare five VNNI histories with a 2,048-run sweep. 除图输出外，还逐项核对尾块和寄存器读数。 |
| [Shuffle](../PROJECTS.md#lean-crypto-tactics) | Recompile both Clang IR examples and execute 256 input batches. 重编译并执行正常与故障两个版本。 |
| [ML-DSA](../PROJECTS.md#lean-ml-dsa-codec) | Compare RustCrypto with the public 60-record ACVP preview, then bind three signature files to it. 用本地公开样例核对三种签名字节格式。 |
| [ML-KEM](../PROJECTS.md#lean-ml-kem-ntt) | Reconstruct three public serialization records and compare 3,552 bytes to the saved ACVP preview. 用已保存的公开向量核对三个字节序列。 |
| [Qwen](../PROJECTS.md#lean-safetensors) | Run both graph layouts and interventions. Re-extract two complete BF16 rows and the corresponding ONNX I8 columns. 从原模型重新生成两份报告和两行记录并逐字节核对。 |

## Industrial producers · 第三组十三项

[Run the cases](../examples/industrial.md) · [工业案例与接入方法](../examples/industrial.zh-CN.md)

Set `root` to the parent of the pinned projects. Follow the two linked setup guides in each row as alternatives in English or Chinese. Install dependencies inside each checkout for this group. Use separate Python environments to keep different Torch versions isolated. The CPU and EVM replays use loopback, temporary databases and test assets. No external credentials are needed.

设 `root` 为固定版本项目的父目录。按各行的中英文说明在项目内准备独立依赖。不同项目所需的 Torch 版本不同，分别保留各自的 `.venv`。表中最后一列的专项测试在对应子仓根目录执行，部分还会运行额外实验。这些测试的全部输出不计入 59 份主格式记录。

| Setup · 准备 | Extra requirements · 补充依赖 | Child suite · 子仓专项测试 |
|---|---|---|
| [lean-weight-sync](https://github.com/shencebebetterme/lean-weight-sync/blob/a22c1e2903c391c7e5f3aa5f31c4e4673a152492/README.md) · [中文](https://github.com/shencebebetterme/lean-weight-sync/blob/a22c1e2903c391c7e5f3aa5f31c4e4673a152492/README.zh-CN.md) | vLLM CPU, PyTorch 2.11 CPU, Transformers, shared memory. The extended run needs pinned verl and Qwen configuration files. 扩展测试另取两个锁定文件。 | `scripts/check.sh --upstream` |
| [lean-iceberg](https://github.com/shencebebetterme/lean-iceberg/blob/aae04b61071303d7ac5c54eb661c441b9be17116/README.md) · [中文](https://github.com/shencebebetterme/lean-iceberg/blob/aae04b61071303d7ac5c54eb661c441b9be17116/README.zh-CN.md) | Two isolated Python environments including `.venv/legacy`, DuckDB Iceberg extension. 新旧两套读取器。 | `scripts/check.sh --live` |
| [lean-stablecoin-ledger](https://github.com/shencebebetterme/lean-stablecoin-ledger/blob/1074b1eae2fa5b598a7611bdb405cebb888cf927/README.md) · [中文](https://github.com/shencebebetterme/lean-stablecoin-ledger/blob/1074b1eae2fa5b598a7611bdb405cebb888cf927/README.zh-CN.md) | Node and Ganache. The separate Circle comparison uses a checked archive. 另可对照 Circle 合约。 | `scripts/check.sh --capture` |
| [lean-kv-cache](https://github.com/shencebebetterme/lean-kv-cache/blob/98cad7d03fc9b451787174b1c2d4ccf403c134fc/README.md) · [中文](https://github.com/shencebebetterme/lean-kv-cache/blob/98cad7d03fc9b451787174b1c2d4ccf403c134fc/README.zh-CN.md) | Torch 2.9.1 CPU and Transformers. 在 CPU 运行分页缓存。 | `PYTHON=.venv/bin/python scripts/check.sh --framework` |
| [lean-tensor-layout](https://github.com/shencebebetterme/lean-tensor-layout/blob/63251338b9d0fa69a773517a5e3f7480ca70e58d/README.md) · [中文](https://github.com/shencebebetterme/lean-tensor-layout/blob/63251338b9d0fa69a773517a5e3f7480ca70e58d/README.zh-CN.md) | TorchAO, CUTLASS headers and a host C++ compiler. 主机端地址计算。 | `scripts/check.sh --live` |
| [lean-ai-metering](https://github.com/shencebebetterme/lean-ai-metering/blob/dff0571be71dc0d352cfb8c7a926c517c71f2615/README.md) · [中文](https://github.com/shencebebetterme/lean-ai-metering/blob/dff0571be71dc0d352cfb8c7a926c517c71f2615/README.zh-CN.md) | Local SSE server and SQLite. 仅使用本地响应与固定价格表。 | `scripts/check.sh --live` |
| [lean-nccl-trace](https://github.com/shencebebetterme/lean-nccl-trace/blob/36139c6dce4747c8015063c5dee66378bed0d176/README.md) · [中文](https://github.com/shencebebetterme/lean-nccl-trace/blob/36139c6dce4747c8015063c5dee66378bed0d176/README.zh-CN.md) | Torch 2.16 CPU and Gloo over loopback. 无需 GPU。 | `scripts/check.sh --live` |
| [lean-cctp](https://github.com/shencebebetterme/lean-cctp/blob/9fd4e85d32d2a01bcb0083da1b2512a0fe117637/README.md) · [中文](https://github.com/shencebebetterme/lean-cctp/blob/9fd4e85d32d2a01bcb0083da1b2512a0fe117637/README.zh-CN.md) | Node 24, npm and `npm run fetch` for pinned upstream contracts. 在进程内执行合约。 | `scripts/check.sh --evm` |
| [lean-async-nav](https://github.com/shencebebetterme/lean-async-nav/blob/b9234b55dcf823b7a6c9b58c59be1c66c8e9e6ba/README.md) · [中文](https://github.com/shencebebetterme/lean-async-nav/blob/b9234b55dcf823b7a6c9b58c59be1c66c8e9e6ba/README.zh-CN.md) | Node, npm and `scripts/fetch.sh`. Lagoon BUSL 1.1 sources are fetched separately for non-production use. 源码不随仓发布。 | `scripts/check.sh --evm` |
| [lean-paid-inference](https://github.com/shencebebetterme/lean-paid-inference/blob/b0f3680049bac3fb5923e46874380de56a51efb1/README.md) · [中文](https://github.com/shencebebetterme/lean-paid-inference/blob/b0f3680049bac3fb5923e46874380de56a51efb1/README.zh-CN.md) | ONNX Runtime, Node, npm and `python3 -S scripts/prepare.py`. 本地测试代币与服务。 | `scripts/check.sh --capture` |
| [lean-cdc](https://github.com/shencebebetterme/lean-cdc/blob/8538ff70c57351a2916b2fbd23fd24515c1a7219/README.md) · [中文](https://github.com/shencebebetterme/lean-cdc/blob/8538ff70c57351a2916b2fbd23fd24515c1a7219/README.zh-CN.md) | An unprivileged Linux user, C compiler, Make and `scripts/build-postgres.sh`. 隔离数据库与本地套接字。 | `scripts/check.sh --live` |
| [lean-fix](https://github.com/shencebebetterme/lean-fix/blob/4db0b71894b0b5b250ddc4a02d80c7a3cf8a259c/README.md) · [中文](https://github.com/shencebebetterme/lean-fix/blob/4db0b71894b0b5b250ddc4a02d80c7a3cf8a259c/README.zh-CN.md) | JDK and `.venv/bin/python scripts/fetch.py` for QuickFIX/J. 在本地会话中重放。 | `scripts/check.sh --live` |
| [lean-rosbag](https://github.com/shencebebetterme/lean-rosbag/blob/dbb6afc4e5f02b3fae5666961567f9eaf16b8c38/README.md) · [中文](https://github.com/shencebebetterme/lean-rosbag/blob/dbb6afc4e5f02b3fae5666961567f9eaf16b8c38/README.zh-CN.md) | Python rosbags and MCAP support. 本地文件对，无需连接机器人。 | `PYTHON=.venv/bin/python scripts/check.sh --framework` |

Use the same two PyIceberg environments to [recapture the 60-scan comparison](../examples/iceberg/README.md). [湖仓补测](../examples/iceberg/README.zh-CN.md)另行重建两张表，核对 60 次扫描、40 份成对证明和前缀定理。

When only this group is installed, run the first command below. It checks the selected 59 files and their regenerated certificates against the corresponding part of [the manifest](recapture.json). The second command also captures the transfers on the same CCTP target instance for the [joint payment proof](../examples/forwarding/README.md). The forwarding experiment stores its own [raw record](../examples/forwarding/records/forward.json).

仅复采这组时，第一条命令核对 59 个文件及其重新签发的证书。第二条另外在同一个 CCTP 目标代币合约上实测转付，见[跨链到商户](../examples/forwarding/README.zh-CN.md)。需要先在两个子仓完成 `lake build`。

```sh
python3 -m factory.recapture --industrial --root "$root" --venvs "$root" --jobs 2 --check --out ../industrial-sources.json
./examples/forwarding/check.sh "$root/lean-cctp" "$root/lean-stablecoin-ledger" --live
```

For a full recapture, first prepare all three groups. If the first two groups use an external environment directory, add the ten third-group Python environments there under the same project names. Projects using Node still read their dependencies from the respective checkouts.

全量复采需先准备三组依赖。若第一、二组的 Python 环境建在独立目录，则让 `$envs/项目名/.venv` 指向第三组对应的十个 Python 环境。Node 依赖仍放在各自子仓下。所有环境均位于项目内时，设置 `envs=$root`。

```sh
python3 -m factory.recapture --all --root "$root" --venvs "$envs" --jobs 2 --out ../all-sources.json
cmp evidence/recapture.json ../all-sources.json
```

Across all three groups, [the report](recapture.json) records 260 files and 423 declarations in the primary certificates. In 34 cases the producer comparison is followed by an identical offline proof. Three file-backed cases have different proof bytes. Some inputs are specified by the test itself, such as a query, policy, requested operation, or public standard vector. Independent decoding or re-execution tests the relationship between those inputs and the observed result. It does not establish the authenticity of third-party files. Counts for this optional report overlap with the [offline run](certificates.json).

三组共记录 260 份文件和 423 条主证书声明。34 项在来源对照后生成的证明与离线版完全相同，另有三项带文件的证明不同。查询、策略、请求操作或公开标准向量等可由测试直接给定。独立解码或重新执行检验这些输入与实测结果的关系，不能认证第三方文件的来源。可选对照与离线证书计数有重叠，不能相加。
