# 用记录中的数值独立复算

[English](RECOMPUTE.md) · [复算结果](recompute.json) · [Lean 读回](READBACK.zh-CN.md) · [74 个错误注入用例](../factory/recompute/controls.json)

钱包交付的总额可能正确，入账条目却有误。两种 LoRA 派发可能在一批输入上结果相同，换一个基向量就能区分。下表每条命令都从记录中选取具体数值独立计算，再在内存中同步修改输入和投影，检验计算过程能否抓住错误。

## 定位一次缓存误读

在可信的总仓根目录执行。需要 Git 和 Python 3.11 或更高版本。第一步克隆一个项目，接着两步只用标准库，无需安装框架、下载模型或构建 Lean。

```sh
python3 factory.py --root .. clone lean-seq-packing --https
python3 -S -m factory.recompute --root .. --check kv-decode
python3 -S -m factory.recompute --root .. --check --diff R15 R16 kv-decode
```

第二次复算定位到了 `/frames/2/rows/0/queries/1/reads/1/0`。第二层的首个读取位置从 1 变为 0，该槽位保存的数值刚好与预期相同。第一次复算列出五份路由或掩码检查失败、逐请求事件仍然相同的记录。[Lean 读回](READBACK.zh-CN.md)核对这两份记录，并给出区分证明 `apart15_16`。[受控变体实验](VARIANTS.zh-CN.md)另行核对原结论是否成立。

## 用两种方式复核全部项目

先从锁定的子仓复算，再用 Lean 编译、读回各项记录，从生成的目录执行相同的计算。

```sh
python3 factory.py --root .. --jobs 4 clone --https
out=$(mktemp -d)
python3 -S -m factory.recompute --root .. --check --out "$out/source.json"
python3 -m factory.readback --root .. --jobs 4 --check --out "$out/proofs"
python3 -S -m factory.recompute --readback "$out/proofs" --check --out "$out/compiled.json"
cmp "$out/source.json" "$out/compiled.json"
cmp evidence/recompute.json "$out/source.json"
```

- [子仓模式](../factory/recompute/sources.py)检查 Git 版本、原文件字节与已发布的摘要，从 142 份原件中重新生成 64 个变体。JSON 字段投影与读回实验共用。变体生成器需要启用 Python 的断言。
- `--readback` 依据可信总仓核对目录中的全部文件，再使用选中的记录。只读取数据，不执行目录中的代码，包括扩展名为 `.lean` 的文件。全量目录有 598 个文件，也可以使用包含所有指定命令的部分目录，或在更大的目录中只选若干命令。若需重新签发和内核复验，执行 `python3 -m factory.readback --root .. --verify "$out/proofs"`。
- 两种模式的[复算程序](../factory/recompute/replay.py)都会先对原有记录进行计算。随后在文件摘要检查之后，为每条命令分别注入两种错误。每种都在独立副本里同时修改输入和读回值。修改后的输入必须仍能投影出修改后的读回值，随后复算必须因指定原因拒绝。这样可以单独测试计算环节。这些改动不参与签发，也不计入证明数量。
- `--check` 还会与[发布的结果](recompute.json)逐项比对。默认将 JSON 写到标准输出。使用 `--out` 时必须指定新文件。退出码 0 表示所选检查均符合预期，包括预期的拒绝。退出码 1 表示检查失败或数据出错，2 表示用法错误。
- `--diff Rn Rm` 需要选一条命令，按指定方向列出前八处差异。用 `--limit N` 调整显示上限。位置按 JSON Pointer 表示，数组下标从零开始。缺失的一侧省略相应成员，以便与空值 null 区分。对象按键排序，数组逐下标比较，缺失子树计一处。首个差异可能与 Lean 证明选用的字段不同。

## 复算能说明什么

每行分别链接独立的 Python 计算和首份证书使用的库定理。编号在各条命令内独立计数。756 对记录中有 416 对退出码不同。15 对投影仅在一处有差异，其中 13 对的退出码不同。

这些计算针对固定样本，沿用已发布的输入、字段约定和采集完整性假设。它们不重新执行框架，也没有认证任意新输入。发现记录不一致时仍须查明来源。另见[字段边界](READBACK.zh-CN.md)、[采集方法](SOURCES.md)和[证书对照](COMPARISONS.md)。

