# Lean Portfolio · 项目黄页与验证审计

[English](README.md) · [样例与命令](PROJECTS.md) · [审计与复现](evidence/README.md) · [方向取舍](DIRECTIONS.zh-CN.md) · [Apache 2.0](LICENSE)

**两个 LoRA 检查点通过了同一条测试，为什么训练损失从 3.121 变成 3.984？** 用实际导出的权重、两进程 PyTorch DCP 和 TRL 打包的 Llama 批次，找到第一个不匹配的位置。另一个案例从 viem 的成功回执追到 ERC-20 日志，发现少转了 1 个单位。[阅读两项实测](integrations/README.zh-CN.md)或[下载离线黄页](https://github.com/shencebebetterme/lean-portfolio/archive/refs/heads/main.zip)，解压后打开 [directory.html](directory.html)。

[![比较两个 LoRA 输出层在 7 个监督位置的实际损失](directory/preview-zh.png)](https://github.com/shencebebetterme/lean-portfolio/archive/refs/heads/main.zip)

<!-- begin generated directory -->

这里收录 **24 个独立 Lean 项目**。跨仓库实验涵盖[训练恢复](examples/training.zh-CN.md)、[钱包与订单](examples/settlement.zh-CN.md)和[专家路由](examples/README.zh-CN.md)。项目名打开已验证版本的中文说明，定理名直达源码，运行链接给出样例、命令和预期结果。

## 推荐阅读路线

- **重放 Llama 打包训练和本地 ERC-20 交付** · `replay`<br>[lora](https://github.com/shencebebetterme/lean-lora/blob/2440b53f886183afd0c0aa5fbded9b5e34cfcef4/README.zh-CN.md) → [safetensors](https://github.com/shencebebetterme/lean-safetensors/blob/ad8c72bbc45d9155fab1e6bb2e5a4d015ad98f32/README.zh-CN.md) → [resharding](https://github.com/shencebebetterme/lean-resharding/blob/b7c6b19c23743e6c135f1b636ffd075be9ce1afa/README.zh-CN.md) → [seq-packing](https://github.com/shencebebetterme/lean-seq-packing/blob/f683b1d27d9a5ab514bdf566a95797afd31eba9e/README.zh-CN.md) → [wallet-calls](https://github.com/shencebebetterme/lean-wallet-calls/blob/03863c797846a91dc1256088c254e9879e1966eb/README.zh-CN.md) → [erc7683](https://github.com/shencebebetterme/lean-erc7683/blob/5b8b0978c26f416aa09b3e07e1c3111b5401bc0a/README.zh-CN.md)
- **从梯度归一化读到专家分发与回传** · `parallel`<br>[seq-packing](https://github.com/shencebebetterme/lean-seq-packing/blob/f683b1d27d9a5ab514bdf566a95797afd31eba9e/README.zh-CN.md) → [collectives](https://github.com/shencebebetterme/lean-collectives/blob/a8795bda17b7d92183354ff49cd317f109af79d3/README.zh-CN.md) → [moe-routing](https://github.com/shencebebetterme/lean-moe-routing/blob/9691529fb3138c0881cd81b7399a6e767c94df5f/README.zh-CN.md)
- **先核对行组剪枝，再按 ID 比较查询结果** · `scan`<br>[parquet](https://github.com/shencebebetterme/lean-parquet/blob/b2c92434aeed64c4a3417876f69767e52be7996e/README.zh-CN.md) → [apache-arrow](https://github.com/shencebebetterme/lean-apache-arrow/blob/96947a5c10e0ac3f07822fca166af0af57b7e282/README.zh-CN.md)
- **从读错地址开始，跟着一个 token 找到专家** · `start`<br>[ai-labs](https://github.com/shencebebetterme/lean-ai-labs/blob/ddec1e7951b26320e1d7d94256e63846ae31e6ec/README.zh-CN.md) → [dlpack](https://github.com/shencebebetterme/lean-dlpack/blob/bc24607f0ff4c15b8fbbe6db9dc956db68373586/README.zh-CN.md) → [moe-routing](https://github.com/shencebebetterme/lean-moe-routing/blob/9691529fb3138c0881cd81b7399a6e767c94df5f/README.zh-CN.md)
- **打包样本、合并 LoRA 适配器，再换分片加载权重** · `finetune`<br>[seq-packing](https://github.com/shencebebetterme/lean-seq-packing/blob/f683b1d27d9a5ab514bdf566a95797afd31eba9e/README.zh-CN.md) → [lora](https://github.com/shencebebetterme/lean-lora/blob/2440b53f886183afd0c0aa5fbded9b5e34cfcef4/README.zh-CN.md) → [resharding](https://github.com/shencebebetterme/lean-resharding/blob/b7c6b19c23743e6c135f1b636ffd075be9ce1afa/README.zh-CN.md)
- **从权重文件一路读到格式转换、修复与路由** · `release`<br>[safetensors](https://github.com/shencebebetterme/lean-safetensors/blob/ad8c72bbc45d9155fab1e6bb2e5a4d015ad98f32/README.zh-CN.md) → [mxfp4-convert](https://github.com/shencebebetterme/lean-mxfp4-convert/blob/28c0c548601608b700dffde6c69e7c9c037223bf/README.zh-CN.md) → [quant-audit](https://github.com/shencebebetterme/lean-quant-audit/blob/87ad7cc9e0e500799b4b9714ab12a296ae9e048b/README.zh-CN.md) → [moe-routing](https://github.com/shencebebetterme/lean-moe-routing/blob/9691529fb3138c0881cd81b7399a6e767c94df5f/README.zh-CN.md)
- **从钱包批次读到订单结算、预算与金库份额** · `ledger`<br>[wallet-calls](https://github.com/shencebebetterme/lean-wallet-calls/blob/03863c797846a91dc1256088c254e9879e1966eb/README.zh-CN.md) → [erc7683](https://github.com/shencebebetterme/lean-erc7683/blob/5b8b0978c26f416aa09b3e07e1c3111b5401bc0a/README.zh-CN.md) → [agent-payments](https://github.com/shencebebetterme/lean-agent-payments/blob/e809b365ff69dbd5a5b9d5009b689841844f954e/README.zh-CN.md) → [reorg](https://github.com/shencebebetterme/lean-reorg/blob/b8fbc6f7957a39811f9f69ea4f5da4bb8cebd838/README.zh-CN.md) → [erc-vaults](https://github.com/shencebebetterme/lean-erc-vaults/blob/42c70b13cd907595ad81131832e0b057145636ef/README.zh-CN.md)
- **从有限查表读到实现正确性证明** · `source`<br>[crypto-tactics](https://github.com/shencebebetterme/lean-crypto-tactics/blob/80bd3902a5379a50b438d66328c0f3707ede5fdf/docs/zh.md) → [ml-dsa-codec](https://github.com/shencebebetterme/lean-ml-dsa-codec/blob/4eec41f6f2059e4f4f1165deed1429eb821396c2/docs/zh.md) → [ml-kem-ntt](https://github.com/shencebebetterme/lean-ml-kem-ntt/blob/f5e8c42d8cdcb8823072af8d8e3401f8284c83d2/docs/zh.md)

## 按主题找项目

### 训练与教学

| 项目 | 可以检查什么 | 证明与演示 |
|---|---|---|
| [lean-collectives](https://github.com/shencebebetterme/lean-collectives/blob/a8795bda17b7d92183354ff49cd317f109af79d3/README.zh-CN.md) · 新建 | 重放三个进程的六种 Gloo 通信，检查不等长 AllToAll 切分与逐元素传输。 | [`accepted_transfer`](https://github.com/shencebebetterme/lean-collectives/blob/a8795bda17b7d92183354ff49cd317f109af79d3/Collectives.lean#L166) · [运行](PROJECTS.md#lean-collectives) |
| [lean-ai-labs](https://github.com/shencebebetterme/lean-ai-labs/blob/ddec1e7951b26320e1d7d94256e63846ae31e6ec/README.zh-CN.md) | 八个教学实验。从 512 个 GPU 地址入手，证明至少需要九组二值探针。 | [`need_nine`](https://github.com/shencebebetterme/lean-ai-labs/blob/ddec1e7951b26320e1d7d94256e63846ae31e6ec/MiniGPU/LowerBound.lean#L51) · [运行](PROJECTS.md#lean-ai-labs) |
| [lean-seq-packing](https://github.com/shencebebetterme/lean-seq-packing/blob/f683b1d27d9a5ab514bdf566a95797afd31eba9e/README.zh-CN.md) · 扩展 | 检查 TRL 打包、Llama 注意力隔离和移位监督，核对 DDP 窗口的损失与梯度归一化。 | [`objective_equivalence`](https://github.com/shencebebetterme/lean-seq-packing/blob/f683b1d27d9a5ab514bdf566a95797afd31eba9e/Packing/SFT/Objective.lean#L115) · [运行](PROJECTS.md#lean-seq-packing) |
| [lean-lora](https://github.com/shencebebetterme/lean-lora/blob/2440b53f886183afd0c0aa5fbded9b5e34cfcef4/README.zh-CN.md) | 检查两种权重布局下的 PEFT LoRA 合并。精确算术下输出等价，FP16 样例却得到 6144 和 6148。 | [`accepts_iff_all_inputs`](https://github.com/shencebebetterme/lean-lora/blob/2440b53f886183afd0c0aa5fbded9b5e34cfcef4/Lora/Merge.lean#L136) · [运行](PROJECTS.md#lean-lora) |
| [lean-resharding](https://github.com/shencebebetterme/lean-resharding/blob/b7c6b19c23743e6c135f1b636ffd075be9ce1afa/README.zh-CN.md) · 扩展 | 核对 Hugging Face 索引和 PyTorch DCP 恢复的每个字节，再按参数名检查 AdamW 状态。 | [`verify_byte`](https://github.com/shencebebetterme/lean-resharding/blob/b7c6b19c23743e6c135f1b636ffd075be9ce1afa/Reshard/Dense.lean#L177) · [运行](PROJECTS.md#lean-resharding) |

### 数据与权重

| 项目 | 可以检查什么 | 证明与演示 |
|---|---|---|
| [lean-parquet](https://github.com/shencebebetterme/lean-parquet/blob/b2c92434aeed64c4a3417876f69767e52be7996e/README.zh-CN.md) · 新建 | 按 SQL 三值逻辑检查 Parquet 行组剪枝，重放时间戳跨午夜时的漏行案例。 | [`accepted_preserves_scan`](https://github.com/shencebebetterme/lean-parquet/blob/b2c92434aeed64c4a3417876f69767e52be7996e/Parquet.lean#L164) · [运行](PROJECTS.md#lean-parquet) |
| [lean-apache-arrow](https://github.com/shencebebetterme/lean-apache-arrow/blob/96947a5c10e0ac3f07822fca166af0af57b7e282/README.zh-CN.md) | 按 ID 核对 Arrow 推理结果。四行全部换位，逐条预测依然相同。 | [`alignment`](https://github.com/shencebebetterme/lean-apache-arrow/blob/96947a5c10e0ac3f07822fca166af0af57b7e282/Arrow/Keyed.lean#L211) · [运行](PROJECTS.md#lean-apache-arrow) |
| [lean-safetensors](https://github.com/shencebebetterme/lean-safetensors/blob/ad8c72bbc45d9155fab1e6bb2e5a4d015ad98f32/README.zh-CN.md) | 核对权重文件，定位 BF16 转 INT8 时绝对值从 64 变成 63 的位置。 | [`changed`](https://github.com/shencebebetterme/lean-safetensors/blob/ad8c72bbc45d9155fab1e6bb2e5a4d015ad98f32/SafeTensors/BF16Matrix.lean#L213) · [运行](PROJECTS.md#lean-safetensors) |
| [lean-dlpack](https://github.com/shencebebetterme/lean-dlpack/blob/bc24607f0ff4c15b8fbbe6db9dc956db68373586/README.zh-CN.md) | 检查 CPU 视图和所有权。两个视图都没越界，转置依然可能读错地址。 | [`every_read`](https://github.com/shencebebetterme/lean-dlpack/blob/bc24607f0ff4c15b8fbbe6db9dc956db68373586/DLPack/Exchange.lean#L80) · [运行](PROJECTS.md#lean-dlpack) |
| [lean-mxfp4-convert](https://github.com/shencebebetterme/lean-mxfp4-convert/blob/28c0c548601608b700dffde6c69e7c9c037223bf/README.zh-CN.md) | 核对 GPT-OSS 的 gate/up 重排，证明有限 BF16 输入的精确仿射值保持不变。 | [`accepted_bf16`](https://github.com/shencebebetterme/lean-mxfp4-convert/blob/28c0c548601608b700dffde6c69e7c9c037223bf/ModelConversion/Activation.lean#L49) · [运行](PROJECTS.md#lean-mxfp4-convert) |

### 编译与推理

| 项目 | 可以检查什么 | 证明与演示 |
|---|---|---|
| [lean-stablehlo](https://github.com/shencebebetterme/lean-stablehlo/blob/0d2bb3498c9cd3ab375d5350a267b07316dbc0da/README.zh-CN.md) · 扩展 | 核对部署形状范围与步长能否保证 JAX 导出的符号 reshape、slice 和 broadcast 约束。 | [`Request.inputs`](https://github.com/shencebebetterme/lean-stablehlo/blob/0d2bb3498c9cd3ab375d5350a267b07316dbc0da/StableHLO/Profile.lean#L97) · [运行](PROJECTS.md#lean-stablehlo) |
| [lean-microscaling](https://github.com/shencebebetterme/lean-microscaling/blob/8a2569929a7d27fdabb7b46f2fc50120944d687f/README.zh-CN.md) | 比较 GGML 中同一批 MXFP4 × Q8_0 分块的两种求和方式，给出结果差异上界。 | [`drift`](https://github.com/shencebebetterme/lean-microscaling/blob/8a2569929a7d27fdabb7b46f2fc50120944d687f/Microscaling/GGML/Reduce.lean#L165) · [运行](PROJECTS.md#lean-microscaling) |
| [lean-quantization](https://github.com/shencebebetterme/lean-quantization/blob/e5de9909e497565362a5014043924a3bdb13fd01/README.zh-CN.md) | 证明在比例 ½ 时，模型中的单次 TOSA 缩放无法对所有 INT8 输入复现 ONNX 舍入。 | [`no_single_rescale`](https://github.com/shencebebetterme/lean-quantization/blob/e5de9909e497565362a5014043924a3bdb13fd01/Quantization/Obstruction.lean#L49) · [运行](PROJECTS.md#lean-quantization) |
| [lean-quant-audit](https://github.com/shencebebetterme/lean-quant-audit/blob/87ad7cc9e0e500799b4b9714ab12a296ae9e048b/README.zh-CN.md) | 核对写回的 U8 × S8 修复，证明任意配对都安全且残差绝对值之和最小。 | [`verify_sound`](https://github.com/shencebebetterme/lean-quant-audit/blob/87ad7cc9e0e500799b4b9714ab12a296ae9e048b/DeploymentAudit/Plan.lean#L236) · [运行](PROJECTS.md#lean-quant-audit) |
| [lean-moe-routing](https://github.com/shencebebetterme/lean-moe-routing/blob/9691529fb3138c0881cd81b7399a6e767c94df5f/README.zh-CN.md) · 扩展 | 追踪两次 Gloo AllToAll 的专家任务，逆置换后将加权输出与单进程参考结果比较。 | [`combined_exact`](https://github.com/shencebebetterme/lean-moe-routing/blob/9691529fb3138c0881cd81b7399a6e767c94df5f/Moe/Parallel.lean#L165) · [运行](PROJECTS.md#lean-moe-routing) |

### 钱包与 Web3

| 项目 | 可以检查什么 | 证明与演示 |
|---|---|---|
| [lean-reorg](https://github.com/shencebebetterme/lean-reorg/blob/b8fbc6f7957a39811f9f69ea4f5da4bb8cebd838/README.zh-CN.md) · 新建 | 重放链分叉、重复通知和断线补扫，将增量索引与规范链日志全量重建结果逐条比对。 | [`recovery`](https://github.com/shencebebetterme/lean-reorg/blob/b8fbc6f7957a39811f9f69ea4f5da4bb8cebd838/Reorg/Model.lean#L83) · [运行](PROJECTS.md#lean-reorg) |
| [lean-wallet-calls](https://github.com/shencebebetterme/lean-wallet-calls/blob/03863c797846a91dc1256088c254e9879e1966eb/README.zh-CN.md) · 扩展 | 核对 EIP-5792 能力协商、atomicRequired 与降级条件，追踪 viem 请求在 Anvil 中的执行、日志和回滚。 | [`confirmed_atomic`](https://github.com/shencebebetterme/lean-wallet-calls/blob/03863c797846a91dc1256088c254e9879e1966eb/Wallet/Evm.lean#L254) · [运行](PROJECTS.md#lean-wallet-calls) |
| [lean-erc7683](https://github.com/shencebebetterme/lean-erc7683/blob/5b8b0978c26f416aa09b3e07e1c3111b5401bc0a/README.zh-CN.md) | 重放 ERC-7683 resolver 订单。核对履约条件和收款人，再看 110 个托管单位如何分成 101 付款和 9 退款。 | [`checked_accounting`](https://github.com/shencebebetterme/lean-erc7683/blob/5b8b0978c26f416aa09b3e07e1c3111b5401bc0a/Intents/Check.lean#L48) · [运行](PROJECTS.md#lean-erc7683) |
| [lean-agent-payments](https://github.com/shencebebetterme/lean-agent-payments/blob/e809b365ff69dbd5a5b9d5009b689841844f954e/README.zh-CN.md) | 重放 AP2 与 x402 结算。确认丢失后依靠持久日志恢复，避免重复发放许可。 | [`permit_once`](https://github.com/shencebebetterme/lean-agent-payments/blob/e809b365ff69dbd5a5b9d5009b689841844f954e/Payments/Recovery.lean#L178) · [运行](PROJECTS.md#lean-agent-payments) |
| [lean-erc-vaults](https://github.com/shencebebetterme/lean-erc-vaults/blob/42c70b13cd907595ad81131832e0b057145636ef/README.zh-CN.md) · 扩展 | 重放本地 EVM 金库的计息、管理费和业绩费策略，核对守恒与高水位。 | [`every_frame`](https://github.com/shencebebetterme/lean-erc-vaults/blob/42c70b13cd907595ad81131832e0b057145636ef/Vault/Accrual/Ledger.lean#L123) · [运行](PROJECTS.md#lean-erc-vaults) |
| [lean-eth-requests](https://github.com/shencebebetterme/lean-eth-requests/blob/16db986a4c34341e9855d50a67a7202b607c8d96/README.zh-CN.md) | 定位首个格式错误的 Prague 请求，比较只有类型字节的记录在 RPC 与承诺输入中的处理。 | [`first_fault`](https://github.com/shencebebetterme/lean-eth-requests/blob/16db986a4c34341e9855d50a67a7202b607c8d96/Prague/Diagnostics.lean#L57) · [运行](PROJECTS.md#lean-eth-requests) |

### 实现正确性

| 项目 | 可以检查什么 | 证明与演示 |
|---|---|---|
| [lean-crypto-tactics](https://github.com/shencebebetterme/lean-crypto-tactics/blob/80bd3902a5379a50b438d66328c0f3707ede5fdf/docs/zh.md) | 把有限查表转成证明，并用反例检查错误断言最先在哪一行失败。 | [`range`](https://github.com/shencebebetterme/lean-crypto-tactics/blob/80bd3902a5379a50b438d66328c0f3707ede5fdf/CryptoAutomation/Table.lean#L10) · [运行](PROJECTS.md#lean-crypto-tactics) |
| [lean-ml-dsa-codec](https://github.com/shencebebetterme/lean-ml-dsa-codec/blob/4eec41f6f2059e4f4f1165deed1429eb821396c2/docs/zh.md) | 证明 ML-DSA 签名通过格式解析后，重新编码可以逐字节还原输入。 | [`canonical`](https://github.com/shencebebetterme/lean-ml-dsa-codec/blob/4eec41f6f2059e4f4f1165deed1429eb821396c2/MlDsa/Rust.lean#L146) · [运行](PROJECTS.md#lean-ml-dsa-codec) |
| [lean-ml-kem-ntt](https://github.com/shencebebetterme/lean-ml-kem-ntt/blob/f5e8c42d8cdcb8823072af8d8e3401f8284c83d2/docs/zh.md) | 核对 ML-KEM 乘法的对象代码模型，证明结果符合多项式规格。 | [`product_correct`](https://github.com/shencebebetterme/lean-ml-kem-ntt/blob/f5e8c42d8cdcb8823072af8d8e3401f8284c83d2/MlKem/Object/Refinement.lean#L74) · [运行](PROJECTS.md#lean-ml-kem-ntt) |

<!-- end generated directory -->

## 跑一条阅读路线

准备 Git、Bash、Python 3.11 以上、C 编译器和 [Lean 4.35.0](lean-toolchain)。在本仓库根目录执行以下命令。通过 HTTPS 下载公开项目，工具链安装和克隆完成后，默认检查可离线运行。

```sh
python3 factory.py list finetune
python3 factory.py --root ../work clone --https finetune
python3 factory.py --root ../work --jobs 1 demo finetune
```

可以传入仓库名、上面的路线名、主题名（`training`、`data`、`inference`、`web3`、`implementation`），或更新组别（`new`、`extended`、`existing`）。省略选择器时选中全部项目。单条路线按阅读顺序列出，设置 `--jobs 1` 即可顺序执行。

- `clone` 保留已有目录。提交与锁定版本不一致或工作区有改动时会报错。省略 `--https` 时使用 SSH，默认工作目录是本仓库的父目录。
- `demo` 构建所选项目，核对文档中的命令、退出码和诊断信息。新建和扩展项目另有一条预期拒绝的输入。
- `check` 构建并审计相应的 Lean 库。开发中可用 `--working-tree` 检查本地修改，新库文件需先暂存。`demo` 和 `check` 都可以用 `--report results.json` 把结果写入新文件。
- `suite --logs ../fresh-logs` 运行单仓测试。需要筛选时，把名称放在 `--logs` 之前。请只对可信代码运行检查。

## 复现全部项目

```sh
./scripts/reproduce.sh ../proof-run --https
```

指定一个尚不存在的输出目录。脚本先测试总仓库，再构建所有[锁定版本](projects.json)，核对证明与示例链接，逐字节比较[八份报告](evidence/README.md)，最后运行各项目的离线测试。两个 RustCrypto 项目采用 `--lean` 模式。加 `--local` 可复用干净的同级项目目录。完整复现在 Linux 上验证，需要 `sha256sum` 等常用命令，无需远端工作流。

七个跨仓库实验都可以单独阅读。[验证记录](evidence/README.md)列出每项实测的适用范围。

- [恢复训练](integrations/README.zh-CN.md)核对两份 PEFT 输出层和 DCP 的逐字节恢复，再对比打包训练、两进程 DDP 和独立样本的梯度。
- [核对实际交付](integrations/README.zh-CN.md)对比两条本地链上同一笔交易的不同执行结果。请求金额都是 1000，第二次实际只转了 999。

- [专家并行](examples/exchange.zh-CN.md)追踪两个 Gloo 进程之间的八项任务。收发两端都记录了 −5，专家实际应返回 −6。六份证书区分了传输错误和结果错误。
- [链重组](evidence/reorg.json)追踪同一笔 Ganache 交易从第 3 块到第 4 块重新入链。两次构造的钱包和支付记录都通过各自检查，只有第二条日志属于给定规范链。
- [训练重放](examples/training.zh-CN.md)把 LoRA 权重合并、分布式重分片和样本打包串起来。在精确算术下，对比每一个因果前缀对应的投影结果和监督目标。
- [钱包与订单](examples/settlement.zh-CN.md)把已付款的交付定位到唯一调用和回执。只把订单号由 42 改成 43，两个独立检查仍然通过，联合检查却找不到匹配。
- [专家路由](examples/README.zh-CN.md)跟踪一个字节的变化，检查整数饱和如何影响专家选择、分发记录和仿射输出。本地打开 [index.html](index.html) 可调整输入并下载独立证明，用 `lean RouterCase.lean` 核验。

[![参考、配对和拆分修复的得分与选中专家](lab/route-zh.png)](examples/README.zh-CN.md)

## 审计能说明什么

[统一审计](factory/audit.lean.in) 检查受支持 Lake 布局下已跟踪库模块中每条定理的传递公理依赖，只允许 `propext`、`Classical.choice` 和 `Quot.sound`。计数包含私有及自动生成的引理，排除独立可执行入口、示例、测试和外置依赖。联合证明单独记录。声明数量无法衡量一项标准的覆盖率。具体模型假设和未验证的边界见各项目说明。

修改总仓库后可运行 `./scripts/check.sh`。[验证记录](evidence/README.md) 说明如何重新生成页面、运行可选对照和测试浏览器交互。
