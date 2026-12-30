# Lean 实际读到了什么

[English](READBACK.md) · [逐条记录](readback.json) · [原始样本](COMPARISONS.md) · [受控变体](VARIANTS.zh-CN.md) · [对比两份记录](RECOMPUTE.zh-CN.md)

如果签发器和复验器恰好都漏掉一个字段，两者仍可能给出一致判断。这里从输入 JSON 独立重建数据，请 Lean 证明它和证书使用的记录相等。另从已编译的记录反向读出字段，逐项比对独立解析结果。

## 从一次缓存读取开始

最后两份 KV 样本记录的 logits 完全相同。查看第三帧第一行的第二个查询，第二层的来源列表从 `[1,2,3,4,5,6]` 变为 `[0,2,3,4,5,6]`。Lean 能证明两份记录不同，也能证明两者按请求投影出的事件流都与参考结果相同。

在可信的总仓目录下运行。克隆完成后，检查使用本地 Lean 工具链和 Python 标准库。

```sh
python3 factory.py --root .. clone lean-seq-packing --https
out=$(mktemp -d)
python3 -m factory.readback --root .. --out "$out/proofs" --check kv-decode
python3 -m factory.readback --root .. --verify "$out/proofs" kv-decode
```

打开 `$out/proofs/kv-decode`，对照 `R15.json` 和 `R16.json`，同名的 `.lean` 文件是各自的证书。在 `Alignment.lean` 里找 `aligned15`、`aligned16` 和 `apart15_16`。前两条把各自编译后的记录与独立构造的值联系起来。第三条通过读取位置证明两份记录不同。[变体实验](VARIANTS.zh-CN.md)另行核对命令判定和事件流等价定理。

## 复查全部命令

```sh
python3 factory.py --root .. --jobs 4 clone --https
out=$(mktemp -d)
python3 -m factory.readback --root .. --jobs 4 --out "$out/proofs" --check
python3 -m factory.readback --root .. --jobs 4 --verify "$out/proofs"
```

输出目录必须是新路径。两种运行方式都可在最后指定下表的一个或多个标签。`--check` 额外比对[发布的报告](readback.json)中所选的部分。`--verify` 总会核对这份报告，从可信源重建文件，按字节核对整个目录，不编译被核验目录中的代码。所有结果符合预期时返回 0，包含证书有效的预期拒绝。检查失败返回 1。输出路径已存在等参数错误返回 2。失败后请丢弃不完整输出。

## 各层分别检查什么

- [执行程序](../factory/readback/runner.py)覆盖 37 条命令的 **142 份原记录和 64 份派生输入**。原件与 Git 对象和[复采清单](recapture.json)核对，再从原件重新生成变体并逐条签发证书。证书摘要必须与[原记录](profiles.json)或[派生记录](variants.json)一致。每个项目选取一条已有路径。
- 独立的 Python 投影生成[只含数据的 Lean 表达式](../factory/readback/literal.py)。各条 `aligned` 定理均用 `rfl` 证明。[编译后检查](../factory/readback/inspect.lean.in)要求等式左端精确指向对应记录，右端不能引用样本模块或对照模块的声明。支付记录各有三项独立参数，Arrow 另有来源文件摘要，共增加 12 个等式。**218 条等式**中有 214 条无公理依赖。混合 LoRA 的四条沿用输入定义已有的 `propext`、`Classical.choice` 和 `Quot.sound`。
- 在每条命令内，对任意两份不同输入都证明记录不相等，共 **756 条不等式**，每对只计算一次。Python 找一个可以区分二者的字段，[Lean 证明](../factory/readback/alignment.lean.in)通过函数保等性和内核计算验证差异。即使输出相同，仍能找出位置、字段或顺序上的区别。结论限于所列样本，不能据此推断所有可能的输入都能唯一还原。
- [复验程序](../factory/readback/proof.py)用 `lean --trust=0` 编译 `Samples.lean` 和 `Alignment.lean`，通过 `leanchecker` 重放，再执行 `Inspect.lean`。两个模块中定理的传递依赖均受上述三项标准公理的限制。随后单独运行 `Readback.lean` 将结果保存到 `projections.json`。每份读回值都只能匹配同一命令中它自己的输入投影，保留数组顺序和类型。共核对 190,588 个标量，计入布尔值、整数、字符串和空值，不计对象键。

## 逐项范围

每行第一个链接打开独立的 Python 投影及重建程序，第二个打开 Lean 读回代码。仍需信任 JSON 解析、从原始字段到模型值的映射、工具链及观测完整性。内核检查与重建表达式的等式，运行时导出与文件摘要另行核对。除表中说明的字段外，格式标识、软件版本和 JSON 的原始写法在模型外。这份补充报告及其 598 个生成文件与[标准证明 ZIP](README.md)分别复验。

