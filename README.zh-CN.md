# LeanFactory

[English](README.md) · [找项目](#按主题找项目) · [论文](#论文) · [联合实验](#联合实验) · [运行手册](PROJECTS.md) · [研究方向](DIRECTIONS.zh-CN.md) · [Apache-2.0](LICENSE) · [13 个工业案例](examples/industrial.zh-CN.md)

**[接入自己的系统做上线验收](integrations/ACCEPTANCE.zh-CN.md)** · [权重与 KV 复用](integrations/serving/README.zh-CN.md) · [Iceberg 升级](integrations/iceberg/README.zh-CN.md) · [跨链到账](integrations/rpc/README.zh-CN.md)

<!-- begin generated directory -->

用 **37 个 Lean 4 验证库** 检查模型训练、数据处理、以太坊交易和密码学实现。[本地复验 90 项检查](evidence/README.md)。

> **两条 DataFusion 查询都扫描了 11 行。其中一条漏掉了行号 3。**

在同一份 Parquet 文件中，筛选 1970 年 1 月 3 日前（`R`）、日内时间为 01:00（`T`）的记录。移动 `IS TRUE` 不应改变通过 `WHERE` 的行。

| 过滤条件 | 保留组 | 扫描行数 | 返回行号 |
|---|---|---:|---|
| [`R AND (T IS TRUE)`](https://github.com/shencebebetterme/lean-parquet/blob/596b55335c4d46d859f77007db90dc3d23ab4c27/examples/groups-safe.json) | 1, 3, 5 | 11 | 3, 9, 10, 16 |
| [`(R IS TRUE) AND T`](https://github.com/shencebebetterme/lean-parquet/blob/596b55335c4d46d859f77007db90dc3d23ab4c27/examples/groups-unsafe.json) | 3, 4, 5 | 11 | 9, 10, 16 |

第 1 组从 23:00 跨到次日 02:00。只看两个端点的时刻，会漏掉中间的 01:00。保留组号来自单独执行的扫描节点，返回行号来自完整查询。

在总仓库根目录运行。需要 Git、Bash、Python 3.11+、C 编译器和 [Lean 4.35.0](lean-toolchain)，无需安装 DataFusion。

```sh
python3 factory.py --root ../one-checkout \
  clone lean-parquet --https
python3 factory.py --root ../one-checkout \
  certify lean-parquet --profile groups
```

`groups` 复验三份记录。总仓命令退出 0 表示两份正例通过，表中第二条查询（`groups-unsafe.json`）按预期被拒绝。

[查看证明和假设](evidence/PREMISES.zh-CN.md#groups) · [继续追踪 Arrow 写回](examples/scan.zh-CN.md)

## 按主题找项目

[训练与教学](#训练与教学) · [数据与权重](#数据与权重) · [编译与推理](#编译与推理) · [钱包与 Web3](#钱包与-web3) · [存储、计费与工业数据](#存储、计费与工业数据) · [实现正确性](#实现正确性)

每个项目都选取了[两份正例和一份反例](evidence/COMPARISONS.md)。点击项目名看分步复现，点击“反例”看输入，点击“前提”看证明范围和仍需信任的部分。

### 训练与教学

| 项目 | 能检查什么，实测发现了什么 |
|---|---|
| **[lean-collectives](https://github.com/shencebebetterme/lean-collectives/blob/bdbca11a4524680da9047789a8194b87769707af/README.zh-CN.md)**<br>[运行](PROJECTS.md#lean-collectives) · [反例](https://github.com/shencebebetterme/lean-collectives/blob/bdbca11a4524680da9047789a8194b87769707af/examples/overlap-cycle.json) · [前提](evidence/PREMISES.zh-CN.md#overlap) | **检查三个重叠 Gloo 子组在阻塞等待模型下能否推进。**<br>rank 0 等待 150 毫秒超时，补交缺失调用后重试，六次组内通信的观测与正例完全一致。 |
| **[lean-ai-labs](https://github.com/shencebebetterme/lean-ai-labs/blob/e194a367848575ab1649397b5c38721dad634e11/README.zh-CN.md)**<br>[运行](PROJECTS.md#lean-ai-labs) · [反例](https://github.com/shencebebetterme/lean-ai-labs/blob/e194a367848575ab1649397b5c38721dad634e11/examples/batchnorm/checkpoint.json) · [前提](evidence/PREMISES.zh-CN.md#batchnorm) | **从初态和有序批次重建 PyTorch BatchNorm1d 各步状态。**<br>整层激活检查点重算使四个逻辑批次计数翻倍，14 个训练输出刻度仍相同，4 个评估刻度全部改变。 |
| **[lean-seq-packing](https://github.com/shencebebetterme/lean-seq-packing/blob/cd3bff7443a3f9d7897119067fc2aaa8f0211a97/README.zh-CN.md)**<br>[运行](PROJECTS.md#lean-seq-packing) · [反例](https://github.com/shencebebetterme/lean-seq-packing/blob/cd3bff7443a3f9d7897119067fc2aaa8f0211a97/examples/kv/stale.json) · [前提](evidence/PREMISES.zh-CN.md#kv-decode) | **跟踪 Llama DynamicCache 的左填充、行交换、分块解码与缩批。**<br>漏掉最后一层的行交换，80 个 logit 中有 40 个改变，10 次贪心选择却全部相同。 |
| **[lean-lora](https://github.com/shencebebetterme/lean-lora/blob/875e25e44dca918b471f59b521c8c7cc9a35cdc0/README.zh-CN.md)**<br>[运行](PROJECTS.md#lean-lora) · [反例](https://github.com/shencebebetterme/lean-lora/blob/875e25e44dca918b471f59b521c8c7cc9a35cdc0/examples/mixed-bad.json) · [前提](evidence/PREMISES.zh-CN.md#mixed) | **检查单层 PEFT 混批和多适配器合并。**<br>两行错派仍保留全部 60 个实测输出，换成基向量后有理数映射分别给出 3/2 与 7/2。 |
| **[lean-resharding](https://github.com/shencebebetterme/lean-resharding/blob/3a463d860c070260e4dcf848d63b313bfe4921a6/README.zh-CN.md)**<br>[运行](PROJECTS.md#lean-resharding) · [反例](https://github.com/shencebebetterme/lean-resharding/blob/3a463d860c070260e4dcf848d63b313bfe4921a6/examples/continuation/rng-drift.json) · [前提](evidence/PREMISES.zh-CN.md#continuation) | **在共同的确定性运算假设下恢复固定的采样顺序、CPU dropout、StepLR 和 AdamW。**<br>多抽一次随机数就改变首步全部 17 个更新值。 |
| **[lean-weight-sync](https://github.com/shencebebetterme/lean-weight-sync/blob/a22c1e2903c391c7e5f3aa5f31c4e4673a152492/README.zh-CN.md)**<br>[运行](PROJECTS.md#lean-weight-sync) · [反例](https://github.com/shencebebetterme/lean-weight-sync/blob/a22c1e2903c391c7e5f3aa5f31c4e4673a152492/examples/bad.json) · [前提](evidence/PREMISES.zh-CN.md#weight-sync) | **跟踪训练端的 BF16 gate 与 up 投影，核对张量并行加载和采样区间。**<br>版本标签已经更新，一个进程仍在使用上一版的部分权重。 |
| **[lean-nccl-trace](https://github.com/shencebebetterme/lean-nccl-trace/blob/36139c6dce4747c8015063c5dee66378bed0d176/README.zh-CN.md)**<br>[运行](PROJECTS.md#lean-nccl-trace) · [反例](https://github.com/shencebebetterme/lean-nccl-trace/blob/36139c6dce4747c8015063c5dee66378bed0d176/examples/bad.json) · [前提](evidence/PREMISES.zh-CN.md#nccl-trace) | **对照 PyTorch Flight Recorder 通信记录与 DDP 梯度桶的参数归属。**<br>一个进程的参数次序不同，梯度分给了错误的参数，两边的总和都是 40。 |

### 数据与权重

| 项目 | 能检查什么，实测发现了什么 |
|---|---|
| **[lean-parquet](https://github.com/shencebebetterme/lean-parquet/blob/596b55335c4d46d859f77007db90dc3d23ab4c27/README.zh-CN.md)**<br>[运行](PROJECTS.md#lean-parquet) · [反例](https://github.com/shencebebetterme/lean-parquet/blob/596b55335c4d46d859f77007db90dc3d23ab4c27/examples/groups-unsafe.json) · [前提](evidence/PREMISES.zh-CN.md#groups) | **对照时间戳过滤下的 DataFusion 叶节点记录和有序全表结果。**<br>两个计划都保留三组、扫描 11 行，其中一个漏掉行号 3。叶节点单独执行采集。 |
| **[lean-apache-arrow](https://github.com/shencebebetterme/lean-apache-arrow/blob/86683d43c5eb6344d6d3114156dee9ab8496c5fb/README.zh-CN.md)**<br>[运行](PROJECTS.md#lean-apache-arrow) · [反例](https://github.com/shencebebetterme/lean-apache-arrow/blob/86683d43c5eb6344d6d3114156dee9ab8496c5fb/examples/nested-local.json) · [前提](evidence/PREMISES.zh-CN.md#nested) | **过滤切片后的可空结构体列表，逐项核对 IPC 写回的文件行号、行组、组内行号和子项位置。**<br>把块内父索引用于全表，会把第 16 行的四个子项写到第 3 行，八项载荷仍完全一致。 |
| **[lean-safetensors](https://github.com/shencebebetterme/lean-safetensors/blob/db72acaf03d928368b5cb6b8701448b3f37b4b3a/README.zh-CN.md)**<br>[运行](PROJECTS.md#lean-safetensors) · [反例](https://github.com/shencebebetterme/lean-safetensors/blob/db72acaf03d928368b5cb6b8701448b3f37b4b3a/examples/ties/split.json) · [前提](evidence/PREMISES.zh-CN.md#ties) | **核对 Safetensors 严格加载前后的 PyTorch 参数身份与视图偏移。**<br>两个参数仍共享存储，16 个初始读数和损失 74 均相同，一步 SGD 后 8 个物理位置的结果全部不同。 |
| **[lean-dlpack](https://github.com/shencebebetterme/lean-dlpack/blob/0ea83bacdbf1fd0cc48133157af08f76622c1d6e/README.zh-CN.md)**<br>[运行](PROJECTS.md#lean-dlpack) · [反例](https://github.com/shencebebetterme/lean-dlpack/blob/0ea83bacdbf1fd0cc48133157af08f76622c1d6e/examples/lifetime/numpy-bad.json) · [前提](evidence/PREMISES.zh-CN.md#lifetime) | **跟踪 NumPy CPU 顺序接管、丢弃和拒收 DLPack。**<br>用视图代替复制会把回调从事件 8 推迟到 13，16 个读数和三次回调总数都不变。 |
| **[lean-mxfp4-convert](https://github.com/shencebebetterme/lean-mxfp4-convert/blob/adf09eec983af1bf45aac797054413572ec9c729/README.zh-CN.md)**<br>[运行](PROJECTS.md#lean-mxfp4-convert) · [反例](https://github.com/shencebebetterme/lean-mxfp4-convert/blob/adf09eec983af1bf45aac797054413572ec9c729/examples/shards/misaligned.json) · [前提](evidence/PREMISES.zh-CN.md#mxfp4-shards) | **用 Transformers 与 Gloo 分三段载入 GPT-OSS MXFP4。**<br>高半字节起点向下对齐到字节，192 个 BF16 字中有 99 个改变。全 1 输入的两个输出均相同，基向量的两个输出均改变。 |

### 编译与推理

| 项目 | 能检查什么，实测发现了什么 |
|---|---|
| **[lean-stablehlo](https://github.com/shencebebetterme/lean-stablehlo/blob/879be2a438140af91371bb5771abf6762b520ca3/README.zh-CN.md)**<br>[运行](PROJECTS.md#lean-stablehlo) · [反例](https://github.com/shencebebetterme/lean-stablehlo/blob/879be2a438140af91371bb5771abf6762b520ca3/examples/window/omitted.json) · [前提](evidence/PREMISES.zh-CN.md#window) | **核对 JAX 转置部署下动态写入和读取的四个有符号索引区间。**<br>去掉写行的负索引修正后，XLA CPU 实测 26 个输出值全部相同，18 个来源地址却改变。 |
| **[lean-microscaling](https://github.com/shencebebetterme/lean-microscaling/blob/46ee5cfedfd9a4a2ea1918b77f537d89937bbdb2/README.zh-CN.md)**<br>[运行](PROJECTS.md#lean-microscaling) · [反例](https://github.com/shencebebetterme/lean-microscaling/blob/46ee5cfedfd9a4a2ea1918b77f537d89937bbdb2/examples/narrow-below.json) · [前提](evidence/PREMISES.zh-CN.md#narrow) | **复算 NumPy CPU 的 MXFP4 块点积、binary32 总和和 binary16 转换。**<br>只改一个通道的符号，精确点积最近的半精度字从 3c02 变成 3c01，两级舍入却仍各自正确并且读数不变。 |
| **[lean-quantization](https://github.com/shencebebetterme/lean-quantization/blob/1cc0b4125c2c6ecf3dc7b3b4fd906bbc06b36687/README.zh-CN.md)**<br>[运行](PROJECTS.md#lean-quantization) · [反例](https://github.com/shencebebetterme/lean-quantization/blob/1cc0b4125c2c6ecf3dc7b3b4fd906bbc06b36687/examples/axis/omitted.json) · [前提](evidence/PREMISES.zh-CN.md#qdq-axis) | **检查 ONNX 逐轴 INT8 QDQ 跨转置改写。**<br>漏写新轴使 18 个量化编码中的 12 个变化，校准输出全部一致。换一个输入后 ORT CPU 出现七个输出差异。 |
| **[lean-quant-audit](https://github.com/shencebebetterme/lean-quant-audit/blob/0857e2793bfcd5b00670848fe207c81b99656b3c/README.zh-CN.md)**<br>[运行](PROJECTS.md#lean-quant-audit) · [反例](https://github.com/shencebebetterme/lean-quant-audit/blob/0857e2793bfcd5b00670848fe207c81b99656b3c/examples/vnni-bad-count.json) · [前提](evidence/PREMISES.zh-CN.md#vnni) | **核对 U8 × S8 投影的两个 VNNI 累加器并对照 ONNX Runtime CPU。**<br>零点交叉项把实际的 48 个字节按逻辑长度 37 计入，输出增加 21,131。 |
| **[lean-moe-routing](https://github.com/shencebebetterme/lean-moe-routing/blob/08b989a71a9d4b2bfc41b4283ff851e002dcd9f9/README.zh-CN.md)**<br>[运行](PROJECTS.md#lean-moe-routing) · [反例](https://github.com/shencebebetterme/lean-moe-routing/blob/08b989a71a9d4b2bfc41b4283ff851e002dcd9f9/examples/workers-bad.json) · [前提](evidence/PREMISES.zh-CN.md#workers) | **逐一核对专家读取的输入、本地权重和 ReLU 激活与整数参考实现。**<br>一次错读能通过三轮 Gloo 通信，所有合并值仍相同。 |
| **[lean-kv-cache](https://github.com/shencebebetterme/lean-kv-cache/blob/98cad7d03fc9b451787174b1c2d4ccf403c134fc/README.zh-CN.md)**<br>[运行](PROJECTS.md#lean-kv-cache) · [反例](https://github.com/shencebebetterme/lean-kv-cache/blob/98cad7d03fc9b451787174b1c2d4ccf403c134fc/examples/bad.json) · [前提](evidence/PREMISES.zh-CN.md#kv-cache) | **检查 Llama 命中前缀时，各物理缓存页来自哪个权重版本。**<br>权重变化被后续运算掩盖，读取旧版前缀时 logits 仍然相同。 |
| **[lean-tensor-layout](https://github.com/shencebebetterme/lean-tensor-layout/blob/63251338b9d0fa69a773517a5e3f7480ca70e58d/README.zh-CN.md)**<br>[运行](PROJECTS.md#lean-tensor-layout) · [反例](https://github.com/shencebebetterme/lean-tensor-layout/blob/63251338b9d0fa69a773517a5e3f7480ca70e58d/examples/bad.json) · [前提](evidence/PREMISES.zh-CN.md#tensor-layout) | **对照 TorchAO 的 NVFP4 缩放字节与 CUTLASS 计算的批量地址。**<br>先将矩阵拼平再填充，字节总数可以保持不变，第二批缩放因子却发生错位。 |

### 钱包与 Web3

| 项目 | 能检查什么，实测发现了什么 |
|---|---|
| **[lean-reorg](https://github.com/shencebebetterme/lean-reorg/blob/c43220509a3f5d599d795cd6bcada077a3bba93c/README.zh-CN.md)**<br>[运行](PROJECTS.md#lean-reorg) · [反例](https://github.com/shencebebetterme/lean-reorg/blob/c43220509a3f5d599d795cd6bcada077a3bba93c/examples/receipt-collision.json) · [前提](evidence/PREMISES.zh-CN.md#receipt-window) | **从完整交易列表和收据重建过滤日志。**<br>Ganache 同一区块第二笔交易的收据给出编号 0–2，区间查询返回 3–5。 |
| **[lean-wallet-calls](https://github.com/shencebebetterme/lean-wallet-calls/blob/c3071bcc39471a8faed146315b0601436099ef97/README.zh-CN.md)**<br>[运行](PROJECTS.md#lean-wallet-calls) · [反例](https://github.com/shencebebetterme/lean-wallet-calls/blob/c3071bcc39471a8faed146315b0601436099ef97/examples/delivery/redirected.json) · [前提](evidence/PREMISES.zh-CN.md#wallet-delivery) | **跟踪 Anvil 回滚前后的三次 Viem 等待。**<br>三笔交易都成功，计数器也回到 13，但同 nonce 替换把 3 个单位记给了条目 8，原请求指定的是 9。 |
| **[lean-erc7683](https://github.com/shencebebetterme/lean-erc7683/blob/f7f2d0ba7ae826062a64639b9a6acc5629692547/README.zh-CN.md)**<br>[运行](PROJECTS.md#lean-erc7683) · [反例](https://github.com/shencebebetterme/lean-erc7683/blob/f7f2d0ba7ae826062a64639b9a6acc5629692547/examples/batch/reused.json) · [前提](evidence/PREMISES.zh-CN.md#intent-batch) | **按来源域核对每笔付款与在先交付。**<br>两个本地托管池都有 42 号订单，只按订单号索引的中继让两笔付款共用第 6 次调用的交付记录。三笔逐单检查仍通过。 |
| **[lean-agent-payments](https://github.com/shencebebetterme/lean-agent-payments/blob/d0be7ae8690969621a36015470974f78eb755cb9/README.zh-CN.md)**<br>[运行](PROJECTS.md#lean-agent-payments) · [反例](https://github.com/shencebebetterme/lean-agent-payments/blob/d0be7ae8690969621a36015470974f78eb755cb9/examples/settlement-duplicate.json) · [前提](evidence/PREMISES.zh-CN.md#settlement-retry) | **逐次退出后核对两份 SQLite 账本。**<br>拆分提交后重试，74 美分的预留实际记账 103 美分，超过 100 美分上限。仅用本地测试余额。 |
| **[lean-erc-vaults](https://github.com/shencebebetterme/lean-erc-vaults/blob/7e46af4df9fb794a7af451ad9e8e66d4a4c6c432/README.zh-CN.md)**<br>[运行](PROJECTS.md#lean-erc-vaults) · [反例](https://github.com/shencebebetterme/lean-erc-vaults/blob/7e46af4df9fb794a7af451ad9e8e66d4a4c6c432/examples/custody-double-refund.evm.json) · [前提](evidence/PREMISES.zh-CN.md#custody) | **在 Centrifuge 存入和取消流程的 22 个前缀上逐一对账。**<br>测试托管合约重复退款时，代币总量仍守恒。 |
| **[lean-eth-requests](https://github.com/shencebebetterme/lean-eth-requests/blob/55da2831869fc86c88d838c9ef527ea38a32caf7/README.zh-CN.md)**<br>[运行](PROJECTS.md#lean-eth-requests) · [反例](https://github.com/shencebebetterme/lean-eth-requests/blob/55da2831869fc86c88d838c9ef527ea38a32caf7/examples/fork-stale.json) · [前提](evidence/PREMISES.zh-CN.md#request-fork) | **在 EthereumJS 回退并重放 Prague 队列。**<br>复用槽位 3 的来源缓存，把区块 30 误记为废弃区块 20，全部 EVM 日志、返回值和存活队列字节仍相同。 |
| **[lean-stablecoin-ledger](https://github.com/shencebebetterme/lean-stablecoin-ledger/blob/1074b1eae2fa5b598a7611bdb405cebb888cf927/README.zh-CN.md)**<br>[运行](PROJECTS.md#lean-stablecoin-ledger) · [反例](https://github.com/shencebebetterme/lean-stablecoin-ledger/blob/1074b1eae2fa5b598a7611bdb405cebb888cf927/examples/bad.json) · [前提](evidence/PREMISES.zh-CN.md#stablecoin-ledger) | **在分叉、重试和退款过程中，核对 ERC-20 收据和商户账户。**<br>仅按金额匹配两笔等额收款，总额正确却入错了订单。 |
| **[lean-cctp](https://github.com/shencebebetterme/lean-cctp/blob/9fd4e85d32d2a01bcb0083da1b2512a0fe117637/README.zh-CN.md)**<br>[运行](PROJECTS.md#lean-cctp) · [反例](https://github.com/shencebebetterme/lean-cctp/blob/9fd4e85d32d2a01bcb0083da1b2512a0fe117637/examples/bad.json) · [前提](evidence/PREMISES.zh-CN.md#cctp) | **从源端销毁跟踪 CCTP v2 消息，核对目标端铸造和净额入账。**<br>两笔净额相同，订单引用错了消息，总额仍然吻合。 |
| **[lean-async-nav](https://github.com/shencebebetterme/lean-async-nav/blob/b9234b55dcf823b7a6c9b58c59be1c66c8e9e6ba/README.zh-CN.md)**<br>[运行](PROJECTS.md#lean-async-nav) · [反例](https://github.com/shencebebetterme/lean-async-nav/blob/b9234b55dcf823b7a6c9b58c59be1c66c8e9e6ba/examples/bad.json) · [前提](evidence/PREMISES.zh-CN.md#async-nav) | **对照 Lagoon 结算轮次及金库资产流，核验申购与赎回请求。**<br>领取时关联最新净值，四笔请求被归到错误轮次，收款人、金额和余额却都相同。 |
| **[lean-paid-inference](https://github.com/shencebebetterme/lean-paid-inference/blob/b0f3680049bac3fb5923e46874380de56a51efb1/README.zh-CN.md)**<br>[运行](PROJECTS.md#lean-paid-inference) · [反例](https://github.com/shencebebetterme/lean-paid-inference/blob/b0f3680049bac3fb5923e46874380de56a51efb1/examples/bad.json) · [前提](evidence/PREMISES.zh-CN.md#paid-inference) | **核对 x402 授权、结算、ONNX 执行及流式结果交付。**<br>断线后同一客户重试两个任务，收费正确，恢复的流却把两份任务结果对调了。 |

### 存储、计费与工业数据

| 项目 | 能检查什么，实测发现了什么 |
|---|---|
| **[lean-iceberg](https://github.com/shencebebetterme/lean-iceberg/blob/aae04b61071303d7ac5c54eb661c441b9be17116/README.zh-CN.md)**<br>[运行](PROJECTS.md#lean-iceberg) · [反例](https://github.com/shencebebetterme/lean-iceberg/blob/aae04b61071303d7ac5c54eb661c441b9be17116/examples/bad.json) · [前提](evidence/PREMISES.zh-CN.md#iceberg) | **从 Parquet 文件和原始行号核对 Iceberg v2 的位置删除。**<br>PyIceberg 0.10.0 下推过滤条件后，前两个位置从 3、4 变为 2、3。两页的值都是 8、8。 |
| **[lean-ai-metering](https://github.com/shencebebetterme/lean-ai-metering/blob/dff0571be71dc0d352cfb8c7a926c517c71f2615/README.zh-CN.md)**<br>[运行](PROJECTS.md#lean-ai-metering) · [反例](https://github.com/shencebebetterme/lean-ai-metering/blob/dff0571be71dc0d352cfb8c7a926c517c71f2615/examples/bad.json) · [前提](evidence/PREMISES.zh-CN.md#ai-metering) | **流式响应中断后，把各次尝试和用量与客户账单逐项对应。**<br>关联键用错，账单总额未变，费用却分给了错误的租户。 |
| **[lean-cdc](https://github.com/shencebebetterme/lean-cdc/blob/8538ff70c57351a2916b2fbd23fd24515c1a7219/README.zh-CN.md)**<br>[运行](PROJECTS.md#lean-cdc) · [反例](https://github.com/shencebebetterme/lean-cdc/blob/8538ff70c57351a2916b2fbd23fd24515c1a7219/examples/bad.json) · [前提](evidence/PREMISES.zh-CN.md#cdc) | **逐次对照 PostgreSQL 逻辑复制与转换后的库存。**<br>重复应用旧提交，两个租户的库存从 30、70 变成 50、50，总量仍是 105，最终表也相同。 |
| **[lean-fix](https://github.com/shencebebetterme/lean-fix/blob/4db0b71894b0b5b250ddc4a02d80c7a3cf8a259c/README.zh-CN.md)**<br>[运行](PROJECTS.md#lean-fix) · [反例](https://github.com/shencebebetterme/lean-fix/blob/4db0b71894b0b5b250ddc4a02d80c7a3cf8a259c/examples/bad.json) · [前提](evidence/PREMISES.zh-CN.md#fix) | **跟踪 QuickFIX/J 的 FIX 成交更正与重发，核对成交账本。**<br>更正误撤成交 7001，保留了本应撤销的 7002。最终数量仍为 10，按百分之一计价的总额仍为 10,900。 |
| **[lean-rosbag](https://github.com/shencebebetterme/lean-rosbag/blob/dbb6afc4e5f02b3fae5666961567f9eaf16b8c38/README.zh-CN.md)**<br>[运行](PROJECTS.md#lean-rosbag) · [反例](https://github.com/shencebebetterme/lean-rosbag/blob/dbb6afc4e5f02b3fae5666961567f9eaf16b8c38/examples/bad.json) · [前提](evidence/PREMISES.zh-CN.md#rosbag) | **核对 ROS 2 记录从 SQLite 转入 MCAP 后各测量点使用的标定版本。**<br>同时间戳按话题排序，测量点 6 错用了变换 1，应使用变换 5。五个世界坐标读数都相同。 |

### 实现正确性

| 项目 | 能检查什么，实测发现了什么 |
|---|---|
| **[lean-crypto-tactics](https://github.com/shencebebetterme/lean-crypto-tactics/blob/62fcb78a0751371bc6312fa494864990cc8db1a9/docs/zh.md)**<br>[运行](PROJECTS.md#lean-crypto-tactics) · [反例](https://github.com/shencebebetterme/lean-crypto-tactics/blob/62fcb78a0751371bc6312fa494864990cc8db1a9/examples/pixels/swapped.json) · [前提](evidence/PREMISES.zh-CN.md#pixels) | **追踪 Clang 的两段 4×4 RGBA 重排程序。**<br>打包和解包同时互换中间两行，任意图像仍可往返还原，实测打包和独立解包却各错了 32 字节。 |
| **[lean-ml-dsa-codec](https://github.com/shencebebetterme/lean-ml-dsa-codec/blob/5ba819704375f8e404eeeda48ab3a66efc5f546d/docs/zh.md)**<br>[运行](PROJECTS.md#lean-ml-dsa-codec) · [反例](https://github.com/shencebebetterme/lean-ml-dsa-codec/blob/5ba819704375f8e404eeeda48ab3a66efc5f546d/examples/transfer/lexical.json) · [前提](evidence/PREMISES.zh-CN.md#public-transfer) | **用 SQLite 读取 CSV 分片并拼回三条公开记录。**<br>将偏移按文本排序会让 1024 排在 512 前面。两次都读到 10,356 个字节，拼接内容却不同。 |
| **[lean-ml-kem-ntt](https://github.com/shencebebetterme/lean-ml-kem-ntt/blob/7ace4308d2d8d0aba0e7f23794eac4cbcd3cdca9/docs/zh.md)**<br>[运行](PROJECTS.md#lean-ml-kem-ntt) · [反例](https://github.com/shencebebetterme/lean-ml-kem-ntt/blob/7ace4308d2d8d0aba0e7f23794eac4cbcd3cdca9/examples/vectored/retry.json) · [前提](evidence/PREMISES.zh-CN.md#vectored) | **用 Linux pwritev 短写后重试，再通过 preadv 分散读取，重组公开字节。**<br>重试时将缓冲区视图提前一字节，读写计数均相同，从偏移 743 开始有 27 个字节不同。 |

<details>
<summary>推荐阅读路线</summary>

- **复验框架、数据存储和账本之间的交接** · `industrial`<br>[weight-sync](https://github.com/shencebebetterme/lean-weight-sync/blob/a22c1e2903c391c7e5f3aa5f31c4e4673a152492/README.zh-CN.md) → [iceberg](https://github.com/shencebebetterme/lean-iceberg/blob/aae04b61071303d7ac5c54eb661c441b9be17116/README.zh-CN.md) → [stablecoin-ledger](https://github.com/shencebebetterme/lean-stablecoin-ledger/blob/1074b1eae2fa5b598a7611bdb405cebb888cf927/README.zh-CN.md) → [kv-cache](https://github.com/shencebebetterme/lean-kv-cache/blob/98cad7d03fc9b451787174b1c2d4ccf403c134fc/README.zh-CN.md) → [tensor-layout](https://github.com/shencebebetterme/lean-tensor-layout/blob/63251338b9d0fa69a773517a5e3f7480ca70e58d/README.zh-CN.md) → [ai-metering](https://github.com/shencebebetterme/lean-ai-metering/blob/dff0571be71dc0d352cfb8c7a926c517c71f2615/README.zh-CN.md) → [nccl-trace](https://github.com/shencebebetterme/lean-nccl-trace/blob/36139c6dce4747c8015063c5dee66378bed0d176/README.zh-CN.md) → [cctp](https://github.com/shencebebetterme/lean-cctp/blob/9fd4e85d32d2a01bcb0083da1b2512a0fe117637/README.zh-CN.md) → [async-nav](https://github.com/shencebebetterme/lean-async-nav/blob/b9234b55dcf823b7a6c9b58c59be1c66c8e9e6ba/README.zh-CN.md) → [paid-inference](https://github.com/shencebebetterme/lean-paid-inference/blob/b0f3680049bac3fb5923e46874380de56a51efb1/README.zh-CN.md) → [cdc](https://github.com/shencebebetterme/lean-cdc/blob/8538ff70c57351a2916b2fbd23fd24515c1a7219/README.zh-CN.md) → [fix](https://github.com/shencebebetterme/lean-fix/blob/4db0b71894b0b5b250ddc4a02d80c7a3cf8a259c/README.zh-CN.md) → [rosbag](https://github.com/shencebebetterme/lean-rosbag/blob/dbb6afc4e5f02b3fae5666961567f9eaf16b8c38/README.zh-CN.md)
- **重放 Llama 打包训练和本地 ERC-20 交付** · `replay`<br>[lora](https://github.com/shencebebetterme/lean-lora/blob/875e25e44dca918b471f59b521c8c7cc9a35cdc0/README.zh-CN.md) → [safetensors](https://github.com/shencebebetterme/lean-safetensors/blob/db72acaf03d928368b5cb6b8701448b3f37b4b3a/README.zh-CN.md) → [resharding](https://github.com/shencebebetterme/lean-resharding/blob/3a463d860c070260e4dcf848d63b313bfe4921a6/README.zh-CN.md) → [seq-packing](https://github.com/shencebebetterme/lean-seq-packing/blob/cd3bff7443a3f9d7897119067fc2aaa8f0211a97/README.zh-CN.md) → [wallet-calls](https://github.com/shencebebetterme/lean-wallet-calls/blob/c3071bcc39471a8faed146315b0601436099ef97/README.zh-CN.md) → [erc7683](https://github.com/shencebebetterme/lean-erc7683/blob/f7f2d0ba7ae826062a64639b9a6acc5629692547/README.zh-CN.md)
- **从梯度归一化读到专家分发与回传** · `parallel`<br>[seq-packing](https://github.com/shencebebetterme/lean-seq-packing/blob/cd3bff7443a3f9d7897119067fc2aaa8f0211a97/README.zh-CN.md) → [collectives](https://github.com/shencebebetterme/lean-collectives/blob/bdbca11a4524680da9047789a8194b87769707af/README.zh-CN.md) → [moe-routing](https://github.com/shencebebetterme/lean-moe-routing/blob/08b989a71a9d4b2bfc41b4283ff851e002dcd9f9/README.zh-CN.md)
- **从 Parquet 行号追到过滤与 Arrow 嵌套写回** · `scan`<br>[parquet](https://github.com/shencebebetterme/lean-parquet/blob/596b55335c4d46d859f77007db90dc3d23ab4c27/README.zh-CN.md) → [apache-arrow](https://github.com/shencebebetterme/lean-apache-arrow/blob/86683d43c5eb6344d6d3114156dee9ab8496c5fb/README.zh-CN.md)
- **链重组后，对照钱包确认与收据区间查询** · `branch`<br>[wallet-calls](https://github.com/shencebebetterme/lean-wallet-calls/blob/c3071bcc39471a8faed146315b0601436099ef97/README.zh-CN.md) → [reorg](https://github.com/shencebebetterme/lean-reorg/blob/c43220509a3f5d599d795cd6bcada077a3bba93c/README.zh-CN.md)
- **从读错地址开始，跟着一个 token 找到专家** · `start`<br>[ai-labs](https://github.com/shencebebetterme/lean-ai-labs/blob/e194a367848575ab1649397b5c38721dad634e11/README.zh-CN.md) → [dlpack](https://github.com/shencebebetterme/lean-dlpack/blob/0ea83bacdbf1fd0cc48133157af08f76622c1d6e/README.zh-CN.md) → [moe-routing](https://github.com/shencebebetterme/lean-moe-routing/blob/08b989a71a9d4b2bfc41b4283ff851e002dcd9f9/README.zh-CN.md)
- **打包样本、合并 LoRA 适配器，再换分片加载权重** · `finetune`<br>[seq-packing](https://github.com/shencebebetterme/lean-seq-packing/blob/cd3bff7443a3f9d7897119067fc2aaa8f0211a97/README.zh-CN.md) → [lora](https://github.com/shencebebetterme/lean-lora/blob/875e25e44dca918b471f59b521c8c7cc9a35cdc0/README.zh-CN.md) → [resharding](https://github.com/shencebebetterme/lean-resharding/blob/3a463d860c070260e4dcf848d63b313bfe4921a6/README.zh-CN.md)
- **从权重文件一路读到格式转换、修复与路由** · `release`<br>[safetensors](https://github.com/shencebebetterme/lean-safetensors/blob/db72acaf03d928368b5cb6b8701448b3f37b4b3a/README.zh-CN.md) → [mxfp4-convert](https://github.com/shencebebetterme/lean-mxfp4-convert/blob/adf09eec983af1bf45aac797054413572ec9c729/README.zh-CN.md) → [quant-audit](https://github.com/shencebebetterme/lean-quant-audit/blob/0857e2793bfcd5b00670848fe207c81b99656b3c/README.zh-CN.md) → [moe-routing](https://github.com/shencebebetterme/lean-moe-routing/blob/08b989a71a9d4b2bfc41b4283ff851e002dcd9f9/README.zh-CN.md)
- **从钱包批次读到订单结算、预算与金库份额** · `ledger`<br>[wallet-calls](https://github.com/shencebebetterme/lean-wallet-calls/blob/c3071bcc39471a8faed146315b0601436099ef97/README.zh-CN.md) → [erc7683](https://github.com/shencebebetterme/lean-erc7683/blob/f7f2d0ba7ae826062a64639b9a6acc5629692547/README.zh-CN.md) → [agent-payments](https://github.com/shencebebetterme/lean-agent-payments/blob/d0be7ae8690969621a36015470974f78eb755cb9/README.zh-CN.md) → [reorg](https://github.com/shencebebetterme/lean-reorg/blob/c43220509a3f5d599d795cd6bcada077a3bba93c/README.zh-CN.md) → [erc-vaults](https://github.com/shencebebetterme/lean-erc-vaults/blob/7e46af4df9fb794a7af451ad9e8e66d4a4c6c432/README.zh-CN.md)
- **从有限查表读到实现正确性证明** · `source`<br>[crypto-tactics](https://github.com/shencebebetterme/lean-crypto-tactics/blob/62fcb78a0751371bc6312fa494864990cc8db1a9/docs/zh.md) → [ml-dsa-codec](https://github.com/shencebebetterme/lean-ml-dsa-codec/blob/5ba819704375f8e404eeeda48ab3a66efc5f546d/docs/zh.md) → [ml-kem-ntt](https://github.com/shencebebetterme/lean-ml-kem-ntt/blob/7ace4308d2d8d0aba0e7f23794eac4cbcd3cdca9/docs/zh.md)

</details>

<details>
<summary>项目用途与代表性定理</summary>

每个项目选列一条定理。`demo` 实际执行的示例见[运行手册](PROJECTS.md)，上方实测案例的证明见各行的“前提”。

- **[reorg](https://github.com/shencebebetterme/lean-reorg/blob/c43220509a3f5d599d795cd6bcada077a3bba93c/README.zh-CN.md)** · [`recovery_sound`](https://github.com/shencebebetterme/lean-reorg/blob/c43220509a3f5d599d795cd6bcada077a3bba93c/Reorg/Recovery.lean#L171)<br>重放链分叉、重复通知和断线补扫，将增量索引与规范链日志全量重建结果逐条比对。
- **[parquet](https://github.com/shencebebetterme/lean-parquet/blob/596b55335c4d46d859f77007db90dc3d23ab4c27/README.zh-CN.md)** · [`accepted_preserves_positions`](https://github.com/shencebebetterme/lean-parquet/blob/596b55335c4d46d859f77007db90dc3d23ab4c27/Parquet.lean#L220)<br>按 SQL 三值逻辑检查 Parquet 行组剪枝，重放时间戳跨午夜时的漏行案例。
- **[collectives](https://github.com/shencebebetterme/lean-collectives/blob/bdbca11a4524680da9047789a8194b87769707af/README.zh-CN.md)** · [`accepted_semantics`](https://github.com/shencebebetterme/lean-collectives/blob/bdbca11a4524680da9047789a8194b87769707af/Collectives.lean#L504)<br>重放三个进程的六种 Gloo 通信，检查不等长 AllToAll 切分与逐元素传输。
- **[ai-labs](https://github.com/shencebebetterme/lean-ai-labs/blob/e194a367848575ab1649397b5c38721dad634e11/README.zh-CN.md)** · [`need_nine`](https://github.com/shencebebetterme/lean-ai-labs/blob/e194a367848575ab1649397b5c38721dad634e11/MiniGPU/LowerBound.lean#L51)<br>八个教学实验，从九组 GPU 地址探针到 PyTorch FX 带种子梯度复验。
- **[seq-packing](https://github.com/shencebebetterme/lean-seq-packing/blob/cd3bff7443a3f9d7897119067fc2aaa8f0211a97/README.zh-CN.md)** · [`objective_equivalence`](https://github.com/shencebebetterme/lean-seq-packing/blob/cd3bff7443a3f9d7897119067fc2aaa8f0211a97/Packing/SFT/Objective.lean#L115)<br>检查 TRL 打包、Llama 注意力隔离和移位监督，核对 DDP 归一化损失和全部 64 个探针梯度。
- **[lora](https://github.com/shencebebetterme/lean-lora/blob/875e25e44dca918b471f59b521c8c7cc9a35cdc0/README.zh-CN.md)** · [`accepts_iff_all_inputs`](https://github.com/shencebebetterme/lean-lora/blob/875e25e44dca918b471f59b521c8c7cc9a35cdc0/Lora/Merge.lean#L136)<br>检查两种权重布局下的 PEFT LoRA 合并。精确算术下输出等价，FP16 样例却得到 6144 和 6148。
- **[resharding](https://github.com/shencebebetterme/lean-resharding/blob/3a463d860c070260e4dcf848d63b313bfe4921a6/README.zh-CN.md)** · [`verify_byte`](https://github.com/shencebebetterme/lean-resharding/blob/3a463d860c070260e4dcf848d63b313bfe4921a6/Reshard/Dense.lean#L177)<br>核对 Hugging Face 索引和 PyTorch DCP 恢复的每个字节，再按参数名检查 AdamW 状态。
- **[apache-arrow](https://github.com/shencebebetterme/lean-apache-arrow/blob/86683d43c5eb6344d6d3114156dee9ab8496c5fb/README.zh-CN.md)** · [`uniqueTake`](https://github.com/shencebebetterme/lean-apache-arrow/blob/86683d43c5eb6344d6d3114156dee9ab8496c5fb/Arrow/Replay.lean#L186)<br>按 ID 核对 Arrow 推理结果。四行全部换位，逐条预测依然相同。
- **[safetensors](https://github.com/shencebebetterme/lean-safetensors/blob/db72acaf03d928368b5cb6b8701448b3f37b4b3a/README.zh-CN.md)** · [`changed`](https://github.com/shencebebetterme/lean-safetensors/blob/db72acaf03d928368b5cb6b8701448b3f37b4b3a/SafeTensors/BF16Matrix.lean#L213)<br>核对权重文件，定位 BF16 转 INT8 时绝对值从 64 变成 63 的位置。
- **[dlpack](https://github.com/shencebebetterme/lean-dlpack/blob/0ea83bacdbf1fd0cc48133157af08f76622c1d6e/README.zh-CN.md)** · [`same_reads`](https://github.com/shencebebetterme/lean-dlpack/blob/0ea83bacdbf1fd0cc48133157af08f76622c1d6e/DLPack/Handoff.lean#L104)<br>检查 CPU 视图和所有权。两个视图都没越界，转置依然可能读错地址。
- **[mxfp4-convert](https://github.com/shencebebetterme/lean-mxfp4-convert/blob/adf09eec983af1bf45aac797054413572ec9c729/README.zh-CN.md)** · [`accepted_bf16`](https://github.com/shencebebetterme/lean-mxfp4-convert/blob/adf09eec983af1bf45aac797054413572ec9c729/ModelConversion/Activation.lean#L49)<br>核对 GPT-OSS 的 gate/up 重排，证明有限 BF16 输入的精确仿射值保持不变。
- **[stablehlo](https://github.com/shencebebetterme/lean-stablehlo/blob/879be2a438140af91371bb5771abf6762b520ca3/README.zh-CN.md)** · [`Request.same_reads`](https://github.com/shencebebetterme/lean-stablehlo/blob/879be2a438140af91371bb5771abf6762b520ca3/StableHLO/Profile.lean#L189)<br>核对部署形状范围与步长能否保证 JAX 导出的符号 reshape、slice 和 broadcast 约束。
- **[microscaling](https://github.com/shencebebetterme/lean-microscaling/blob/46ee5cfedfd9a4a2ea1918b77f537d89937bbdb2/README.zh-CN.md)** · [`Capture.accepted`](https://github.com/shencebebetterme/lean-microscaling/blob/46ee5cfedfd9a4a2ea1918b77f537d89937bbdb2/Microscaling/GGML/Replay.lean#L175)<br>检查 GGML MXFP4 × Q8_0 每步的累加值。即使最终字相同，也能发现中途的偏差。
- **[quantization](https://github.com/shencebebetterme/lean-quantization/blob/1cc0b4125c2c6ecf3dc7b3b4fd906bbc06b36687/README.zh-CN.md)** · [`word_at`](https://github.com/shencebebetterme/lean-quantization/blob/1cc0b4125c2c6ecf3dc7b3b4fd906bbc06b36687/Quantization/MeasuredTrace.lean#L101)<br>核验 ONNX 和 ORT 实测 INT8 全表，判断能否用一次 TOSA 缩放复现。
- **[quant-audit](https://github.com/shencebebetterme/lean-quant-audit/blob/0857e2793bfcd5b00670848fe207c81b99656b3c/README.zh-CN.md)** · [`verify_sound`](https://github.com/shencebebetterme/lean-quant-audit/blob/0857e2793bfcd5b00670848fe207c81b99656b3c/DeploymentAudit/Plan.lean#L236)<br>核对写回的 U8 × S8 修复，证明任意配对都安全且残差绝对值之和最小。
- **[moe-routing](https://github.com/shencebebetterme/lean-moe-routing/blob/08b989a71a9d4b2bfc41b4283ff851e002dcd9f9/README.zh-CN.md)** · [`combined_exact`](https://github.com/shencebebetterme/lean-moe-routing/blob/08b989a71a9d4b2bfc41b4283ff851e002dcd9f9/Moe/Parallel.lean#L337)<br>追踪两次 Gloo AllToAll 的专家任务，逆置换后将加权输出与单进程参考结果比较。
- **[wallet-calls](https://github.com/shencebebetterme/lean-wallet-calls/blob/c3071bcc39471a8faed146315b0601436099ef97/README.zh-CN.md)** · [`confirmed_atomic`](https://github.com/shencebebetterme/lean-wallet-calls/blob/c3071bcc39471a8faed146315b0601436099ef97/Wallet/Evm.lean#L255)<br>核对 EIP-5792 能力协商、atomicRequired 与降级条件，追踪 viem 请求在 Anvil 中的执行、日志和回滚。
- **[erc7683](https://github.com/shencebebetterme/lean-erc7683/blob/f7f2d0ba7ae826062a64639b9a6acc5629692547/README.zh-CN.md)** · [`checked_accounting`](https://github.com/shencebebetterme/lean-erc7683/blob/f7f2d0ba7ae826062a64639b9a6acc5629692547/Intents/Check.lean#L65)<br>重放 ERC-7683 resolver 订单。核对履约条件和收款人，再看 110 个托管单位如何分成 101 付款和 9 退款。
- **[agent-payments](https://github.com/shencebebetterme/lean-agent-payments/blob/d0be7ae8690969621a36015470974f78eb755cb9/README.zh-CN.md)** · [`permit_once`](https://github.com/shencebebetterme/lean-agent-payments/blob/d0be7ae8690969621a36015470974f78eb755cb9/Payments/Recovery.lean#L178)<br>重放 AP2 与 x402 结算。确认丢失后依靠持久日志恢复，避免重复发放许可。
- **[erc-vaults](https://github.com/shencebebetterme/lean-erc-vaults/blob/7e46af4df9fb794a7af451ad9e8e66d4a4c6c432/README.zh-CN.md)** · [`every_reading`](https://github.com/shencebebetterme/lean-erc-vaults/blob/7e46af4df9fb794a7af451ad9e8e66d4a4c6c432/Vault/Accrual/Ledger.lean#L227)<br>重放本地 EVM 金库的计息、管理费和业绩费策略，核对守恒与高水位。
- **[eth-requests](https://github.com/shencebebetterme/lean-eth-requests/blob/55da2831869fc86c88d838c9ef527ea38a32caf7/README.zh-CN.md)** · [`payload_sound`](https://github.com/shencebebetterme/lean-eth-requests/blob/55da2831869fc86c88d838c9ef527ea38a32caf7/Prague/Evidence.lean#L33)<br>从本地 EVM 采集记录还原 Electra 载荷，并拒绝只有类型字节的 Prague 请求。
- **[crypto-tactics](https://github.com/shencebebetterme/lean-crypto-tactics/blob/62fcb78a0751371bc6312fa494864990cc8db1a9/docs/zh.md)** · [`check_iff`](https://github.com/shencebebetterme/lean-crypto-tactics/blob/62fcb78a0751371bc6312fa494864990cc8db1a9/CryptoAutomation/Shuffle.lean#L22)<br>读取 Clang 洗牌掩码，证明每个值都移到另一个八字节半区。
- **[ml-dsa-codec](https://github.com/shencebebetterme/lean-ml-dsa-codec/blob/5ba819704375f8e404eeeda48ab3a66efc5f546d/docs/zh.md)** · [`canonical`](https://github.com/shencebebetterme/lean-ml-dsa-codec/blob/5ba819704375f8e404eeeda48ab3a66efc5f546d/MlDsa/Rust.lean#L146)<br>证明 ML-DSA 签名通过格式解析后，重新编码可以逐字节还原输入。
- **[ml-kem-ntt](https://github.com/shencebebetterme/lean-ml-kem-ntt/blob/7ace4308d2d8d0aba0e7f23794eac4cbcd3cdca9/docs/zh.md)** · [`both_encoders`](https://github.com/shencebebetterme/lean-ml-kem-ntt/blob/7ace4308d2d8d0aba0e7f23794eac4cbcd3cdca9/MlKem/Object/PackingReplay.lean#L18)<br>将 RustCrypto 实测公开字节与两个 ML-KEM 打包模型逐字节对照。
- **[weight-sync](https://github.com/shencebebetterme/lean-weight-sync/blob/a22c1e2903c391c7e5f3aa5f31c4e4673a152492/README.zh-CN.md)** · [`sound`](https://github.com/shencebebetterme/lean-weight-sync/blob/a22c1e2903c391c7e5f3aa5f31c4e4673a152492/WeightSync.lean#L80)<br>跟踪训练端的 BF16 gate 与 up 投影，核对张量并行加载和采样区间。
- **[iceberg](https://github.com/shencebebetterme/lean-iceberg/blob/aae04b61071303d7ac5c54eb661c441b9be17116/README.zh-CN.md)** · [`sound`](https://github.com/shencebebetterme/lean-iceberg/blob/aae04b61071303d7ac5c54eb661c441b9be17116/Iceberg.lean#L203)<br>从 Parquet 文件和原始行号核对 Iceberg v2 的位置删除。
- **[stablecoin-ledger](https://github.com/shencebebetterme/lean-stablecoin-ledger/blob/1074b1eae2fa5b598a7611bdb405cebb888cf927/README.zh-CN.md)** · [`sound`](https://github.com/shencebebetterme/lean-stablecoin-ledger/blob/1074b1eae2fa5b598a7611bdb405cebb888cf927/StablecoinLedger.lean#L163)<br>在分叉、重试和退款过程中，核对 ERC-20 收据和商户账户。
- **[kv-cache](https://github.com/shencebebetterme/lean-kv-cache/blob/98cad7d03fc9b451787174b1c2d4ccf403c134fc/README.zh-CN.md)** · [`sound`](https://github.com/shencebebetterme/lean-kv-cache/blob/98cad7d03fc9b451787174b1c2d4ccf403c134fc/KVCache/Replay.lean#L52)<br>检查 Llama 命中前缀时，各物理缓存页来自哪个权重版本。
- **[tensor-layout](https://github.com/shencebebetterme/lean-tensor-layout/blob/63251338b9d0fa69a773517a5e3f7480ca70e58d/README.zh-CN.md)** · [`sound`](https://github.com/shencebebetterme/lean-tensor-layout/blob/63251338b9d0fa69a773517a5e3f7480ca70e58d/TensorLayout.lean#L7)<br>对照 TorchAO 的 NVFP4 缩放字节与 CUTLASS 计算的批量地址。
- **[ai-metering](https://github.com/shencebebetterme/lean-ai-metering/blob/dff0571be71dc0d352cfb8c7a926c517c71f2615/README.zh-CN.md)** · [`sound`](https://github.com/shencebebetterme/lean-ai-metering/blob/dff0571be71dc0d352cfb8c7a926c517c71f2615/AIMetering.lean#L117)<br>流式响应中断后，把各次尝试和用量与客户账单逐项对应。
- **[nccl-trace](https://github.com/shencebebetterme/lean-nccl-trace/blob/36139c6dce4747c8015063c5dee66378bed0d176/README.zh-CN.md)** · [`sound`](https://github.com/shencebebetterme/lean-nccl-trace/blob/36139c6dce4747c8015063c5dee66378bed0d176/NCCLTrace.lean#L100)<br>对照 PyTorch Flight Recorder 通信记录与 DDP 梯度桶的参数归属。
- **[cctp](https://github.com/shencebebetterme/lean-cctp/blob/9fd4e85d32d2a01bcb0083da1b2512a0fe117637/README.zh-CN.md)** · [`sound`](https://github.com/shencebebetterme/lean-cctp/blob/9fd4e85d32d2a01bcb0083da1b2512a0fe117637/CCTP/Settlement.lean#L145)<br>从源端销毁跟踪 CCTP v2 消息，核对目标端铸造和净额入账。
- **[async-nav](https://github.com/shencebebetterme/lean-async-nav/blob/b9234b55dcf823b7a6c9b58c59be1c66c8e9e6ba/README.zh-CN.md)** · [`sound`](https://github.com/shencebebetterme/lean-async-nav/blob/b9234b55dcf823b7a6c9b58c59be1c66c8e9e6ba/AsyncNAV.lean#L23)<br>对照 Lagoon 结算轮次及金库资产流，核验申购与赎回请求。
- **[paid-inference](https://github.com/shencebebetterme/lean-paid-inference/blob/b0f3680049bac3fb5923e46874380de56a51efb1/README.zh-CN.md)** · [`sound`](https://github.com/shencebebetterme/lean-paid-inference/blob/b0f3680049bac3fb5923e46874380de56a51efb1/PaidInference.lean#L35)<br>核对 x402 授权、结算、ONNX 执行及流式结果交付。
- **[cdc](https://github.com/shencebebetterme/lean-cdc/blob/8538ff70c57351a2916b2fbd23fd24515c1a7219/README.zh-CN.md)** · [`sound`](https://github.com/shencebebetterme/lean-cdc/blob/8538ff70c57351a2916b2fbd23fd24515c1a7219/CDC.lean#L297)<br>逐次对照 PostgreSQL 逻辑复制与转换后的库存。
- **[fix](https://github.com/shencebebetterme/lean-fix/blob/4db0b71894b0b5b250ddc4a02d80c7a3cf8a259c/README.zh-CN.md)** · [`sound`](https://github.com/shencebebetterme/lean-fix/blob/4db0b71894b0b5b250ddc4a02d80c7a3cf8a259c/FIX.lean#L94)<br>跟踪 QuickFIX/J 的 FIX 成交更正与重发，核对成交账本。
- **[rosbag](https://github.com/shencebebetterme/lean-rosbag/blob/dbb6afc4e5f02b3fae5666961567f9eaf16b8c38/README.zh-CN.md)** · [`sound`](https://github.com/shencebebetterme/lean-rosbag/blob/dbb6afc4e5f02b3fae5666961567f9eaf16b8c38/ROSBag/Policy.lean#L55)<br>核对 ROS 2 记录从 SQLite 转入 MCAP 后各测量点使用的标定版本。

</details>

[从框架重新采集](evidence/SOURCES.md) · [下载离线黄页](https://github.com/shencebebetterme/LeanFactory/archive/refs/heads/main.zip)，解压后打开 [directory.html](directory.html)

## 论文

以下预印本由 Ce Shen 发布在 Hexagon，均附有 Lean 证明和示例。仓库链接指向 [projects.json](projects.json) 锁定的版本。

| 预印本（2026） | 相关仓库 |
|---|---|
| [Exact Scale Selection for MXINT8 with lean-microscaling](https://hexagonmath.org/2612.12386v1) | [lean-microscaling](https://github.com/shencebebetterme/lean-microscaling/blob/46ee5cfedfd9a4a2ea1918b77f537d89937bbdb2/README.zh-CN.md) |
| [Optimal Repairs for Saturating Byte Dot Products with lean-quantization and lean-quant-audit](https://hexagonmath.org/2612.12388v1) | [lean-quantization](https://github.com/shencebebetterme/lean-quantization/blob/1cc0b4125c2c6ecf3dc7b3b4fd906bbc06b36687/README.zh-CN.md)<br>[lean-quant-audit](https://github.com/shencebebetterme/lean-quant-audit/blob/0857e2793bfcd5b00670848fe207c81b99656b3c/README.zh-CN.md) |
| [Exact Robust Capacity for Top-k Expert Routing with lean-moe-routing](https://hexagonmath.org/2612.12390v1) | [lean-moe-routing](https://github.com/shencebebetterme/lean-moe-routing/blob/08b989a71a9d4b2bfc41b4283ff851e002dcd9f9/README.zh-CN.md) |
| [Reusing RustCrypto ML-KEM Proofs Across Compiler Builds with lean-ml-kem-ntt](https://hexagonmath.org/2612.12391v1) | [lean-ml-kem-ntt](https://github.com/shencebebetterme/lean-ml-kem-ntt/blob/7ace4308d2d8d0aba0e7f23794eac4cbcd3cdca9/docs/zh.md) |
| [Exact Timestamp Pruning and Nested Row Provenance with lean-parquet and lean-apache-arrow](https://hexagonmath.org/2612.12392v1) | [lean-parquet](https://github.com/shencebebetterme/lean-parquet/blob/596b55335c4d46d859f77007db90dc3d23ab4c27/README.zh-CN.md)<br>[lean-apache-arrow](https://github.com/shencebebetterme/lean-apache-arrow/blob/86683d43c5eb6344d6d3114156dee9ab8496c5fb/README.zh-CN.md) |
| [A Complete Binary Test for Window Rewrites in lean-stablehlo](https://hexagonmath.org/2612.12393v1) | [lean-stablehlo](https://github.com/shencebebetterme/lean-stablehlo/blob/879be2a438140af91371bb5771abf6762b520ca3/README.zh-CN.md) |

<!-- end generated directory -->

## 跑一条阅读路线

[查看 13 个工业案例并接入自己的记录](examples/industrial.zh-CN.md)。用 `industrial` 选择全部新增项目，优先试权重交接、Iceberg 位置删除和稳定币对账。

[湖仓升级实验](examples/iceberg/README.zh-CN.md)实测 60 次扫描。8 组多读中有 7 组首页金额未变。Lean 给出行号和金额分别从多长的前缀开始不同。

如果只想复验这 13 个项目，在总仓根目录运行以下命令，使用一个尚不存在的输出目录。默认通过 HTTPS 获取锁定版本。加 `--local` 可复用干净的同级项目。

```sh
JOBS=4 ./scripts/reproduce-industrial.sh ../industrial-review
```

准备 Git、Bash、Python 3.11 以上、C 编译器和 [Lean 4.35.0](lean-toolchain)。在本仓库根目录执行以下命令。通过 HTTPS 下载公开项目，工具链安装和克隆完成后，默认检查可离线运行。

```sh
python3 factory.py list finetune
python3 factory.py --root ../work clone --https finetune
python3 factory.py --root ../work --jobs 1 demo finetune
```

可以传入仓库名、上面的路线名、主题名（`training`、`data`、`inference`、`web3`、`systems`、`implementation`），或更新组别（`new`、`extended`、`existing`）。省略选择器时选中全部项目。单条路线按阅读顺序列出，设置 `--jobs 1` 即可顺序执行。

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

| 想核对什么 | 可以复验的证据 |
|---|---|
| 相同的输出能否隐藏错误？ | [PEFT 与钱包实测](evidence/CONTROL_CASES.md#相同的观测能否支持不同的结论)中，权重翻转一位后原样本输出不变，125 个 CPU 测试输入中有 56 个输出改变。两份钱包记录的回执完全相同，却把同一条日志归给了不同的调用。 |
| 检查拒绝就意味着结论为假吗？ | [32 份修改过的输入](evidence/VARIANTS.zh-CN.md)都被拒绝，其中 9 份仍满足原结论。 |
| 证明用的是我给的输入吗？ | [读回 Lean 记录](evidence/READBACK.zh-CN.md)，从 37 个项目独立重建 206 份输入。逐对证明每条命令下不同输入至少有一项可观测差异。 |
| 哪些结论仍依赖假设？ | [逐项审阅 90 条路径](evidence/PREMISES.zh-CN.md)，区分直接核对的事实、由此得到的推论和仍需信任的条件。 |
| 定理真的使用了证据吗？ | [重新签发 163 份证书](evidence/DERIVATIONS.zh-CN.md)，检查编译后的证明项。另有七个小例子，演示如何识别只提及见证与库定理却没有用到它们的证明。 |

用 Git 和 Python [独立复算关键数值](evidence/RECOMPUTE.zh-CN.md)。以下两份缓存记录的 logits 完全相同，只有一次读取位置不同。

```sh
python3 factory.py --root ../one-checkout clone lean-seq-packing --https
python3 -S -m factory.recompute --root ../one-checkout --check --diff R15 R16 kv-decode
```

## 联合实验

[工业联测](examples/industrial.zh-CN.md#联合证明)从训练发布追踪到推理前向，并核对跨链到账和商户分录。

十一个跨仓库实验都可以单独阅读。[验证记录](evidence/README.md)列出每项实测的适用范围。

### 一个文件行号如何变成写入地址

回到开头的查询。[联合证明](examples/scan.zh-CN.md)让两个库分别从相同的时间戳和过滤条件推导父行号，再核对 Arrow 的写入地址。第 9 行和第 10 行符合条件，但都不产生子项。

```mermaid
flowchart TD
    F["分组时间戳与过滤条件"] --> P["Parquet 剪枝"]
    F --> A["Arrow 过滤掩码"]
    P --> R["核对父行号 3、9、10、16"]
    A --> R
    R --> S["核对文件行号与子项位置"]
    S --> X["第 3 行的 4 个子项"]
    S --> Y["第 16 行的 4 个子项"]
```

把[第 16 行的四个子项误标为第 3 行](examples/Scan.lean)时，八个值依然完全一致。核对文件行号和子项位置，就能找出四处错写。

### 其他十项实验

- [训练发布与缓存](examples/Rollout.lean)逐项匹配训练源和前向实际使用的权重。清空缓存后读到一个旧字，全部输出分数仍然相同。
- [跨链到商户](examples/forwarding/README.zh-CN.md)在同一目标合约上实际转付两笔。交换订单登记后两套账都能通过本地检查，跨账检查却能定位两处错误。
- [PyTorch 训练](integrations/README.zh-CN.md#恢复的是哪个适配器) · 两个 LoRA 检查点都通过了同一项测试，损失却分别是 3.121 和 3.984。从恢复的权重追到打包后的 Llama 批次，定位差异。
- [本地以太坊支付](integrations/README.zh-CN.md#受益人是否收到-1000-个单位) · 两笔交易的回执都显示成功。核对转账日志，查看为什么第二条链上转账 1,000 却只到账 999。
- [链重组后的钱包交付](examples/branch.zh-CN.md)对照三次 Viem 等待、逐笔收据和 Anvil 区间查询。替换交易把条目 9 的 3 个单位记到条目 8，三笔收据都成功，总数也是 13。
- [专家并行](examples/exchange.zh-CN.md)追踪两个 Gloo 进程之间的八项任务。把收发两端的 −6 同时改成 −5，通信检查仍通过，专家检查依据给定的响应表拒绝了这项改动。[工作进程证明](examples/WorkerExchange.lean)还识别出被 ReLU 掩盖的输入错读。
- [链重组](evidence/reorg.json)追踪同一笔 Ganache 交易从第 3 块到第 4 块重新入链。两次构造的钱包和支付记录都通过各自检查，只有第二条日志属于给定规范链。
- [训练重放](examples/training.zh-CN.md)把 LoRA 权重合并、分布式重分片和样本打包串起来。在精确算术下，对比每一个因果前缀对应的投影结果和监督目标。
- [钱包与订单](examples/settlement.zh-CN.md)把已付款的交付定位到唯一调用和回执。只把订单号由 42 改成 43，两个独立检查仍然通过，联合检查却找不到匹配。
- [专家路由](examples/README.zh-CN.md)跟踪一个字节的变化，检查整数饱和如何影响专家选择、分发记录和仿射输出。本地打开 [index.html](index.html) 可调整输入并下载独立证明，用 `lean RouterCase.lean` 核验。

[离线黄页预览](directory/preview-zh.png) · [专家路由分数对比](lab/route-zh.png)

## 复现全部项目

```sh
./scripts/reproduce.sh ../proof-run --https
```

指定一个尚不存在的输出目录。脚本先测试总仓库，再构建所有[锁定版本](projects.json)，核对证明与示例链接，逐字节比较[十四份离线报告](evidence/README.md)，最后运行各项目的离线测试。两个 RustCrypto 项目采用 `--lean` 模式。加 `--local` 可复用干净的同级项目目录。完整复现在 Linux 上验证，需要 `sha256sum` 等常用命令，无需远端工作流。

### 离线查看证书和反证

全量复验结束后，在干净的总仓检出中把实测输入与证明一起打包。

```sh
python3 -m factory.bundle --run ../proof-run --out ../verified
python3 -m factory.bundle --run ../proof-run --verify ../verified/lean-proofs.zip
```

在本机打开 `../verified/lean-proofs/index.html`，可以逐项阅读假设、已验事实和结论，切换输入文件、Lean 证书和反证。[打包器](factory/bundle.py)还会写出带证据和校验清单的 ZIP。把 `--verify` 后的路径换成收到的 ZIP，即可与自己的可信复验结果逐字节比对，全程无需解压待验文件。前一步若用 `--local`，两条命令均加 `--root ..`。详见[核对范围](evidence/README.md)。

## 审计能说明什么

[统一审计](factory/audit.lean.in) 检查受支持 Lake 布局下已跟踪库模块中每条定理的传递公理依赖，只允许 `propext`、`Classical.choice` 和 `Quot.sound`。计数包含私有及自动生成的引理，排除独立可执行入口、示例、测试和外置依赖。联合证明单独记录。声明数量无法衡量一项标准的覆盖率。具体模型假设和未验证的边界见各项目说明。

修改总仓库后可运行 `./scripts/check.sh`。[验证记录](evidence/README.md) 说明如何重新生成页面、运行可选对照和测试浏览器交互。
