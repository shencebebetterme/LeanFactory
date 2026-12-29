# Lean Portfolio · 项目黄页与验证审计

[English](README.md) · [样例与命令](PROJECTS.md) · [审计与复现](evidence/README.md) · [方向取舍](DIRECTIONS.zh-CN.md) · [Apache 2.0](LICENSE)

**两个 LoRA 检查点通过了同一条测试，为什么训练损失从 3.121 变成 3.984？** 用实际导出的权重、两进程 PyTorch DCP 和 TRL 打包的 Llama 批次，找到第一个不匹配的位置。另一个案例从 viem 的成功回执追到 ERC-20 日志，发现少转了 1 个单位。[阅读两项实测](integrations/README.zh-CN.md)或[下载离线黄页](https://github.com/shencebebetterme/lean-portfolio/archive/refs/heads/main.zip)，解压后打开 [directory.html](directory.html)。

[![比较两个 LoRA 输出层在 7 个监督位置的实际损失](directory/preview-zh.png)](https://github.com/shencebebetterme/lean-portfolio/archive/refs/heads/main.zip)

<!-- begin generated directory -->

这里收录 **24 个独立 Lean 项目**。跨仓库实验涵盖[训练恢复](examples/training.zh-CN.md)、[钱包与订单](examples/settlement.zh-CN.md)和[专家路由](examples/README.zh-CN.md)。项目名打开已验证版本的中文说明，定理名直达源码，运行链接给出样例、命令和预期结果。

24 个项目共 40 条路径通过 [L5 审计](evidence/README.md)，含 16 组[补充复验](evidence/profiles.json)。在[运行手册](PROJECTS.md)可查假设、绑定的输入和证书命令，也可[从框架重新采集](evidence/SOURCES.md)。

## 推荐阅读路线

- **重放 Llama 打包训练和本地 ERC-20 交付** · `replay`<br>[lora](https://github.com/shencebebetterme/lean-lora/blob/958f3220d787da78baba040b922064b3d786ccff/README.zh-CN.md) → [safetensors](https://github.com/shencebebetterme/lean-safetensors/blob/e12743b500bab53581501ebbebb59abaac7caff1/README.zh-CN.md) → [resharding](https://github.com/shencebebetterme/lean-resharding/blob/cae6772deed2d8537b8418984a0937ead5b42931/README.zh-CN.md) → [seq-packing](https://github.com/shencebebetterme/lean-seq-packing/blob/b954e609f5f86f77d7654e86680ff47a917c7f77/README.zh-CN.md) → [wallet-calls](https://github.com/shencebebetterme/lean-wallet-calls/blob/56d27992c702175073e4348d1801edaaa120acc0/README.zh-CN.md) → [erc7683](https://github.com/shencebebetterme/lean-erc7683/blob/d117d0cd8d96d31fc7f123c6e23c65f1b9df9439/README.zh-CN.md)
- **从梯度归一化读到专家分发与回传** · `parallel`<br>[seq-packing](https://github.com/shencebebetterme/lean-seq-packing/blob/b954e609f5f86f77d7654e86680ff47a917c7f77/README.zh-CN.md) → [collectives](https://github.com/shencebebetterme/lean-collectives/blob/a6560f293dd2f159ce8b1eb6dae21c5432d11f7c/README.zh-CN.md) → [moe-routing](https://github.com/shencebebetterme/lean-moe-routing/blob/1b55da7f4bec1f03bb88ac9588cb51d3936a5566/README.zh-CN.md)
- **先核对行组剪枝，再按 ID 比较查询结果** · `scan`<br>[parquet](https://github.com/shencebebetterme/lean-parquet/blob/d7409d3d741213cfa7847e04bffa8d962731dea3/README.zh-CN.md) → [apache-arrow](https://github.com/shencebebetterme/lean-apache-arrow/blob/a375c66c4a07b7a750b2895303c8b7109fb3f52d/README.zh-CN.md)
- **从读错地址开始，跟着一个 token 找到专家** · `start`<br>[ai-labs](https://github.com/shencebebetterme/lean-ai-labs/blob/d262cf83c90456449ac7bafe664464ced4383759/README.zh-CN.md) → [dlpack](https://github.com/shencebebetterme/lean-dlpack/blob/27c4b4b095608813eeaca165b0566a3f207de90a/README.zh-CN.md) → [moe-routing](https://github.com/shencebebetterme/lean-moe-routing/blob/1b55da7f4bec1f03bb88ac9588cb51d3936a5566/README.zh-CN.md)
- **打包样本、合并 LoRA 适配器，再换分片加载权重** · `finetune`<br>[seq-packing](https://github.com/shencebebetterme/lean-seq-packing/blob/b954e609f5f86f77d7654e86680ff47a917c7f77/README.zh-CN.md) → [lora](https://github.com/shencebebetterme/lean-lora/blob/958f3220d787da78baba040b922064b3d786ccff/README.zh-CN.md) → [resharding](https://github.com/shencebebetterme/lean-resharding/blob/cae6772deed2d8537b8418984a0937ead5b42931/README.zh-CN.md)
- **从权重文件一路读到格式转换、修复与路由** · `release`<br>[safetensors](https://github.com/shencebebetterme/lean-safetensors/blob/e12743b500bab53581501ebbebb59abaac7caff1/README.zh-CN.md) → [mxfp4-convert](https://github.com/shencebebetterme/lean-mxfp4-convert/blob/e5cc4aa63218b83cac869d3abfebf6686d23f7af/README.zh-CN.md) → [quant-audit](https://github.com/shencebebetterme/lean-quant-audit/blob/84115752e0b092d2825ec52550498cca8dfedb4e/README.zh-CN.md) → [moe-routing](https://github.com/shencebebetterme/lean-moe-routing/blob/1b55da7f4bec1f03bb88ac9588cb51d3936a5566/README.zh-CN.md)
- **从钱包批次读到订单结算、预算与金库份额** · `ledger`<br>[wallet-calls](https://github.com/shencebebetterme/lean-wallet-calls/blob/56d27992c702175073e4348d1801edaaa120acc0/README.zh-CN.md) → [erc7683](https://github.com/shencebebetterme/lean-erc7683/blob/d117d0cd8d96d31fc7f123c6e23c65f1b9df9439/README.zh-CN.md) → [agent-payments](https://github.com/shencebebetterme/lean-agent-payments/blob/3aa769c524b6d03cdff7f883cd6a3ef109b03c08/README.zh-CN.md) → [reorg](https://github.com/shencebebetterme/lean-reorg/blob/2f5661f8282d3b4d9f6d41a8546f05c4d616c14e/README.zh-CN.md) → [erc-vaults](https://github.com/shencebebetterme/lean-erc-vaults/blob/7d6b5fc294c9186021085d73c98309c2faa2b207/README.zh-CN.md)
- **从有限查表读到实现正确性证明** · `source`<br>[crypto-tactics](https://github.com/shencebebetterme/lean-crypto-tactics/blob/dd063b95d8e9b47a1d501bbdfdd2bffaa7157df4/docs/zh.md) → [ml-dsa-codec](https://github.com/shencebebetterme/lean-ml-dsa-codec/blob/5a496bdff7cf75208bd3d501a5c75f6ae38bf463/docs/zh.md) → [ml-kem-ntt](https://github.com/shencebebetterme/lean-ml-kem-ntt/blob/c3de70ddcfd96cb2a8e6045a3eaceb2dfe70f225/docs/zh.md)

## 按主题找项目

### 训练与教学

| 项目 | 可以检查什么 | 证明与演示 |
|---|---|---|
| [lean-collectives](https://github.com/shencebebetterme/lean-collectives/blob/a6560f293dd2f159ce8b1eb6dae21c5432d11f7c/README.zh-CN.md) · 新建 | 重放三个进程的六种 Gloo 通信，检查不等长 AllToAll 切分与逐元素传输。 | [`accepted_semantics`](https://github.com/shencebebetterme/lean-collectives/blob/a6560f293dd2f159ce8b1eb6dae21c5432d11f7c/Collectives.lean#L504) · [运行](PROJECTS.md#lean-collectives) |
| [lean-ai-labs](https://github.com/shencebebetterme/lean-ai-labs/blob/d262cf83c90456449ac7bafe664464ced4383759/README.zh-CN.md) | 八个教学实验，从九组 GPU 地址探针到 PyTorch FX 带种子梯度复验。 | [`need_nine`](https://github.com/shencebebetterme/lean-ai-labs/blob/d262cf83c90456449ac7bafe664464ced4383759/MiniGPU/LowerBound.lean#L51) · [运行](PROJECTS.md#lean-ai-labs) |
| [lean-seq-packing](https://github.com/shencebebetterme/lean-seq-packing/blob/b954e609f5f86f77d7654e86680ff47a917c7f77/README.zh-CN.md) · 扩展 | 检查 TRL 打包、Llama 注意力隔离和移位监督，核对 DDP 归一化损失和全部 64 个探针梯度。 | [`objective_equivalence`](https://github.com/shencebebetterme/lean-seq-packing/blob/b954e609f5f86f77d7654e86680ff47a917c7f77/Packing/SFT/Objective.lean#L115) · [运行](PROJECTS.md#lean-seq-packing) |
| [lean-lora](https://github.com/shencebebetterme/lean-lora/blob/958f3220d787da78baba040b922064b3d786ccff/README.zh-CN.md) | 检查两种权重布局下的 PEFT LoRA 合并。精确算术下输出等价，FP16 样例却得到 6144 和 6148。 | [`accepts_iff_all_inputs`](https://github.com/shencebebetterme/lean-lora/blob/958f3220d787da78baba040b922064b3d786ccff/Lora/Merge.lean#L136) · [运行](PROJECTS.md#lean-lora) |
| [lean-resharding](https://github.com/shencebebetterme/lean-resharding/blob/cae6772deed2d8537b8418984a0937ead5b42931/README.zh-CN.md) · 扩展 | 核对 Hugging Face 索引和 PyTorch DCP 恢复的每个字节，再按参数名检查 AdamW 状态。 | [`verify_byte`](https://github.com/shencebebetterme/lean-resharding/blob/cae6772deed2d8537b8418984a0937ead5b42931/Reshard/Dense.lean#L177) · [运行](PROJECTS.md#lean-resharding) |

### 数据与权重

| 项目 | 可以检查什么 | 证明与演示 |
|---|---|---|
| [lean-parquet](https://github.com/shencebebetterme/lean-parquet/blob/d7409d3d741213cfa7847e04bffa8d962731dea3/README.zh-CN.md) · 新建 | 按 SQL 三值逻辑检查 Parquet 行组剪枝，重放时间戳跨午夜时的漏行案例。 | [`accepted_preserves_positions`](https://github.com/shencebebetterme/lean-parquet/blob/d7409d3d741213cfa7847e04bffa8d962731dea3/Parquet.lean#L220) · [运行](PROJECTS.md#lean-parquet) |
| [lean-apache-arrow](https://github.com/shencebebetterme/lean-apache-arrow/blob/a375c66c4a07b7a750b2895303c8b7109fb3f52d/README.zh-CN.md) | 按 ID 核对 Arrow 推理结果。四行全部换位，逐条预测依然相同。 | [`uniqueTake`](https://github.com/shencebebetterme/lean-apache-arrow/blob/a375c66c4a07b7a750b2895303c8b7109fb3f52d/Arrow/Replay.lean#L186) · [运行](PROJECTS.md#lean-apache-arrow) |
| [lean-safetensors](https://github.com/shencebebetterme/lean-safetensors/blob/e12743b500bab53581501ebbebb59abaac7caff1/README.zh-CN.md) | 核对权重文件，定位 BF16 转 INT8 时绝对值从 64 变成 63 的位置。 | [`changed`](https://github.com/shencebebetterme/lean-safetensors/blob/e12743b500bab53581501ebbebb59abaac7caff1/SafeTensors/BF16Matrix.lean#L213) · [运行](PROJECTS.md#lean-safetensors) |
| [lean-dlpack](https://github.com/shencebebetterme/lean-dlpack/blob/27c4b4b095608813eeaca165b0566a3f207de90a/README.zh-CN.md) | 检查 CPU 视图和所有权。两个视图都没越界，转置依然可能读错地址。 | [`same_reads`](https://github.com/shencebebetterme/lean-dlpack/blob/27c4b4b095608813eeaca165b0566a3f207de90a/DLPack/Handoff.lean#L104) · [运行](PROJECTS.md#lean-dlpack) |
| [lean-mxfp4-convert](https://github.com/shencebebetterme/lean-mxfp4-convert/blob/e5cc4aa63218b83cac869d3abfebf6686d23f7af/README.zh-CN.md) | 核对 GPT-OSS 的 gate/up 重排，证明有限 BF16 输入的精确仿射值保持不变。 | [`accepted_bf16`](https://github.com/shencebebetterme/lean-mxfp4-convert/blob/e5cc4aa63218b83cac869d3abfebf6686d23f7af/ModelConversion/Activation.lean#L49) · [运行](PROJECTS.md#lean-mxfp4-convert) |

### 编译与推理

| 项目 | 可以检查什么 | 证明与演示 |
|---|---|---|
| [lean-stablehlo](https://github.com/shencebebetterme/lean-stablehlo/blob/d6d40d8276515fb05a810761f3de6b046d87fe55/README.zh-CN.md) · 扩展 | 核对部署形状范围与步长能否保证 JAX 导出的符号 reshape、slice 和 broadcast 约束。 | [`Request.same_reads`](https://github.com/shencebebetterme/lean-stablehlo/blob/d6d40d8276515fb05a810761f3de6b046d87fe55/StableHLO/Profile.lean#L189) · [运行](PROJECTS.md#lean-stablehlo) |
| [lean-microscaling](https://github.com/shencebebetterme/lean-microscaling/blob/50a073d1b4421382bf1457f2d1a9a3611f726a3b/README.zh-CN.md) | 检查 GGML MXFP4 × Q8_0 每步的累加值。即使最终字相同，也能发现中途的偏差。 | [`Capture.accepted`](https://github.com/shencebebetterme/lean-microscaling/blob/50a073d1b4421382bf1457f2d1a9a3611f726a3b/Microscaling/GGML/Replay.lean#L175) · [运行](PROJECTS.md#lean-microscaling) |
| [lean-quantization](https://github.com/shencebebetterme/lean-quantization/blob/80a0762caa76248488e14ea2bf269e8315626941/README.zh-CN.md) | 核验 ONNX 和 ORT 实测 INT8 全表，判断能否用一次 TOSA 缩放复现。 | [`word_at`](https://github.com/shencebebetterme/lean-quantization/blob/80a0762caa76248488e14ea2bf269e8315626941/Quantization/MeasuredTrace.lean#L101) · [运行](PROJECTS.md#lean-quantization) |
| [lean-quant-audit](https://github.com/shencebebetterme/lean-quant-audit/blob/84115752e0b092d2825ec52550498cca8dfedb4e/README.zh-CN.md) | 核对写回的 U8 × S8 修复，证明任意配对都安全且残差绝对值之和最小。 | [`verify_sound`](https://github.com/shencebebetterme/lean-quant-audit/blob/84115752e0b092d2825ec52550498cca8dfedb4e/DeploymentAudit/Plan.lean#L236) · [运行](PROJECTS.md#lean-quant-audit) |
| [lean-moe-routing](https://github.com/shencebebetterme/lean-moe-routing/blob/1b55da7f4bec1f03bb88ac9588cb51d3936a5566/README.zh-CN.md) · 扩展 | 追踪两次 Gloo AllToAll 的专家任务，逆置换后将加权输出与单进程参考结果比较。 | [`combined_exact`](https://github.com/shencebebetterme/lean-moe-routing/blob/1b55da7f4bec1f03bb88ac9588cb51d3936a5566/Moe/Parallel.lean#L337) · [运行](PROJECTS.md#lean-moe-routing) |

### 钱包与 Web3

| 项目 | 可以检查什么 | 证明与演示 |
|---|---|---|
| [lean-reorg](https://github.com/shencebebetterme/lean-reorg/blob/2f5661f8282d3b4d9f6d41a8546f05c4d616c14e/README.zh-CN.md) · 新建 | 重放链分叉、重复通知和断线补扫，将增量索引与规范链日志全量重建结果逐条比对。 | [`recovery_sound`](https://github.com/shencebebetterme/lean-reorg/blob/2f5661f8282d3b4d9f6d41a8546f05c4d616c14e/Reorg/Recovery.lean#L171) · [运行](PROJECTS.md#lean-reorg) |
| [lean-wallet-calls](https://github.com/shencebebetterme/lean-wallet-calls/blob/56d27992c702175073e4348d1801edaaa120acc0/README.zh-CN.md) · 扩展 | 核对 EIP-5792 能力协商、atomicRequired 与降级条件，追踪 viem 请求在 Anvil 中的执行、日志和回滚。 | [`confirmed_atomic`](https://github.com/shencebebetterme/lean-wallet-calls/blob/56d27992c702175073e4348d1801edaaa120acc0/Wallet/Evm.lean#L255) · [运行](PROJECTS.md#lean-wallet-calls) |
| [lean-erc7683](https://github.com/shencebebetterme/lean-erc7683/blob/d117d0cd8d96d31fc7f123c6e23c65f1b9df9439/README.zh-CN.md) | 重放 ERC-7683 resolver 订单。核对履约条件和收款人，再看 110 个托管单位如何分成 101 付款和 9 退款。 | [`checked_accounting`](https://github.com/shencebebetterme/lean-erc7683/blob/d117d0cd8d96d31fc7f123c6e23c65f1b9df9439/Intents/Check.lean#L65) · [运行](PROJECTS.md#lean-erc7683) |
| [lean-agent-payments](https://github.com/shencebebetterme/lean-agent-payments/blob/3aa769c524b6d03cdff7f883cd6a3ef109b03c08/README.zh-CN.md) | 重放 AP2 与 x402 结算。确认丢失后依靠持久日志恢复，避免重复发放许可。 | [`permit_once`](https://github.com/shencebebetterme/lean-agent-payments/blob/3aa769c524b6d03cdff7f883cd6a3ef109b03c08/Payments/Recovery.lean#L178) · [运行](PROJECTS.md#lean-agent-payments) |
| [lean-erc-vaults](https://github.com/shencebebetterme/lean-erc-vaults/blob/7d6b5fc294c9186021085d73c98309c2faa2b207/README.zh-CN.md) · 扩展 | 重放本地 EVM 金库的计息、管理费和业绩费策略，核对守恒与高水位。 | [`every_reading`](https://github.com/shencebebetterme/lean-erc-vaults/blob/7d6b5fc294c9186021085d73c98309c2faa2b207/Vault/Accrual/Ledger.lean#L227) · [运行](PROJECTS.md#lean-erc-vaults) |
| [lean-eth-requests](https://github.com/shencebebetterme/lean-eth-requests/blob/22a67c9c13f231588c930cefdee2b6b5b156b5b6/README.zh-CN.md) | 从本地 EVM 采集记录还原 Electra 载荷，并拒绝只有类型字节的 Prague 请求。 | [`payload_sound`](https://github.com/shencebebetterme/lean-eth-requests/blob/22a67c9c13f231588c930cefdee2b6b5b156b5b6/Prague/Evidence.lean#L33) · [运行](PROJECTS.md#lean-eth-requests) |

### 实现正确性

| 项目 | 可以检查什么 | 证明与演示 |
|---|---|---|
| [lean-crypto-tactics](https://github.com/shencebebetterme/lean-crypto-tactics/blob/dd063b95d8e9b47a1d501bbdfdd2bffaa7157df4/docs/zh.md) | 读取 Clang 洗牌掩码，证明每个值都移到另一个八字节半区。 | [`check_iff`](https://github.com/shencebebetterme/lean-crypto-tactics/blob/dd063b95d8e9b47a1d501bbdfdd2bffaa7157df4/CryptoAutomation/Shuffle.lean#L22) · [运行](PROJECTS.md#lean-crypto-tactics) |
| [lean-ml-dsa-codec](https://github.com/shencebebetterme/lean-ml-dsa-codec/blob/5a496bdff7cf75208bd3d501a5c75f6ae38bf463/docs/zh.md) | 证明 ML-DSA 签名通过格式解析后，重新编码可以逐字节还原输入。 | [`canonical`](https://github.com/shencebebetterme/lean-ml-dsa-codec/blob/5a496bdff7cf75208bd3d501a5c75f6ae38bf463/MlDsa/Rust.lean#L146) · [运行](PROJECTS.md#lean-ml-dsa-codec) |
| [lean-ml-kem-ntt](https://github.com/shencebebetterme/lean-ml-kem-ntt/blob/c3de70ddcfd96cb2a8e6045a3eaceb2dfe70f225/docs/zh.md) | 将 RustCrypto 实测公开字节与两个 ML-KEM 打包模型逐字节对照。 | [`both_encoders`](https://github.com/shencebebetterme/lean-ml-kem-ntt/blob/c3de70ddcfd96cb2a8e6045a3eaceb2dfe70f225/MlKem/Object/PackingReplay.lean#L18) · [运行](PROJECTS.md#lean-ml-kem-ntt) |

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

## 单独复核一条结论

两次四进程 Gloo 运行得到了完全相同的最终和，但第二次传错了中间值。下面的命令只需下载一个项目。它会核对新生成的证据与已提交的记录，再由 Lean 证明有故障的记录同时违背检查条件和传递语义。

```sh
python3 factory.py --root ../one-checkout clone lean-ai-labs --https
python3 factory.py --root ../one-checkout certify lean-ai-labs --profile MiniCollectives \
  --artifacts ../checked-ring --report ../ring.json
```

打开 `../checked-ring/MiniCollectives/FactoryControl.lean` 可读反证。请指定新的输出路径。省略 `--profile` 会复核所选项目的全部已列路径，使用 `--profile primary` 则只复核每个项目的主路径。[退出码与实测记录](evidence/README.md)说明如何区分业务拒绝与验证失败。

## 复现全部项目

```sh
./scripts/reproduce.sh ../proof-run --https
```

指定一个尚不存在的输出目录。脚本先测试总仓库，再构建所有[锁定版本](projects.json)，核对证明与示例链接，逐字节比较[十份离线报告](evidence/README.md)，最后运行各项目的离线测试。两个 RustCrypto 项目采用 `--lean` 模式。加 `--local` 可复用干净的同级项目目录。完整复现在 Linux 上验证，需要 `sha256sum` 等常用命令，无需远端工作流。

### 离线查看证书和反证

全量复验结束后，在干净的总仓检出中把实测输入与证明一起打包。

```sh
python3 -m factory.bundle --run ../proof-run --out ../verified
```

在本机打开 `../verified/lean-proofs/index.html`，可以逐项阅读假设、已验事实和结论，切换输入文件、Lean 证书和反证。[打包器](factory/bundle.py)还会写出带证据和校验清单的 ZIP。若前一步使用 `--local`，打包时加 `--root ..`。详见[核对范围](evidence/README.md)。

### 联合实验

七个跨仓库实验都可以单独阅读。[验证记录](evidence/README.md)列出每项实测的适用范围。

- [恢复训练](integrations/README.zh-CN.md)核对两份 PEFT 输出层和 DCP 的逐字节恢复，再对比打包训练、两进程 DDP 和独立样本的梯度。
- [核对实际交付](integrations/README.zh-CN.md)对比两条本地链上同一笔交易的不同执行结果。请求金额都是 1000，第二次实际只转了 999。

- [专家并行](examples/exchange.zh-CN.md)追踪两个 Gloo 进程之间的八项任务。收发两端都记录了 −5，专家实际应返回 −6。十次证书复验还识别出响应值相等时的任务编号错配。
- [链重组](evidence/reorg.json)追踪同一笔 Ganache 交易从第 3 块到第 4 块重新入链。两次构造的钱包和支付记录都通过各自检查，只有第二条日志属于给定规范链。
- [训练重放](examples/training.zh-CN.md)把 LoRA 权重合并、分布式重分片和样本打包串起来。在精确算术下，对比每一个因果前缀对应的投影结果和监督目标。
- [钱包与订单](examples/settlement.zh-CN.md)把已付款的交付定位到唯一调用和回执。只把订单号由 42 改成 43，两个独立检查仍然通过，联合检查却找不到匹配。
- [专家路由](examples/README.zh-CN.md)跟踪一个字节的变化，检查整数饱和如何影响专家选择、分发记录和仿射输出。本地打开 [index.html](index.html) 可调整输入并下载独立证明，用 `lean RouterCase.lean` 核验。

[![参考、配对和拆分修复的得分与选中专家](lab/route-zh.png)](examples/README.zh-CN.md)

## 审计能说明什么

[统一审计](factory/audit.lean.in) 检查受支持 Lake 布局下已跟踪库模块中每条定理的传递公理依赖，只允许 `propext`、`Classical.choice` 和 `Quot.sound`。计数包含私有及自动生成的引理，排除独立可执行入口、示例、测试和外置依赖。联合证明单独记录。声明数量无法衡量一项标准的覆盖率。具体模型假设和未验证的边界见各项目说明。

修改总仓库后可运行 `./scripts/check.sh`。[验证记录](evidence/README.md) 说明如何重新生成页面、运行可选对照和测试浏览器交互。