| 命令 | Lean | 输入 | 等式 | 不等式 | 标量 | 覆盖和边界 |
|---|---|---:|---:|---:|---:|---|
| [continuation](../factory/readback/continuation.py) | [读回](../factory/readback/continuation.lean.in) | 14 | 14 | 91 | 22592 | 优化器各单元、参数名、学习率历史和完整随机数状态。输入补丁还原成全部字，两层格式标识另外核对。 |
| [overlap](../factory/readback/overlap.py) | [读回](../factory/readback/overlap.lean.in) | 11 | 11 | 55 | 1733 | 逐进程通信、拆分、等待、重试编号和超时。省略的拆分列表补为空列表，格式与版本另查。 |
| [receipt-window](../factory/readback/receipt_window.py) | [读回](../factory/readback/receipt_window.lean.in) | 13 | 13 | 78 | 1861 | 区块、收据、日志位置、主题、过滤条件和查询结果。数量转为整数，外层要求日志的 removed 为假。 |
| [groups](../factory/readback/groups.py) | [读回](../factory/readback/groups.lean.in) | 11 | 11 | 55 | 1348 | 行、边界、空值计数、所选组、物理顺序和三套独立计数。SQL、引擎版本及文件来源在模型外。 |
| [kv-decode](../factory/readback/kv_decode.py) | [读回](../factory/readback/kv_decode.lean.in) | 16 | 16 | 120 | 10647 | 全部 JSON 字段，包括逐层来源和父行。缺少父行与父行编号为零可区分。 |
| [window](../factory/readback/window.py) | [读回](../factory/readback/window.lean.in) | 11 | 11 | 55 | 1425 | 形状、四组有符号区间、回绕标记和矩阵。标记取自限定目标图中的运算数，两份完整 IR 文本在模型外。 |
| [custody](../factory/readback/custody.py) | [读回](../factory/readback/custody.lean.in) | 11 | 11 | 55 | 10473 | 操作、成功标志、ABI 字节、日志、余额和供应量。模式由外层检查，按宽度区分空返回、选择器和完整字。 |
| [workers](../factory/readback/workers.py) | [读回](../factory/readback/workers.lean.in) | 13 | 13 | 78 | 4753 | 分发和返回包边界、槽位、专家层及加权结果。组包前另查版本、全组顺序、AllToAll 与 int64。 |
| [batchnorm](../factory/readback/batchnorm.py) | [读回](../factory/readback/batchnorm.lean.in) | 3 | 3 | 3 | 154 | Q16 统计量、计数、批次和求值结果。固定权重为零与累计平均可区分。 |
| [intent-batch](../factory/readback/intent_batch.py) | [读回](../factory/readback/intent_batch.lean.in) | 10 | 10 | 45 | 1572 | 订单域、行键、六个 ABI 参数、调用、位置和转账。交付选择器另查。 |
| [lifetime](../factory/readback/lifetime.py) | [读回](../factory/readback/lifetime.lean.in) | 3 | 3 | 3 | 246 | CPU 数据、存储句柄和生命周期事件。两种胶囊名称映射为不同布尔值。 |
| [mixed](../factory/readback/mixed.py) | [读回](../factory/readback/mixed.lean.in) | 4 | 4 | 6 | 1374 | 精确有理数矩阵、适配器因子、请求与派发及路由名称。按单位换算整数刻度，限标准 CPU 线性层配置。 |
| [mxfp4-shards](../factory/readback/mxfp4_shards.py) | [读回](../factory/readback/mxfp4_shards.lean.in) | 3 | 3 | 3 | 1785 | 所选张量的字节、形状、分片顺序和探针值。按层选取张量，头部编码、无关张量与容器元数据在模型外。 |
| [narrow](../factory/readback/narrow.py) | [读回](../factory/readback/narrow.lean.in) | 3 | 3 | 3 | 545 | 所有四位数据、尺度、累加器和结果字。十六进制大小写与文件标签在模型外。 |
| [nested](../factory/readback/nested.py) | [读回](../factory/readback/nested.lean.in) | 3 | 6 | 3 | 2506 | Arrow 缓冲区及切片之外的字节、有效位、偏移、查询和行来源。单独核对 Parquet 摘要，PyArrow 版本在模型外。 |
| [pixels](../factory/readback/pixels.py) | [读回](../factory/readback/pixels.lean.in) | 3 | 3 | 3 | 1659 | RGBA 数据、两个固定直线程序中的寄存器依赖、重排掩码和存储目标。对齐限制、元数据和写入时序在模型外。 |
| [public-transfer](../factory/readback/public_transfer.py) | [读回](../factory/readback/public_transfer.lean.in) | 3 | 3 | 3 | 62387 | 公开测试片段、标签、宽度和偏移。整数字与独立字节长度共同保留结尾的零。 |
| [qdq-axis](../factory/readback/qdq_axis.py) | [读回](../factory/readback/qdq_axis.lean.in) | 3 | 3 | 3 | 1626 | 逐轴参数、两个优化配置和参考引擎的观测帧。假定给出的计划描述相应 ONNX 图。 |
| [request-fork](../factory/readback/request_fork.py) | [读回](../factory/readback/request_fork.lean.in) | 3 | 3 | 3 | 404 | 两个队列分支与恢复快照。请求种类决定字节宽度，返回数据保持原有字节顺序。 |
| [settlement-retry](../factory/readback/settlement_retry.py) | [读回](../factory/readback/settlement_retry.lean.in) | 3 | 12 | 3 | 1149 | 帧、策略、既有用量与请求。后三项各有独立证书定义。另查额外数据为空，未使用的回复槽按超时建模。 |
| [ties](../factory/readback/ties.py) | [读回](../factory/readback/ties.lean.in) | 5 | 5 | 10 | 1532 | 完整检查点、张量视图、梯度和两次优化器执行。严格加载及固定 SGD 配置为前提。 |
| [vectored](../factory/readback/vectored.py) | [读回](../factory/readback/vectored.lean.in) | 3 | 3 | 3 | 12593 | 公开载荷、文件、偏移、写入向量及读取后的缓冲区。保留空向量和填充，操作系统行为在模型外。 |
| [vnni](../factory/readback/vnni.py) | [读回](../factory/readback/vnni.lean.in) | 5 | 5 | 10 | 1336 | 物理字节、累加器、偶数和奇数通道及观测结果。版本号在模型外。 |
| [wallet-delivery](../factory/readback/wallet_delivery.py) | [读回](../factory/readback/wallet_delivery.lean.in) | 3 | 3 | 3 | 1127 | 交易、收据、日志、等待和余额。定宽十六进制字段转为整数，钱包格式标识另查。 |
| [weight-sync](../factory/readback/weight_sync.py) | [读回](../factory/readback/weight_sync.lean.in) | 3 | 3 | 3 | 1247 | 各版 BF16 源矩阵、进程切片、启用确认、采样区间和探针结果。 |
| [iceberg](../factory/readback/iceberg.py) | [读回](../factory/readback/iceberg.lean.in) | 3 | 3 | 3 | 185 | 快照和文件序号、位置删除、任务、加载的掩码、两种读取器的扫描结果和有序页。 |
| [stablecoin-ledger](../factory/readback/stablecoin_ledger.py) | [读回](../factory/readback/stablecoin_ledger.lean.in) | 3 | 3 | 3 | 932 | 链策略、账户登记、历次区块历史、通知、入账批次和余额。 |
| [kv-cache](../factory/readback/kv_cache.py) | [读回](../factory/readback/kv_cache.lean.in) | 5 | 5 | 10 | 4472 | 布局、声明的投影、事件次序、物理页租约、前向权重、缓存字与分数。浮点观测按已记录的定点数处理。 |
| [tensor-layout](../factory/readback/tensor_layout.py) | [读回](../factory/readback/tensor_layout.lean.in) | 3 | 3 | 3 | 30678 | 批量形状、原始缩放值、打包字节、归属、设备布局偏移和打包的 FP4 数据。 |
| [ai-metering](../factory/readback/ai_metering.py) | [读回](../factory/readback/ai_metering.lean.in) | 4 | 4 | 6 | 199 | 供应商与零售价、逐次请求尝试、用量结单与客户分录。 |
| [nccl-trace](../factory/readback/nccl_trace.py) | [读回](../factory/readback/nccl_trace.lean.in) | 4 | 4 | 6 | 624 | 通信调用与追踪事件、进程组、梯度桶坐标、名称和梯度值。 |
| [cctp](../factory/readback/cctp.py) | [读回](../factory/readback/cctp.lean.in) | 3 | 3 | 3 | 270 | 部署路径、销毁、目标端回执、完整 nonce、重试及订单分录。 |
| [async-nav](../factory/readback/async_nav.py) | [读回](../factory/readback/async_nav.lean.in) | 3 | 3 | 3 | 1185 | 期初持仓、逐期请求与结算、截点及期末持仓。 |
| [paid-inference](../factory/readback/paid_inference.py) | [读回](../factory/readback/paid_inference.lean.in) | 5 | 5 | 10 | 664 | 请求、支付授权、转账、交付结果、模型数据和服务端账本。 |
| [cdc](../factory/readback/cdc.py) | [读回](../factory/readback/cdc.lean.in) | 3 | 3 | 3 | 423 | 初始行、已提交事务变更、投递顺序、检查点、目标写入与快照。 |
| [fix](../factory/readback/fix.py) | [读回](../factory/readback/fix.lean.in) | 3 | 3 | 3 | 534 | 已投递报告与消息序号、成交引用、回调、有效成交及账本汇总。 |
| [rosbag](../factory/readback/rosbag.py) | [读回](../factory/readback/rosbag.lean.in) | 4 | 4 | 6 | 2348 | 两端消息顺序、传感器与变换编号、解码后的测量值和报告坐标。 |
| **总计** | | **206** | **218** | **756** | **190,588** | 37 个项目 |
