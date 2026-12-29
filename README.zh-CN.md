# LeanFactory

[English](README.md) · [研究方向](DIRECTIONS.zh-CN.md) · [Apache-2.0](LICENSE)

<!-- begin generated directory -->

LeanFactory 汇集了 **24 个开源 Lean 4 验证库**，涵盖 AI 基础设施、数据系统、以太坊和密码学实现。

本仓库锁定各库的版本，提供统一命令，支持在本地[复验 64 组证明](evidence/README.md)。每个项目都能对照两份正例和一份反例。八条命令还有 24 份配套记录，其中两次 KV 重排未通过检查，但 Lean 证明逐请求事件流依然相同。

[运行手册](PROJECTS.md) · [正反例对照](evidence/COMPARISONS.md) · [从框架重新采集](evidence/SOURCES.md) · [下载离线黄页](https://github.com/shencebebetterme/LeanFactory/archive/refs/heads/main.zip)，解压后打开 [directory.html](directory.html)

<details>
<summary>推荐阅读路线</summary>

- **重放 Llama 打包训练和本地 ERC-20 交付** · `replay`<br>[lora](https://github.com/shencebebetterme/lean-lora/blob/1e172845c65b30f3ff1d759e84c5f9e38d4347ac/README.zh-CN.md) → [safetensors](https://github.com/shencebebetterme/lean-safetensors/blob/7c426b87ef479026069ee4f9125c6ab824914205/README.zh-CN.md) → [resharding](https://github.com/shencebebetterme/lean-resharding/blob/705b9e705c77e1ab2a4bec54c759c01d04e62090/README.zh-CN.md) → [seq-packing](https://github.com/shencebebetterme/lean-seq-packing/blob/43787e1061bbd5e403dba92a493916d485957b08/README.zh-CN.md) → [wallet-calls](https://github.com/shencebebetterme/lean-wallet-calls/blob/f4432be2d42185402ee39009ddb79bc01717686d/README.zh-CN.md) → [erc7683](https://github.com/shencebebetterme/lean-erc7683/blob/2fe855f7a0be688d6b1fe1e773023d80fd967053/README.zh-CN.md)
- **从梯度归一化读到专家分发与回传** · `parallel`<br>[seq-packing](https://github.com/shencebebetterme/lean-seq-packing/blob/43787e1061bbd5e403dba92a493916d485957b08/README.zh-CN.md) → [collectives](https://github.com/shencebebetterme/lean-collectives/blob/274a5507deeb18819d586604eb2525e31e7fe98b/README.zh-CN.md) → [moe-routing](https://github.com/shencebebetterme/lean-moe-routing/blob/f24018ccf15d7c2c3e2326e0b2b201d465cdbac8/README.zh-CN.md)
- **从 Parquet 行号追到过滤与 Arrow 嵌套写回** · `scan`<br>[parquet](https://github.com/shencebebetterme/lean-parquet/blob/f2e7123e9f86ac44e60fa0a56df5fbcad9836933/README.zh-CN.md) → [apache-arrow](https://github.com/shencebebetterme/lean-apache-arrow/blob/2b2ae21a3d87f485a3ca153dc2036aaa336e04d3/README.zh-CN.md)
- **链重组后，对照钱包确认与收据区间查询** · `branch`<br>[wallet-calls](https://github.com/shencebebetterme/lean-wallet-calls/blob/f4432be2d42185402ee39009ddb79bc01717686d/README.zh-CN.md) → [reorg](https://github.com/shencebebetterme/lean-reorg/blob/8e439b482414fc2dee23c989840d7202feb8c998/README.zh-CN.md)
- **从读错地址开始，跟着一个 token 找到专家** · `start`<br>[ai-labs](https://github.com/shencebebetterme/lean-ai-labs/blob/0d2a1a21887f5c5a84c4b9b6a440c6ea4cac81e1/README.zh-CN.md) → [dlpack](https://github.com/shencebebetterme/lean-dlpack/blob/13d95d8a18028781b9e7291b6d66ef00668d4726/README.zh-CN.md) → [moe-routing](https://github.com/shencebebetterme/lean-moe-routing/blob/f24018ccf15d7c2c3e2326e0b2b201d465cdbac8/README.zh-CN.md)
- **打包样本、合并 LoRA 适配器，再换分片加载权重** · `finetune`<br>[seq-packing](https://github.com/shencebebetterme/lean-seq-packing/blob/43787e1061bbd5e403dba92a493916d485957b08/README.zh-CN.md) → [lora](https://github.com/shencebebetterme/lean-lora/blob/1e172845c65b30f3ff1d759e84c5f9e38d4347ac/README.zh-CN.md) → [resharding](https://github.com/shencebebetterme/lean-resharding/blob/705b9e705c77e1ab2a4bec54c759c01d04e62090/README.zh-CN.md)
- **从权重文件一路读到格式转换、修复与路由** · `release`<br>[safetensors](https://github.com/shencebebetterme/lean-safetensors/blob/7c426b87ef479026069ee4f9125c6ab824914205/README.zh-CN.md) → [mxfp4-convert](https://github.com/shencebebetterme/lean-mxfp4-convert/blob/f7667eeb825d85002c7d1c088d88a1f775fbdfed/README.zh-CN.md) → [quant-audit](https://github.com/shencebebetterme/lean-quant-audit/blob/44112a064c00a51d32451e6b24b7ec5b048396e6/README.zh-CN.md) → [moe-routing](https://github.com/shencebebetterme/lean-moe-routing/blob/f24018ccf15d7c2c3e2326e0b2b201d465cdbac8/README.zh-CN.md)
- **从钱包批次读到订单结算、预算与金库份额** · `ledger`<br>[wallet-calls](https://github.com/shencebebetterme/lean-wallet-calls/blob/f4432be2d42185402ee39009ddb79bc01717686d/README.zh-CN.md) → [erc7683](https://github.com/shencebebetterme/lean-erc7683/blob/2fe855f7a0be688d6b1fe1e773023d80fd967053/README.zh-CN.md) → [agent-payments](https://github.com/shencebebetterme/lean-agent-payments/blob/b2500a1cb320f191173dca551a3c958f5b65c515/README.zh-CN.md) → [reorg](https://github.com/shencebebetterme/lean-reorg/blob/8e439b482414fc2dee23c989840d7202feb8c998/README.zh-CN.md) → [erc-vaults](https://github.com/shencebebetterme/lean-erc-vaults/blob/1ee6898df802dfd3ddeb975da28c4d6ab0b44b5e/README.zh-CN.md)
- **从有限查表读到实现正确性证明** · `source`<br>[crypto-tactics](https://github.com/shencebebetterme/lean-crypto-tactics/blob/38957eefe59be5b0e0ed4fb556c1083f89e8c02c/docs/zh.md) → [ml-dsa-codec](https://github.com/shencebebetterme/lean-ml-dsa-codec/blob/794176efe658ba8029e5b9b73d5452746ef5510b/docs/zh.md) → [ml-kem-ntt](https://github.com/shencebebetterme/lean-ml-kem-ntt/blob/8dde030cb4d9db1569b5f7932327c7255c6b7f60/docs/zh.md)

</details>

## 按主题找项目

### 训练与教学

| 项目 | 可以检查什么 | 证明与演示 |
|---|---|---|
| [lean-collectives](https://github.com/shencebebetterme/lean-collectives/blob/274a5507deeb18819d586604eb2525e31e7fe98b/README.zh-CN.md) · 新建 | 重放三个进程的六种 Gloo 通信，检查不等长 AllToAll 切分与逐元素传输。 | [`accepted_semantics`](https://github.com/shencebebetterme/lean-collectives/blob/274a5507deeb18819d586604eb2525e31e7fe98b/Collectives.lean#L504) · [运行](PROJECTS.md#lean-collectives) |
| [lean-ai-labs](https://github.com/shencebebetterme/lean-ai-labs/blob/0d2a1a21887f5c5a84c4b9b6a440c6ea4cac81e1/README.zh-CN.md) | 八个教学实验，从九组 GPU 地址探针到 PyTorch FX 带种子梯度复验。 | [`need_nine`](https://github.com/shencebebetterme/lean-ai-labs/blob/0d2a1a21887f5c5a84c4b9b6a440c6ea4cac81e1/MiniGPU/LowerBound.lean#L51) · [运行](PROJECTS.md#lean-ai-labs) |
| [lean-seq-packing](https://github.com/shencebebetterme/lean-seq-packing/blob/43787e1061bbd5e403dba92a493916d485957b08/README.zh-CN.md) · 扩展 | 检查 TRL 打包、Llama 注意力隔离和移位监督，核对 DDP 归一化损失和全部 64 个探针梯度。 | [`objective_equivalence`](https://github.com/shencebebetterme/lean-seq-packing/blob/43787e1061bbd5e403dba92a493916d485957b08/Packing/SFT/Objective.lean#L115) · [运行](PROJECTS.md#lean-seq-packing) |
| [lean-lora](https://github.com/shencebebetterme/lean-lora/blob/1e172845c65b30f3ff1d759e84c5f9e38d4347ac/README.zh-CN.md) | 检查两种权重布局下的 PEFT LoRA 合并。精确算术下输出等价，FP16 样例却得到 6144 和 6148。 | [`accepts_iff_all_inputs`](https://github.com/shencebebetterme/lean-lora/blob/1e172845c65b30f3ff1d759e84c5f9e38d4347ac/Lora/Merge.lean#L136) · [运行](PROJECTS.md#lean-lora) |
| [lean-resharding](https://github.com/shencebebetterme/lean-resharding/blob/705b9e705c77e1ab2a4bec54c759c01d04e62090/README.zh-CN.md) · 扩展 | 核对 Hugging Face 索引和 PyTorch DCP 恢复的每个字节，再按参数名检查 AdamW 状态。 | [`verify_byte`](https://github.com/shencebebetterme/lean-resharding/blob/705b9e705c77e1ab2a4bec54c759c01d04e62090/Reshard/Dense.lean#L177) · [运行](PROJECTS.md#lean-resharding) |

### 数据与权重

| 项目 | 可以检查什么 | 证明与演示 |
|---|---|---|
| [lean-parquet](https://github.com/shencebebetterme/lean-parquet/blob/f2e7123e9f86ac44e60fa0a56df5fbcad9836933/README.zh-CN.md) · 新建 | 按 SQL 三值逻辑检查 Parquet 行组剪枝，重放时间戳跨午夜时的漏行案例。 | [`accepted_preserves_positions`](https://github.com/shencebebetterme/lean-parquet/blob/f2e7123e9f86ac44e60fa0a56df5fbcad9836933/Parquet.lean#L220) · [运行](PROJECTS.md#lean-parquet) |
| [lean-apache-arrow](https://github.com/shencebebetterme/lean-apache-arrow/blob/2b2ae21a3d87f485a3ca153dc2036aaa336e04d3/README.zh-CN.md) | 按 ID 核对 Arrow 推理结果。四行全部换位，逐条预测依然相同。 | [`uniqueTake`](https://github.com/shencebebetterme/lean-apache-arrow/blob/2b2ae21a3d87f485a3ca153dc2036aaa336e04d3/Arrow/Replay.lean#L186) · [运行](PROJECTS.md#lean-apache-arrow) |
| [lean-safetensors](https://github.com/shencebebetterme/lean-safetensors/blob/7c426b87ef479026069ee4f9125c6ab824914205/README.zh-CN.md) | 核对权重文件，定位 BF16 转 INT8 时绝对值从 64 变成 63 的位置。 | [`changed`](https://github.com/shencebebetterme/lean-safetensors/blob/7c426b87ef479026069ee4f9125c6ab824914205/SafeTensors/BF16Matrix.lean#L213) · [运行](PROJECTS.md#lean-safetensors) |
| [lean-dlpack](https://github.com/shencebebetterme/lean-dlpack/blob/13d95d8a18028781b9e7291b6d66ef00668d4726/README.zh-CN.md) | 检查 CPU 视图和所有权。两个视图都没越界，转置依然可能读错地址。 | [`same_reads`](https://github.com/shencebebetterme/lean-dlpack/blob/13d95d8a18028781b9e7291b6d66ef00668d4726/DLPack/Handoff.lean#L104) · [运行](PROJECTS.md#lean-dlpack) |
| [lean-mxfp4-convert](https://github.com/shencebebetterme/lean-mxfp4-convert/blob/f7667eeb825d85002c7d1c088d88a1f775fbdfed/README.zh-CN.md) | 核对 GPT-OSS 的 gate/up 重排，证明有限 BF16 输入的精确仿射值保持不变。 | [`accepted_bf16`](https://github.com/shencebebetterme/lean-mxfp4-convert/blob/f7667eeb825d85002c7d1c088d88a1f775fbdfed/ModelConversion/Activation.lean#L49) · [运行](PROJECTS.md#lean-mxfp4-convert) |

### 编译与推理

| 项目 | 可以检查什么 | 证明与演示 |
|---|---|---|
| [lean-stablehlo](https://github.com/shencebebetterme/lean-stablehlo/blob/99b9a33b6340ed4f934adfdef2a9f89c26ddcf0c/README.zh-CN.md) · 扩展 | 核对部署形状范围与步长能否保证 JAX 导出的符号 reshape、slice 和 broadcast 约束。 | [`Request.same_reads`](https://github.com/shencebebetterme/lean-stablehlo/blob/99b9a33b6340ed4f934adfdef2a9f89c26ddcf0c/StableHLO/Profile.lean#L189) · [运行](PROJECTS.md#lean-stablehlo) |
| [lean-microscaling](https://github.com/shencebebetterme/lean-microscaling/blob/0a7dc3a62431ae6478bac3302c139977cb63ec73/README.zh-CN.md) | 检查 GGML MXFP4 × Q8_0 每步的累加值。即使最终字相同，也能发现中途的偏差。 | [`Capture.accepted`](https://github.com/shencebebetterme/lean-microscaling/blob/0a7dc3a62431ae6478bac3302c139977cb63ec73/Microscaling/GGML/Replay.lean#L175) · [运行](PROJECTS.md#lean-microscaling) |
| [lean-quantization](https://github.com/shencebebetterme/lean-quantization/blob/81f72ef5b8204e0163001e0e85f522978d071080/README.zh-CN.md) | 核验 ONNX 和 ORT 实测 INT8 全表，判断能否用一次 TOSA 缩放复现。 | [`word_at`](https://github.com/shencebebetterme/lean-quantization/blob/81f72ef5b8204e0163001e0e85f522978d071080/Quantization/MeasuredTrace.lean#L101) · [运行](PROJECTS.md#lean-quantization) |
| [lean-quant-audit](https://github.com/shencebebetterme/lean-quant-audit/blob/44112a064c00a51d32451e6b24b7ec5b048396e6/README.zh-CN.md) | 核对写回的 U8 × S8 修复，证明任意配对都安全且残差绝对值之和最小。 | [`verify_sound`](https://github.com/shencebebetterme/lean-quant-audit/blob/44112a064c00a51d32451e6b24b7ec5b048396e6/DeploymentAudit/Plan.lean#L236) · [运行](PROJECTS.md#lean-quant-audit) |
| [lean-moe-routing](https://github.com/shencebebetterme/lean-moe-routing/blob/f24018ccf15d7c2c3e2326e0b2b201d465cdbac8/README.zh-CN.md) · 扩展 | 追踪两次 Gloo AllToAll 的专家任务，逆置换后将加权输出与单进程参考结果比较。 | [`combined_exact`](https://github.com/shencebebetterme/lean-moe-routing/blob/f24018ccf15d7c2c3e2326e0b2b201d465cdbac8/Moe/Parallel.lean#L337) · [运行](PROJECTS.md#lean-moe-routing) |

### 钱包与 Web3

| 项目 | 可以检查什么 | 证明与演示 |
|---|---|---|
| [lean-reorg](https://github.com/shencebebetterme/lean-reorg/blob/8e439b482414fc2dee23c989840d7202feb8c998/README.zh-CN.md) · 新建 | 重放链分叉、重复通知和断线补扫，将增量索引与规范链日志全量重建结果逐条比对。 | [`recovery_sound`](https://github.com/shencebebetterme/lean-reorg/blob/8e439b482414fc2dee23c989840d7202feb8c998/Reorg/Recovery.lean#L171) · [运行](PROJECTS.md#lean-reorg) |
| [lean-wallet-calls](https://github.com/shencebebetterme/lean-wallet-calls/blob/f4432be2d42185402ee39009ddb79bc01717686d/README.zh-CN.md) · 扩展 | 核对 EIP-5792 能力协商、atomicRequired 与降级条件，追踪 viem 请求在 Anvil 中的执行、日志和回滚。 | [`confirmed_atomic`](https://github.com/shencebebetterme/lean-wallet-calls/blob/f4432be2d42185402ee39009ddb79bc01717686d/Wallet/Evm.lean#L255) · [运行](PROJECTS.md#lean-wallet-calls) |
| [lean-erc7683](https://github.com/shencebebetterme/lean-erc7683/blob/2fe855f7a0be688d6b1fe1e773023d80fd967053/README.zh-CN.md) | 重放 ERC-7683 resolver 订单。核对履约条件和收款人，再看 110 个托管单位如何分成 101 付款和 9 退款。 | [`checked_accounting`](https://github.com/shencebebetterme/lean-erc7683/blob/2fe855f7a0be688d6b1fe1e773023d80fd967053/Intents/Check.lean#L65) · [运行](PROJECTS.md#lean-erc7683) |
| [lean-agent-payments](https://github.com/shencebebetterme/lean-agent-payments/blob/b2500a1cb320f191173dca551a3c958f5b65c515/README.zh-CN.md) | 重放 AP2 与 x402 结算。确认丢失后依靠持久日志恢复，避免重复发放许可。 | [`permit_once`](https://github.com/shencebebetterme/lean-agent-payments/blob/b2500a1cb320f191173dca551a3c958f5b65c515/Payments/Recovery.lean#L178) · [运行](PROJECTS.md#lean-agent-payments) |
| [lean-erc-vaults](https://github.com/shencebebetterme/lean-erc-vaults/blob/1ee6898df802dfd3ddeb975da28c4d6ab0b44b5e/README.zh-CN.md) · 扩展 | 重放本地 EVM 金库的计息、管理费和业绩费策略，核对守恒与高水位。 | [`every_reading`](https://github.com/shencebebetterme/lean-erc-vaults/blob/1ee6898df802dfd3ddeb975da28c4d6ab0b44b5e/Vault/Accrual/Ledger.lean#L227) · [运行](PROJECTS.md#lean-erc-vaults) |
| [lean-eth-requests](https://github.com/shencebebetterme/lean-eth-requests/blob/cc4ef785b08e9edf1b1ad759827ab1b78c29bfc3/README.zh-CN.md) | 从本地 EVM 采集记录还原 Electra 载荷，并拒绝只有类型字节的 Prague 请求。 | [`payload_sound`](https://github.com/shencebebetterme/lean-eth-requests/blob/cc4ef785b08e9edf1b1ad759827ab1b78c29bfc3/Prague/Evidence.lean#L33) · [运行](PROJECTS.md#lean-eth-requests) |

### 实现正确性

| 项目 | 可以检查什么 | 证明与演示 |
|---|---|---|
| [lean-crypto-tactics](https://github.com/shencebebetterme/lean-crypto-tactics/blob/38957eefe59be5b0e0ed4fb556c1083f89e8c02c/docs/zh.md) | 读取 Clang 洗牌掩码，证明每个值都移到另一个八字节半区。 | [`check_iff`](https://github.com/shencebebetterme/lean-crypto-tactics/blob/38957eefe59be5b0e0ed4fb556c1083f89e8c02c/CryptoAutomation/Shuffle.lean#L22) · [运行](PROJECTS.md#lean-crypto-tactics) |
| [lean-ml-dsa-codec](https://github.com/shencebebetterme/lean-ml-dsa-codec/blob/794176efe658ba8029e5b9b73d5452746ef5510b/docs/zh.md) | 证明 ML-DSA 签名通过格式解析后，重新编码可以逐字节还原输入。 | [`canonical`](https://github.com/shencebebetterme/lean-ml-dsa-codec/blob/794176efe658ba8029e5b9b73d5452746ef5510b/MlDsa/Rust.lean#L146) · [运行](PROJECTS.md#lean-ml-dsa-codec) |
| [lean-ml-kem-ntt](https://github.com/shencebebetterme/lean-ml-kem-ntt/blob/8dde030cb4d9db1569b5f7932327c7255c6b7f60/docs/zh.md) | 将 RustCrypto 实测公开字节与两个 ML-KEM 打包模型逐字节对照。 | [`both_encoders`](https://github.com/shencebebetterme/lean-ml-kem-ntt/blob/8dde030cb4d9db1569b5f7932327c7255c6b7f60/MlKem/Object/PackingReplay.lean#L18) · [运行](PROJECTS.md#lean-ml-kem-ntt) |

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

要检查同一命令下的两份输入能否误用对方的证书，可以运行 `python3 factory.py --root ../one-checkout crosscheck lean-ai-labs --report ../pairs.json`。这会核对该项目 [BatchNorm 对照](evidence/COMPARISONS.md)的全部 81 种配对，覆盖等价的 JSON 写法和同一拒绝记录的两种版本。[验证记录](evidence/README.md)说明如何读退出码矩阵。

另有两组[实测与反例](evidence/CONTROL_CASES.md#相同的观测能否支持不同的结论)。翻转 PEFT 权重的一位，原样本输出不变，125 个 CPU 测试输入中却有 56 个输出改变。两份钱包记录的收据完全相同，同一条日志却归属不同的调用。

[改变输入后，原定理还成立吗？](evidence/VARIANTS.zh-CN.md) 32 份派生的拒绝样本中，有 9 份仍满足原结论。可逐一重签、做内核复验，并与本地框架实测对照。

[从编译后的 Lean 记录读回字段](evidence/READBACK.zh-CN.md)。独立重建 24 个项目的 160 份输入，核对证书实际使用的值，逐对证明同一命令下的不同输入至少有一处可观测的差异。

[逐项审阅 64 条路径的前提](evidence/PREMISES.zh-CN.md)。每项分别列出对输入直接检查的事实、由此推出的结论和仍需信任的条件。

[追踪定理实际使用的证据](evidence/DERIVATIONS.zh-CN.md)。重新签发 123 份证书，从编译后的证明项核对见证和库定理的使用位置。七个小例子展示了为什么一个正确的证明也可能提及两者却没有用到它们。

用 Git 和 Python [独立复算关键数值](evidence/RECOMPUTE.zh-CN.md)。以下两份缓存记录的 logits 完全相同，只有一次读取位置不同。

```sh
python3 factory.py --root ../one-checkout clone lean-seq-packing --https
python3 -S -m factory.recompute --root ../one-checkout --check --diff R15 R16 kv-decode
```

## 复现全部项目

```sh
./scripts/reproduce.sh ../proof-run --https
```

指定一个尚不存在的输出目录。脚本先测试总仓库，再构建所有[锁定版本](projects.json)，核对证明与示例链接，逐字节比较[十二份离线报告](evidence/README.md)，最后运行各项目的离线测试。两个 RustCrypto 项目采用 `--lean` 模式。加 `--local` 可复用干净的同级项目目录。完整复现在 Linux 上验证，需要 `sha256sum` 等常用命令，无需远端工作流。

### 离线查看证书和反证

全量复验结束后，在干净的总仓检出中把实测输入与证明一起打包。

```sh
python3 -m factory.bundle --run ../proof-run --out ../verified
python3 -m factory.bundle --run ../proof-run --verify ../verified/lean-proofs.zip
```

在本机打开 `../verified/lean-proofs/index.html`，可以逐项阅读假设、已验事实和结论，切换输入文件、Lean 证书和反证。[打包器](factory/bundle.py)还会写出带证据和校验清单的 ZIP。把 `--verify` 后的路径换成收到的 ZIP，即可与自己的可信复验结果逐字节比对，全程无需解压待验文件。前一步若用 `--local`，两条命令均加 `--root ..`。详见[核对范围](evidence/README.md)。

### 联合实验

九个跨仓库实验都可以单独阅读。[验证记录](evidence/README.md)列出每项实测的适用范围。

- [PyTorch 训练](integrations/README.zh-CN.md#恢复的是哪个适配器) · 两个 LoRA 检查点都通过了同一项测试，损失却分别是 3.121 和 3.984。从恢复的权重追到打包后的 Llama 批次，定位差异。
- [本地以太坊支付](integrations/README.zh-CN.md#受益人是否收到-1000-个单位) · 两笔交易的回执都显示成功。核对转账日志，查看为什么第二条链上转账 1,000 却只到账 999。

![比较两个 LoRA 输出层在 7 个监督位置的实际损失](directory/preview-zh.png)

- [链重组后的钱包交付](examples/branch.zh-CN.md)对照三次 Viem 等待、逐笔收据和 Anvil 区间查询。替换交易把条目 9 的 3 个单位记到条目 8，三笔收据都成功，总数也是 13。
- [从 Parquet 到 Arrow](examples/scan.zh-CN.md)核对每个子项所属的文件行和行内位置。8 个值全部正确，仍有 4 个子项从第 16 行错记到第 3 行。
- [专家并行](examples/exchange.zh-CN.md)追踪两个 Gloo 进程之间的八项任务。收发两端都记录了 −5，专家实际应返回 −6。[工作进程证明](examples/WorkerExchange.lean)还识别出被 ReLU 掩盖的输入错读。
- [链重组](evidence/reorg.json)追踪同一笔 Ganache 交易从第 3 块到第 4 块重新入链。两次构造的钱包和支付记录都通过各自检查，只有第二条日志属于给定规范链。
- [训练重放](examples/training.zh-CN.md)把 LoRA 权重合并、分布式重分片和样本打包串起来。在精确算术下，对比每一个因果前缀对应的投影结果和监督目标。
- [钱包与订单](examples/settlement.zh-CN.md)把已付款的交付定位到唯一调用和回执。只把订单号由 42 改成 43，两个独立检查仍然通过，联合检查却找不到匹配。
- [专家路由](examples/README.zh-CN.md)跟踪一个字节的变化，检查整数饱和如何影响专家选择、分发记录和仿射输出。本地打开 [index.html](index.html) 可调整输入并下载独立证明，用 `lean RouterCase.lean` 核验。

[![参考、配对和拆分修复的得分与选中专家](lab/route-zh.png)](examples/README.zh-CN.md)

## 审计能说明什么

[统一审计](factory/audit.lean.in) 检查受支持 Lake 布局下已跟踪库模块中每条定理的传递公理依赖，只允许 `propext`、`Classical.choice` 和 `Quot.sound`。计数包含私有及自动生成的引理，排除独立可执行入口、示例、测试和外置依赖。联合证明单独记录。声明数量无法衡量一项标准的覆盖率。具体模型假设和未验证的边界见各项目说明。

修改总仓库后可运行 `./scripts/check.sh`。[验证记录](evidence/README.md) 说明如何重新生成页面、运行可选对照和测试浏览器交互。