| 复算 | 定理 | 输入 | 独立检查 |
|---|---|---:|---|
| [batchnorm](../factory/recompute/batchnorm.py) | [MiniAutodiff.BatchNorm.sound](https://github.com/shencebebetterme/lean-ai-labs/blob/e194a367848575ab1649397b5c38721dad634e11/MiniAutodiff/BatchNorm.lean#L207) | 3 | 原件 R1 和 R3 的 14 个训练刻度完全相同，4 个评估刻度均不同。R3 每批两次权重为 1/2 的更新与一次权重为 3/4 的更新给出相同的均值和方差，但计数器升到 8。 |
| [continuation](../factory/recompute/continuation.py) | [Reshard.Continuation.continuation](https://github.com/shencebebetterme/lean-resharding/blob/3a463d860c070260e4dcf848d63b313bfe4921a6/Reshard/Continuation.lean#L399) | 14 | 按原件 R6 的时钟重算 StepLR，两侧第 1 和第 3 步实际学习率相同，三步的权重差异数却为 0、17、17。派生样本 R12 两条历史一致，二阶矩却违反确定性，此检查不验证 AdamW 浮点运算。 |
| [custody](../factory/recompute/custody.py) | [Vault.Custody.every_prefix](https://github.com/shencebebetterme/lean-erc-vaults/blob/7e46af4df9fb794a7af451ad9e8e66d4a4c6c432/Vault/Custody/History.lean#L120) | 11 | 解码回调批准额，逐步累计代币退款。派生 R8 和 R9 的日志多重集相同，最终退款均为 120，但 R9 到第 14 步仅批准 60，已付 100。 |
| [groups](../factory/recompute/groups.py) | [Parquet.Multi.sound](https://github.com/shencebebetterme/lean-parquet/blob/37e96f3da6a4a5e53770e781884398dc962c0303/ParquetGroups.lean#L237) | 11 | 实采 R1 的扫描计数容许四种选组，仅一种保留全部命中，R3 漏行 3。派生 R7 和 R9 没有漏行，但各改一个跳过的时间戳可在已报统计和叶节点不变时分别漏掉行 3、5。 |
| [intent-batch](../factory/recompute/intent_batch.py) | [Intents.Batch.sound](https://github.com/shencebebetterme/lean-erc7683/blob/f7f2d0ba7ae826062a64639b9a6acc5629692547/Intents/Batch.lean#L646) | 10 | 将本地 EVM 交付参数与付款配对，R4 每份凭据只用一次，仍有两笔付款引用其他来源域。重算转账后，R8 中已清零的池又收到 64，R10 的同地址只在异链登记，余额仍为零。 |
| [kv-decode](../factory/recompute/kv_decode.py) | [Packing.KV.decode_equivalence](https://github.com/shencebebetterme/lean-seq-packing/blob/cd3bff7443a3f9d7897119067fc2aaa8f0211a97/Packing/KV.lean#L433) | 16 | 按请求身份重放取行，逐次比较读出的 K/V。实采 R7、R8 与派生 R10、R12、R16 均违反调用或掩码约束，事件流仍与可信无缓存参考完全一致。 |
| [lifetime](../factory/recompute/lifetime.py) | [DLPack.Lifetime.sound](https://github.com/shencebebetterme/lean-dlpack/blob/0ea83bacdbf1fd0cc48133157af08f76622c1d6e/DLPack/Lifetime.lean#L576) | 3 | 实采 R1 至 R3 的 16 个读数一致，按存储身份追踪得到回调位置 8、7、13。R3 把复制换成视图，若将回调移至事件 8，句柄 2 和 3 将在回调后读取借用存储。 |
| [mixed](../factory/recompute/mixed.py) | [Lora.Mixed.sound](https://github.com/shencebebetterme/lean-lora/blob/875e25e44dca918b471f59b521c8c7cc9a35cdc0/Lora/Mixed.lean#L236) | 4 | 在实采 PEFT 线性层上枚举 729 种派发，4 种符合 R3 的混批输出，其中 2 种还符合 A、B 层的激活记录。用基向量精确复算，这两种派发分别给出 3/2 与 7/2。 |
| [mxfp4-shards](../factory/recompute/mxfp4_shards.py) | [ModelConversion.Deploy.sound](https://github.com/shencebebetterme/lean-mxfp4-convert/blob/adf09eec983af1bf45aac797054413572ec9c729/ModelConversion/Deploy.lean#L304) | 3 | 逐进程匹配完整权重与源张量，定位实采 R3 注入的错位。重复的第 20 列与遗漏的第 73 列相同，99 个字变化仍保持全 1 结果，精确复算发现 96 个基向量中有 52 个能区分两侧。 |
| [narrow](../factory/recompute/narrow.py) | [MX.Narrow.Record.sound](https://github.com/shencebebetterme/lean-microscaling/blob/c7a25c9a7d8365453bc904ad194d8243eb923480/Microscaling/Narrow/Dot.lean#L143) | 3 | 原采集 R1 和 R3 的 MXFP4 精确点积位于同一半精度中点两侧。枚举 63,488 个有限 binary16 字，最近值分别为 3c02 和 3c01，两个 binary32 累加结果转半精度却都得到 3c02。 |
| [nested](../factory/recompute/nested.py) | [Arrow.Nested.sound](https://github.com/shencebebetterme/lean-apache-arrow/blob/820932ae8be8b2901b7ad816e5bc03951f316969/Arrow/Nested.lean#L132) | 3 | 原件 R1 与 R3 写回八个子项的缓冲区逐字节相同。独立解码有效位和列表偏移后，用批内父索引查整表可复现 R3 全部四处归属错误，将第 16 行的子项错派到第 3 行。 |
| [overlap](../factory/recompute/overlap.py) | [Collectives.Overlap.sound](https://github.com/shencebebetterme/lean-collectives/blob/bdbca11a4524680da9047789a8194b87769707af/Overlap.lean#L446) | 11 | 从等待依赖计算完成顺序，另查句柄与组内提交次序。实采 R3 在阻塞等待和允许超时提前返回时分别有 0 和 1 种顺序，派生 R7 保留相同的 150 毫秒预算，分别有 1 和 3 种。 |
| [pixels](../factory/recompute/pixels.py) | [CryptoAutomation.Pixels.sound](https://github.com/shencebebetterme/lean-crypto-tactics/blob/62fcb78a0751371bc6312fa494864990cc8db1a9/CryptoAutomation/Pixels.lean#L192) | 3 | 从 LLVM 存储指令反向追踪，R3 输出偏移 16 读取输入偏移 8，正确来源是 4。打包和独立解包各错 32 字节，串联后 64 个来源全部还原。 |
| [public-transfer](../factory/recompute/public_transfer.py) | [MlDsa.Transfer.sound](https://github.com/shencebebetterme/lean-ml-dsa-codec/blob/5ba819704375f8e404eeeda48ab3a66efc5f546d/MlDsa/Transfer.lean#L279) | 3 | 按声明偏移对照公开分片和源记录，再按到达顺序拼接。实采 R3 的每个源字节恰好被覆盖一次，但文本排序使 10,356 个位置中有 8,789 个字节不同。 |
| [qdq-axis](../factory/recompute/qdq_axis.py) | [Quantization.QAxis.Trace.sound](https://github.com/shencebebetterme/lean-quantization/blob/a879c06724a2625516683b784b7ccac313d7aac3/Quantization/QAxis.lean#L194) | 3 | 36 帧实测值都符合各自图。R3 校准编码有 12 处变化，反量化值全相同，探测输入的反量化值有 7 处变化，另用常量做模型推算时两侧编码都饱和至 127，反量化值仍有 12 处不同。 |
| [receipt-window](../factory/recompute/receipt_window.py) | [Reorg.Receipts.audit_sound](https://github.com/shencebebetterme/lean-reorg/blob/c43220509a3f5d599d795cd6bcada077a3bba93c/Reorg/Receipts.lean#L147) | 13 | Ganache 原件 R3 的第二笔收据从 0 重新编号，扫描从 3 继续。按交易顺序重建，派生 R12 和 R13 的三条可见日志相同，R13 另有一条被过滤的日志也占用了槽 3。 |
| [request-fork](../factory/recompute/request_fork.py) | [Prague.Electra.Fork.sound](https://github.com/shencebebetterme/lean-eth-requests/blob/55da2831869fc86c88d838c9ef527ea38a32caf7/Prague/Fork.lean#L357) | 3 | 根据可信区块标签和有序准入记录重建两条分支的队列。R1 中区块 20 和 30 返回的 232 字节完全相同，R3 的错误索引把槽位 3 的来源从区块 30 改成了 20。 |
| [settlement-retry](../factory/recompute/settlement_retry.py) | [Payments.Settlement.sound](https://github.com/shencebebetterme/lean-agent-payments/blob/d0be7ae8690969621a36015470974f78eb755cb9/Payments/SettlementSafety.lean#L320) | 3 | 按账单和交易号核对本地账本，R3 在下标 6 出现交易 2、3 重复扣款。末次回执共 74 美分，交易 2 的 29 美分仍未确认，实际已扣 103 美分。 |
| [ties](../factory/recompute/ties.py) | [SafeTensors.Ties.sound](https://github.com/shencebebetterme/lean-safetensors/blob/db72acaf03d928368b5cb6b8701448b3f37b4b3a/SafeTensors/Ties.lean#L345) | 5 | 按实采参数身份做有限差分并复算精确 SGD。实采 R5 两侧损失均为 −383，SGD 结果相同，但每次优化器访问加一会使位置 2、3、6、7 的结果不同。 |
| [vectored](../factory/recompute/vectored.py) | [MlKem.Vectored.sound](https://github.com/shencebebetterme/lean-ml-kem-ntt/blob/738b058da222fd13c5f7d97b96f6639873cb8931/MlKem/Vectored.lean#L211) | 3 | 在内存里重组公开字节，R1 和 R3 的读写计数相同。R3 写入、文件和分散读取三者吻合，却从偏移 743 起有 27 个字节偏离源帧，首处应为 174，实际读到 129。 |
| [vnni](../factory/recompute/vnni.py) | [DeploymentAudit.VNNI.sound](https://github.com/shencebebetterme/lean-quant-audit/blob/f0189bc9d044d8d8f13e84469170fe7aa7c205be/DeploymentAudit/VNNI.lean#L122) | 5 | 重算 128 个 32 位寄存器分量并对照物理与逻辑点积。在 R4 的 C 采集中交换权重后，全部快照仍与 R1 一致，逐坐标扰动定位到第 0 和 11 项，预测差值与 R5 实测的 6,885 一致。 |
| [wallet-delivery](../factory/recompute/wallet_delivery.py) | [Wallet.Delivery.sound](https://github.com/shencebebetterme/lean-wallet-calls/blob/c3071bcc39471a8faed146315b0601436099ef97/Wallet/DeliveryProof.lean#L277) | 3 | Anvil 原采集 R2 和 R3 的最终总额均为 13，第二笔回执刷新后深度为 4，缓存深度为 5。R3 的调用数据、事件和计数器都指向条目 8 的 3 个单位，钱包请求的是条目 9。 |
| [window](../factory/recompute/window.py) | [StableHLO.Window.sound](https://github.com/shencebebetterme/lean-stablehlo/blob/bb7537cd7a202622318a24384e9e1bae26f6a6e4/StableHLO/Window.lean#L553) | 11 | 重算实采 R3 的两种矩阵布局，18 处来源不同，26 个值却全相同，在内存中把补丁中心加一后出现四处差异，各自总和仍相等。派生 R5 仅在写行起点为 −3、−2、−1 时错位。 |
| [workers](../factory/recompute/workers.py) | [Moe.Workers.Trace.sound](https://github.com/shencebebetterme/lean-moe-routing/blob/1dfb99c121947d89104201c2a5a2b1c347bb621e/Moe/Workers.lean#L494) | 13 | 原采集 R1 和 R3 中，任务 5 在 ReLU 前的首项分别为 −10 和 −9，返回值均为 −11。派生 R7 和 R13 分别违反接收偏移和门控权重要求，仍满足原结果命题。 |
| [weight-sync](../factory/recompute/weight_sync.py) | [WeightSync.sound](https://github.com/shencebebetterme/lean-weight-sync/blob/1bcc569654850e805458f6e7bcb3c18fe351507b/WeightSync.lean#L80) | 3 | 按发布顺序重新组装两份投影。R3 的 128 个 BF16 字中有一处错误，80 项探针输出却与 R1 一致。 |
| [iceberg](../factory/recompute/iceberg.py) | [Iceberg.sound](https://github.com/shencebebetterme/lean-iceberg/blob/8b7da2bc31a2e26d07a694e6f38279d18d8f305c/Iceberg.lean#L203) | 3 | 在未过滤的文件上按原始位置删除。序号相同时，R3 返回位置 2、3，正确结果为 3、4。两页的金额都是 8、8。 |
| [stablecoin-ledger](../factory/recompute/stablecoin_ledger.py) | [StablecoinLedger.sound](https://github.com/shencebebetterme/lean-stablecoin-ledger/blob/2bdce568e025b35701201ef26a9be06e42b82b1c/StablecoinLedger.lean#L163) | 3 | 逐次还原已确认日志和应入账、应冲正分录。R3 交换两笔订单后，每个截面的账户余额仍与原来一致。 |
| [kv-cache](../factory/recompute/kv_cache.py) | [KVCache.sound](https://github.com/shencebebetterme/lean-kv-cache/blob/39d346822e029fb05160fdc11a0cf902d68f9551/KVCache/Replay.lean#L52) | 5 | 还原缓存页的写入者并核对使用时的权重。R3 读取旧前缀却不改变输出，R4 的末步 12 项分数全部变化，R5 只有 up[4,1] 这一个旧字。 |
| [tensor-layout](../factory/recompute/tensor_layout.py) | [TensorLayout.sound](https://github.com/shencebebetterme/lean-tensor-layout/blob/63251338b9d0fa69a773517a5e3f7480ca70e58d/TensorLayout.lean#L7) | 3 | 逐批解码 FP4 系数与缩放地址。R3 有 384 个缩放值错位，5,376 个系数变化，192 个行和仍一致。 |
| [ai-metering](../factory/recompute/ai_metering.py) | [AIMetering.sound](https://github.com/shencebebetterme/lean-ai-metering/blob/dff0571be71dc0d352cfb8c7a926c517c71f2615/AIMetering.lean#L117) | 4 | 分别按尝试和已完成请求重算价格。R3 将 480,000 纳美元错记给另一租户，R4 的缺失用量保留待定。 |
| [nccl-trace](../factory/recompute/nccl_trace.py) | [NCCLTrace.sound](https://github.com/shencebebetterme/lean-nccl-trace/blob/36139c6dce4747c8015063c5dee66378bed0d176/NCCLTrace.lean#L100) | 4 | 按 DDP 名称和传输位置分别归约。故障例中两种总和都为 40，R4 在次序不一致时仍保留相同的逐参数值。 |
| [cctp](../factory/recompute/cctp.py) | [CCTP.sound](https://github.com/shencebebetterme/lean-cctp/blob/916e4856c402afbc9e358824a4958af91d1acc14/CCTP/Settlement.lean#L145) | 3 | 重算净额并追溯每笔分录。两份等额回执有不同的消息身份，R2 还覆盖了 nonce 低 64 位相同的情况。 |
| [async-nav](../factory/recompute/async_nav.py) | [AsyncNAV.sound](https://github.com/shencebebetterme/lean-async-nav/blob/b9234b55dcf823b7a6c9b58c59be1c66c8e9e6ba/AsyncNAV.lean#L23) | 3 | 由已记录的持仓重算价格，将每次领取追溯到定价期并计算舍入尾差。R3 有四笔领取引用错误的期次。 |
| [paid-inference](../factory/recompute/paid_inference.py) | [PaidInference.sound](https://github.com/shencebebetterme/lean-paid-inference/blob/b0f3680049bac3fb5923e46874380de56a51efb1/PaidInference.lean#L35) | 5 | 按意图匹配扣款和模型结果。互换交付归属仍保留相同的响应体集合。R4 和 R5 覆盖交付中断与重复扣款。 |
| [cdc](../factory/recompute/cdc.py) | [CDC.sound](https://github.com/shencebebetterme/lean-cdc/blob/8538ff70c57351a2916b2fbd23fd24515c1a7219/CDC.lean#L297) | 3 | 逐个已保存的事务边界重放源表。R3 在检查点 2 将 30、70 记成 50、50，最终行仍与原来相同。 |
| [fix](../factory/recompute/fix.py) | [FIX.sound](https://github.com/shencebebetterme/lean-fix/blob/4db0b71894b0b5b250ddc4a02d80c7a3cf8a259c/FIX.lean#L94) | 3 | 按被引用的成交编号执行更正，重发不重复入账。R3 从序号 5 开始偏离，每一步的汇总仍相同。 |
| [rosbag](../factory/recompute/rosbag.py) | [ROSBag.sound](https://github.com/shencebebetterme/lean-rosbag/blob/dbb6afc4e5f02b3fae5666961567f9eaf16b8c38/ROSBag/Policy.lean#L55) | 4 | 为各点查找最近匹配的变换。R3 所有坐标都相同，第 6 号点却用了另一变换。R4 的探针得到 13，预期为 11。 |
