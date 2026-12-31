# 证书究竟证明了什么？

[English](PREMISES.md) · [证明路径](DERIVATIONS.zh-CN.md) · [主案例](certificates.json) · [补充案例](profiles.json) · [验证记录](README.md)

可按项目或命令查阅。每一项分别说明对输入直接核对的事实、应用库定理得到的推论，以及仍需信任的条件。链接指向锁定提交和审阅前提时所用的源码行。

**90 条路径用到了 74 个不同的库定理。** 两个 Qwen 案例共用计数定理。新增工业案例中，每个项目都对基准样本和另外两份成功记录使用同一条规则。各起始案例按参数顺序共有 105 次输入引用，涉及 104 份不同的文件。[163 份编译后的证明记录](derivations.json)还包含其他实测记录与派生输入。

直接比对可以确立一次运行的等式。投影有时只取出已验证命题中的一项。若要判断是否支持更强的说法，应把对应定义和最终定理放在一起读。内核检查形式命题，运行时事件与记录值之间的对应仍需实测证据。

| 主案例 | 同项目的其他路径 |
| --- | --- |
| [lean-reorg](#lean-reorg) | [receipt-window](#receipt-window) |
| [lean-parquet](#lean-parquet) | [groups](#groups) |
| [lean-collectives](#lean-collectives) | [overlap](#overlap) |
| [lean-ai-labs](#lean-ai-labs) | [MiniGPU](#minigpu) · [MiniTensor](#minitensor) · [MiniFloat](#minifloat) · [MiniCompiler](#minicompiler) · [MiniCollectives](#minicollectives) · [MiniAttention](#miniattention) · [MiniKVCache](#minikvcache) · [batchnorm](#batchnorm) |
| [lean-seq-packing](#lean-seq-packing) | [kv-decode](#kv-decode) |
| [lean-lora](#lean-lora) | [mixed](#mixed) |
| [lean-resharding](#lean-resharding) | [continuation](#continuation) |
| [lean-apache-arrow](#lean-apache-arrow) | [nested](#nested) |
| [lean-safetensors](#lean-safetensors) | [qwen](#qwen) · [qwen-wide](#qwen-wide) · [ties](#ties) |
| [lean-dlpack](#lean-dlpack) | [lifetime](#lifetime) |
| [lean-mxfp4-convert](#lean-mxfp4-convert) | [row-words](#row-words) · [mxfp4-shards](#mxfp4-shards) |
| [lean-stablehlo](#lean-stablehlo) | [window](#window) |
| [lean-microscaling](#lean-microscaling) | [narrow](#narrow) |
| [lean-quantization](#lean-quantization) | [qdq-axis](#qdq-axis) |
| [lean-quant-audit](#lean-quant-audit) | [vnni](#vnni) |
| [lean-moe-routing](#lean-moe-routing) | [workers](#workers) |
| [lean-wallet-calls](#lean-wallet-calls) | [wallet](#wallet) · [viem-allowed](#viem-allowed) · [viem-blocked](#viem-blocked) · [wallet-delivery](#wallet-delivery) |
| [lean-erc7683](#lean-erc7683) | [intent-batch](#intent-batch) |
| [lean-agent-payments](#lean-agent-payments) | [settlement-retry](#settlement-retry) |
| [lean-erc-vaults](#lean-erc-vaults) | [custody](#custody) |
| [lean-eth-requests](#lean-eth-requests) | [encode](#encode) · [produce](#produce) · [queues](#queues) · [request-fork](#request-fork) |
| [lean-crypto-tactics](#lean-crypto-tactics) | [pixels](#pixels) |
| [lean-ml-dsa-codec](#lean-ml-dsa-codec) | [public-transfer](#public-transfer) |
| [lean-ml-kem-ntt](#lean-ml-kem-ntt) | [vectored](#vectored) |
| [lean-weight-sync](#lean-weight-sync) | [weight-sync](#weight-sync) |
| [lean-iceberg](#lean-iceberg) | [iceberg](#iceberg) |
| [lean-stablecoin-ledger](#lean-stablecoin-ledger) | [stablecoin-ledger](#stablecoin-ledger) |
| [lean-kv-cache](#lean-kv-cache) | [kv-cache](#kv-cache) |
| [lean-tensor-layout](#lean-tensor-layout) | [tensor-layout](#tensor-layout) |
| [lean-ai-metering](#lean-ai-metering) | [ai-metering](#ai-metering) |
| [lean-nccl-trace](#lean-nccl-trace) | [nccl-trace](#nccl-trace) |
| [lean-cctp](#lean-cctp) | [cctp](#cctp) |
| [lean-async-nav](#lean-async-nav) | [async-nav](#async-nav) |
| [lean-paid-inference](#lean-paid-inference) | [paid-inference](#paid-inference) |
| [lean-cdc](#lean-cdc) | [cdc](#cdc) |
| [lean-fix](#lean-fix) | [fix](#fix) |
| [lean-rosbag](#lean-rosbag) | [rosbag](#rosbag) |

## 复验一个结果

在可信的总仓内执行。下列命令重新签发训练恢复主案例的证书和连续训练实验的各份证书。[复验说明](DERIVATIONS.zh-CN.md)介绍输出字段以及如何选择其他项目。

```sh
python3 factory.py --root .. clone lean-resharding --https
python3 -S -m factory.derivations --root .. --check lean-resharding
```

## lean-reorg

[`Reorg.recovery_sound`](https://github.com/shencebebetterme/lean-reorg/blob/c43220509a3f5d599d795cd6bcada077a3bba93c/Reorg/Recovery.lean#L171) · [检查定义或辅助引理](https://github.com/shencebebetterme/lean-reorg/blob/c43220509a3f5d599d795cd6bcada077a3bba93c/Reorg/Recovery.lean#L72) · [`fork-replay.json`](https://github.com/shencebebetterme/lean-reorg/blob/c43220509a3f5d599d795cd6bcada077a3bba93c/examples/fork-replay.json)

- **已核前提** (`accepted`) 核对 Ganache 区块链接和日志位置，要求检查点与补扫段分别同对应规范区段严格有序且双向覆盖。中间操作仅限回滚高度及以上，后续只可重复投递或移除不存在的日志。
- **推论** (`consistent`) 由有序和双向包含推出两段分别相等。回滚消除中间操作的影响，再由补扫与重复投递的不变性证明任意后续前缀及最终结果均等于整窗重建。
- **边界** 信任规范链选择和同一过滤条件下的完整区块日志。移除、断线和投递时序由实验注入，未验证旧分支祖先关系或共识最终性。

### receipt-window

[`Reorg.Receipts.audit_sound`](https://github.com/shencebebetterme/lean-reorg/blob/c43220509a3f5d599d795cd6bcada077a3bba93c/Reorg/Receipts.lean#L147) · [检查定义或辅助引理](https://github.com/shencebebetterme/lean-reorg/blob/c43220509a3f5d599d795cd6bcada077a3bba93c/Reorg/ReceiptModel.lean#L148) · [`receipt-window.json`](https://github.com/shencebebetterme/lean-reorg/blob/c43220509a3f5d599d795cd6bcada077a3bba93c/examples/receipt-window.json)

- **已核前提** (`ReceiptReplay.checked`) 用 Ganache 区块和收据核对连续高度、父链接、每笔交易的收据及块内日志序号。查询结果须严格有序，每项来自收据并满足地址和主题位置过滤，总数等于各收据匹配数之和。
- **推论** (`ReceiptReplay.result`) 严格顺序排除重复，等长子集排除遗漏，再由顺序唯一性推出查询结果逐项等于过滤后的收据重建。对任意旧索引，从起始高度回滚并补扫得到保留的低区段加上重建窗口。
- **边界** 信任规范区块、交易清单和收据日志真实完整。证明保留较低区段的原值，未验证其正确性，查询终点以上的旧记录也会被回滚。

## lean-parquet

[`Parquet.accepted_preserves_positions`](https://github.com/shencebebetterme/lean-parquet/blob/596b55335c4d46d859f77007db90dc3d23ab4c27/Parquet.lean#L220) · [检查定义或辅助引理](https://github.com/shencebebetterme/lean-parquet/blob/596b55335c4d46d859f77007db90dc3d23ab4c27/Parquet.lean#L157) · [`mixed-groups.json`](https://github.com/shencebebetterme/lean-parquet/blob/596b55335c4d46d859f77007db90dc3d23ab4c27/examples/mixed-groups.json)

- **已核前提** (`accepted`) 证书从四个行组的 JSON 推算出只跳过第 0 组。统计信息须覆盖每行，且每个跳过的组都须排除谓词为真的可能。
- **推论** (`rowIds`) 对 SQL 三值谓词归纳证明排除条件可靠，遇到跨日区间就放弃日内时间的端点界。再按行组归纳，证明剪枝保留匹配行的组号、组内位置、顺序和重数。
- **边界** 证明针对给定计划。文件解码在核外，时间模型限无时区的可空微秒时间戳。

### groups

[`Parquet.Multi.sound`](https://github.com/shencebebetterme/lean-parquet/blob/596b55335c4d46d859f77007db90dc3d23ab4c27/ParquetGroups.lean#L237) · [检查定义或辅助引理](https://github.com/shencebebetterme/lean-parquet/blob/596b55335c4d46d859f77007db90dc3d23ab4c27/ParquetGroups.lean#L203) · [`groups-safe.json`](https://github.com/shencebebetterme/lean-parquet/blob/596b55335c4d46d859f77007db90dc3d23ab4c27/examples/groups-safe.json)

- **已核前提** (`GroupReplay.checked`) 核对七组行号、统计、跳过依据、计数器及整组读取顺序。DataFusion 剪枝与全扫结果各按自己的输入复算，DuckDB 与全扫基线相等是直接检查项。
- **推论** (`GroupReplay.result`) 按累计组长重建行号并逐组排除漏行，证明 IS TRUE 放在任一子条件时都得到独立全扫的有序结果。还证明行号唯一归属，且跳过组的统计范围内任何值都不能匹配。
- **边界** 信任文件解码和执行计划与谓词的对应。扫描流与最终结果分次采集，保留组由扫描行号推得。

## lean-collectives

[`Collectives.accepted_semantics`](https://github.com/shencebebetterme/lean-collectives/blob/bdbca11a4524680da9047789a8194b87769707af/Collectives.lean#L504) · [检查定义或辅助引理](https://github.com/shencebebetterme/lean-collectives/blob/bdbca11a4524680da9047789a8194b87769707af/Collectives.lean#L90) · [`gloo.json`](https://github.com/shencebebetterme/lean-collectives/blob/bdbca11a4524680da9047789a8194b87769707af/examples/gloo.json)

- **已核前提** (`Replay.verdict`) 按组内顺序核对三个进程六轮通信的操作、整数类型、长度和广播根。四类操作直接比对由输入算出的输出，AllToAll 和 Send/Recv 逐对比对收发计数和数据块。
- **推论** (`Replay.semantics`) 由轮数和长度约束证明每个事件、每个求和项都实际存在。由分块总长和逐块对应推出接收缓冲区恰好按来源顺序拼成，允许零长度分块。
- **边界** 信任单组记录完整且归属正确，Send/Recv 每个方向限一个非自身同伴。数学整数之和须可表示，未覆盖中间溢出或网络实现。

### overlap

[`Collectives.Overlap.sound`](https://github.com/shencebebetterme/lean-collectives/blob/bdbca11a4524680da9047789a8194b87769707af/Overlap.lean#L446) · [检查定义或辅助引理](https://github.com/shencebebetterme/lean-collectives/blob/bdbca11a4524680da9047789a8194b87769707af/Overlap.lean#L434) · [`overlap.json`](https://github.com/shencebebetterme/lean-collectives/blob/bdbca11a4524680da9047789a8194b87769707af/examples/overlap.json)

- **已核前提** (`OverlapReplay.checked`) 逐组核对通信，逐进程核对成员资格、句柄配对和组内提交顺序。把首次等待视为必须等到调用完成时，贪心搜索须覆盖所有调用。
- **推论** (`OverlapReplay.result`) 完成集合扩大时，已就绪且尚未完成的调用仍然就绪。由此得到无重复的完整执行顺序，并证明从任一未完成集合都能继续，允许超时返回但保留重试等待时也成立。
- **边界** 假定进程事件流完整有序、超时记录准确、提交不阻塞且缓冲区独立。理想模型不保证实际后端无死锁或按时完成。

## lean-ai-labs

[`MiniAutodiff.Capture.check_iff`](https://github.com/shencebebetterme/lean-ai-labs/blob/e194a367848575ab1649397b5c38721dad634e11/MiniAutodiff/Capture.lean#L100) · [检查定义或辅助引理](https://github.com/shencebebetterme/lean-ai-labs/blob/e194a367848575ab1649397b5c38721dad634e11/MiniAutodiff/Capture.lean#L40) · [`autodiff.json`](https://github.com/shencebebetterme/lean-ai-labs/blob/e194a367848575ab1649397b5c38721dad634e11/examples/autodiff.json)

- **已核前提** (`Recorded.replay`) 从 PyTorch FX 的标量加乘指令还原表达式。直接检查前向值和初始梯度长度，并用种子 −3 从原缓冲区反向累加，逐项比对实测梯度。
- **推论** (`Recorded.valid`) accumulation 将反向增量联系到前向导数，expansion 证明沿任一输入坐标作整数扰动时，扣除常数项和一次项后的余量是步长平方的倍数。本例带种子的一次项系数是 42 和 −36。
- **边界** 信任 FX 图、初始缓冲区和观测值的提取。证明采用整数多项式语义，未覆盖一般浮点舍入。

### MiniGPU

[`MiniGPU.Capture.sound`](https://github.com/shencebebetterme/lean-ai-labs/blob/e194a367848575ab1649397b5c38721dad634e11/MiniGPU/Capture.lean#L26) · [检查定义或辅助引理](https://github.com/shencebebetterme/lean-ai-labs/blob/e194a367848575ab1649397b5c38721dad634e11/MiniGPU/Tile.lean#L49) · [`MiniGPU.json`](https://github.com/shencebebetterme/lean-ai-labs/blob/e194a367848575ab1649397b5c38721dad634e11/examples/observations/MiniGPU.json)

- **已核前提** (`Observed.checked`) PyTorch 在 CPU 上对 128 × 4 个位置做九轮探测。每轮以 127 和 128 表示一个地址位，逐位置核对观测与分块布局的预测。
- **推论** (`Observed.conclusion`) nine_iff 利用 512 个槽位的地址恰好由九位确定，证明任何符合全部观测的固定读地址函数都等于分块映射，无需预设它是排列。
- **边界** 信任逐位置采集和位序，要求各轮使用同一固定映射。未检查数据相关寻址或 GPU 执行。

### MiniTensor

[`MiniTensor.Capture.sound`](https://github.com/shencebebetterme/lean-ai-labs/blob/e194a367848575ab1649397b5c38721dad634e11/MiniTensor/Capture.lean#L23) · [检查定义或辅助引理](https://github.com/shencebebetterme/lean-ai-labs/blob/e194a367848575ab1649397b5c38721dad634e11/MiniTensor/AttentionScore.lean#L29) · [`MiniTensor.json`](https://github.com/shencebebetterme/lean-ai-labs/blob/e194a367848575ab1649397b5c38721dad634e11/examples/observations/MiniTensor.json)

- **已核前提** (`Observed.checked`) 从七个存储整数按偏移 1、步长 (3, 1) 读取 2 × 2 键矩阵，核对 PyTorch 两个单位基查询的四个实测得分。
- **推论** (`Observed.conclusion`) select 证明基向量点积选出对应元素，因此观测矩阵的每一列等于相应的键行。对这些列做点积即可推出任意二维整数查询的得分。
- **边界** 信任存储内容、视图布局和查询顺序。推广只适用于实测矩阵的线性延拓，未观测其他查询的框架执行。

### MiniFloat

[`MiniFloat.Capture.sound`](https://github.com/shencebebetterme/lean-ai-labs/blob/e194a367848575ab1649397b5c38721dad634e11/MiniFloat/Capture.lean#L23) · [检查定义或辅助引理](https://github.com/shencebebetterme/lean-ai-labs/blob/e194a367848575ab1649397b5c38721dad634e11/MiniFloat/E2M1.lean#L42) · [`MiniFloat.json`](https://github.com/shencebebetterme/lean-ai-labs/blob/e194a367848575ab1649397b5c38721dad634e11/examples/observations/MiniFloat.json)

- **已核前提** (`Observed.checked`) 对正负两个符号和从 0 到 48 的整数 i，逐项核对 ml_dtypes 在幅值 i/8 上产生的 98 个 E2M1 编码，包括正负零。
- **推论** (`Observed.conclusion`) 编码等于 convert 的输出是直接检查项。nearest_even 分析七个中点并逐一比较八种候选幅值，证明所选编码距离最小，遇到不同幅值等距时取偶码。
- **边界** 信任输入网格、符号及四位编码的采集。证书只覆盖这 98 个观测，不保证任意浮点输入的转换。

### MiniCompiler

[`MiniCompiler.Capture.sound`](https://github.com/shencebebetterme/lean-ai-labs/blob/e194a367848575ab1649397b5c38721dad634e11/MiniCompiler/Capture.lean#L20) · [检查定义或辅助引理](https://github.com/shencebebetterme/lean-ai-labs/blob/e194a367848575ab1649397b5c38721dad634e11/MiniCompiler/Half.lean#L10) · [`MiniCompiler.json`](https://github.com/shencebebetterme/lean-ai-labs/blob/e194a367848575ab1649397b5c38721dad634e11/examples/observations/MiniCompiler.json)

- **已核前提** (`Observed.checked`) 对 −128 到 127 的每个整数调用经 Clang 编译的 C 除二函数，逐项核对其返回值与负数先加一再算术右移的模型。
- **推论** (`Observed.conclusion`) biased_exact 证明修正后的右移等于向零截断除法，shift_exact 刻画直接右移何时也正确。表中恰有 64 个负奇数不满足该条件。
- **边界** 信任宿主整数调用和输入顺序。Lean 使用无界整数，未证明编译器整体正确或所有 C 平台的负数右移行为。

### MiniCollectives

[`MiniCollectives.Capture.sound`](https://github.com/shencebebetterme/lean-ai-labs/blob/e194a367848575ab1649397b5c38721dad634e11/MiniCollectives/Capture.lean#L28) · [检查定义或辅助引理](https://github.com/shencebebetterme/lean-ai-labs/blob/e194a367848575ab1649397b5c38721dad634e11/MiniCollectives/Capture.lean#L12) · [`MiniCollectives.json`](https://github.com/shencebebetterme/lean-ai-labs/blob/e194a367848575ab1649397b5c38721dad634e11/examples/observations/MiniCollectives.json)

- **已核前提** (`Observed.checked`) 以四个 Gloo 进程的第零轮消息值为输入，逐轮核对步长为 1 的环形传输值和累计值。另一次 all_reduce 的实测值与环的末轮累计值相等是直接检查项。
- **推论** (`Observed.conclusion`) token_origin 按轮次归纳得到每个消息值对应的输入位置，all_reduce 证明三轮后各进程都得到全部输入之和。由已验等式，独立参考值也等于该和 8。
- **边界** 信任进程编号与同步轮次的采集，采用精确整数加法。两个进程初值同为 2，单凭消息值无法唯一识别实际发送方。

### MiniAttention

[`MiniAttention.Capture.sound`](https://github.com/shencebebetterme/lean-ai-labs/blob/e194a367848575ab1649397b5c38721dad634e11/MiniAttention/Capture.lean#L31) · [检查定义或辅助引理](https://github.com/shencebebetterme/lean-ai-labs/blob/e194a367848575ab1649397b5c38721dad634e11/MiniAttention/Online.lean#L79) · [`MiniAttention.json`](https://github.com/shencebebetterme/lean-ai-labs/blob/e194a367848575ab1649397b5c38721dad634e11/examples/observations/MiniAttention.json)

- **已核前提** (`Observed.checked`) 检查未遮蔽分数不超过上限，并逐块核对 PyTorch 在 CPU 上记录的状态与按各自峰值缩放的预测。另查合并读数是否等于对两块实测状态执行 merge 的结果。
- **推论** (`Observed.conclusion`) merge_scale 证明对齐峰值时的二次幂除法整除，进而推出合并状态等于拼接后一次计算的缩放状态。交叉相乘保持归一化关系，本例权重和为 5，加权和为 −4。
- **边界** 信任遮蔽和分块记录，限精确的二次幂权重模型。权重和为零时交叉等式不定义比值，未证明浮点 softmax。

### MiniKVCache

[`MiniKVCache.Capture.sound`](https://github.com/shencebebetterme/lean-ai-labs/blob/e194a367848575ab1649397b5c38721dad634e11/MiniKVCache/Capture.lean#L34) · [检查定义或辅助引理](https://github.com/shencebebetterme/lean-ai-labs/blob/e194a367848575ab1649397b5c38721dad634e11/MiniKVCache/Pages.lean#L48) · [`MiniKVCache.json`](https://github.com/shencebebetterme/lean-ai-labs/blob/e194a367848575ab1649397b5c38721dad634e11/examples/observations/MiniKVCache.json)

- **已核前提** (`Observed.checked`) 从 PyTorch 写前快照和写指令确定目标页，检查其他持有者未引用该页，并逐项核对写后页表和物理页池是否符合复制后写入的模型。
- **推论** (`Observed.conclusion`) store_correct 按持有者分类，利用目标页独占条件推出逻辑视图仅改变指定位置。本例写入 99 后，另一持有者仍读到 11 和 12。
- **边界** 信任页表、页池和写指令的采集。证书只覆盖两名持有者、两个双元素物理页上的一次写入，未核验并发和分配器。

### batchnorm

[`MiniAutodiff.BatchNorm.sound`](https://github.com/shencebebetterme/lean-ai-labs/blob/e194a367848575ab1649397b5c38721dad634e11/MiniAutodiff/BatchNorm.lean#L207) · [检查定义或辅助引理](https://github.com/shencebebetterme/lean-ai-labs/blob/e194a367848575ab1649397b5c38721dad634e11/MiniAutodiff/BatchNorm.lean#L46) · [`direct.json`](https://github.com/shencebebetterme/lean-ai-labs/blob/e194a367848575ab1649397b5c38721dad634e11/examples/batchnorm/direct.json)

- **已核前提** (`BatchReplay.checked`) 分块合并原始矩后，核对 PyTorch 每批反向传播后的计数、均值及用无偏批方差更新的运行方差。训练与评估输出的 Q16 舍入区间、评估后状态与末批快照相等都直接检查。
- **推论** (`BatchReplay.result`) 利用成对差平方和恒等式，在给定动量下仅凭初始状态与各批输入进行有理数递推，归纳证明每个前缀的状态和批次计数。严格半刻度界限还给出训练与评估输出的唯一性。
- **边界** 信任逻辑批次边界和实采快照，限单通道、无仿射参数、整数输入与精确 Q16 缓冲区。半刻度平局不通过，未证明梯度或一般浮点行为。

## lean-seq-packing

[`Packing.Measured.source_mean`](https://github.com/shencebebetterme/lean-seq-packing/blob/cd3bff7443a3f9d7897119067fc2aaa8f0211a97/Packing/Measured.lean#L283) · [检查定义或辅助引理](https://github.com/shencebebetterme/lean-seq-packing/blob/cd3bff7443a3f9d7897119067fc2aaa8f0211a97/Packing/Measured.lean#L109) · [`ddp.json`](https://github.com/shencebebetterme/lean-seq-packing/blob/cd3bff7443a3f9d7897119067fc2aaa8f0211a97/examples/measured/ddp.json)

- **已核前提** (`MeasuredReplay.accepted`) 按源样本核对标签、累积和同步计划。本窗口执行更新，用整数交叉相乘核对各微批贡献，并将各进程及独立单进程结果的 65 个坐标分别与归约值比对。
- **推论** (`MeasuredReplay.sourceMean`) DDP 平均抵消局部缩放中的进程数因子。逐行证明移位后的有效标签与受监督的相邻词元对一一对应，推出每个坐标等于本例五个词元对得分的精确均值。
- **边界** 仅覆盖固定 8×8 嵌入在 10⁻¹² 网格上的损失和梯度。信任评分公式、浮点计算、量化和钩子采集，未证明任意模型的自动微分。

### kv-decode

[`Packing.KV.decode_equivalence`](https://github.com/shencebebetterme/lean-seq-packing/blob/cd3bff7443a3f9d7897119067fc2aaa8f0211a97/Packing/KV.lean#L433) · [检查定义或辅助引理](https://github.com/shencebebetterme/lean-seq-packing/blob/cd3bff7443a3f9d7897119067fc2aaa8f0211a97/Packing/KV.lean#L96) · [`swap.json`](https://github.com/shencebebetterme/lean-seq-packing/blob/cd3bff7443a3f9d7897119067fc2aaa8f0211a97/examples/kv/swap.json)

- **已核前提** (`KVReplay.checked`) 逐帧核对各层 K/V 的父行选择、旧缓存保留和新投影。查询的词元、位置、读取槽序列及 logits 直接与无缓存记录和因果规则给出的期望值比对。
- **推论** (`KVReplay.result`) 按帧归纳，证明去掉左填充后得到请求的逻辑缓存前缀。沿物理槽读取各层 K/V 并拼接各帧，推出每个请求的完整事件流及上下文等于独立运行的记录。
- **边界** 信任请求身份、独立参考记录和 CPU 采集，限单个 KV 头和共同的 10⁻⁴ 网格。未从注意力公式推导 logits，选择操作有误时事件流仍可能相同。

## lean-lora

[`Lora.Peft.certified`](https://github.com/shencebebetterme/lean-lora/blob/875e25e44dca918b471f59b521c8c7cc9a35cdc0/Lora/Peft.lean#L107) · [检查定义或辅助引理](https://github.com/shencebebetterme/lean-lora/blob/875e25e44dca918b471f59b521c8c7cc9a35cdc0/Lora/Peft.lean#L88) · [`input.json`](https://github.com/shencebebetterme/lean-lora/blob/875e25e44dca918b471f59b521c8c7cc9a35cdc0/examples/conv1d/input.json) · [`adapter_config.json`](https://github.com/shencebebetterme/lean-lora/blob/875e25e44dca918b471f59b521c8c7cc9a35cdc0/examples/conv1d/adapter_config.json) · [`base.safetensors`](https://github.com/shencebebetterme/lean-lora/blob/875e25e44dca918b471f59b521c8c7cc9a35cdc0/examples/conv1d/base.safetensors) · [`adapter_model.safetensors`](https://github.com/shencebebetterme/lean-lora/blob/875e25e44dca918b471f59b521c8c7cc9a35cdc0/examples/conv1d/adapter_model.safetensors) · [`peft_merged.safetensors`](https://github.com/shencebebetterme/lean-lora/blob/875e25e44dca918b471f59b521c8c7cc9a35cdc0/examples/conv1d/peft_merged.safetensors) · [`run.json`](https://github.com/shencebebetterme/lean-lora/blob/875e25e44dca918b471f59b521c8c7cc9a35cdc0/examples/conv1d/run.json)

- **已核前提** (`linked`) 按存储顺序解码 PEFT 的因子、原始与合并权重、偏置、输入和运行记录。核对缩放为 3/2、转置存储下的每个合并系数及两次实测输出与候选投影的对应。
- **推论** (`capturedMerge`) 由逐项相等恢复整个合并矩阵，再用矩阵分配律与乘法结合律证明对任意有理输入，合并投影等于带偏置的原投影加缩放后的适配器输出。代入样例即得两次解码输出相等。
- **边界** 信任配置解析、文件头到张量切片的映射和 PEFT 采集。证明限单层精确算术，未覆盖一般浮点舍入。

### mixed

[`Lora.Mixed.sound`](https://github.com/shencebebetterme/lean-lora/blob/875e25e44dca918b471f59b521c8c7cc9a35cdc0/Lora/Mixed.lean#L236) · [检查定义或辅助引理](https://github.com/shencebebetterme/lean-lora/blob/875e25e44dca918b471f59b521c8c7cc9a35cdc0/Lora/Mixed.lean#L192) · [`mixed.json`](https://github.com/shencebebetterme/lean-lora/blob/875e25e44dca918b471f59b521c8c7cc9a35cdc0/examples/mixed.json)

- **已核前提** (`Observed.checked`) 从 PEFT 请求和钩子记录的分发名称分别生成各组行号并核对，同时检查分支中间值、缩放、增量矩阵、合并顺序、权重和偏置。六行样例直接比较混批与逐行、叠加与合并输出，并核对禁用适配器的结果。
- **推论** (`Observed.conclusion`) 由各组行号唯一恢复逐行路由，包括仅用基础层的行。由线性性和增量求和的置换不变性，推出任意有理输入下，覆盖所需分支且无重复的遍历等价于逐行选择，合并投影等价于任意顺序叠加活跃适配器。
- **边界** 信任预期请求和钩子采集。限评估模式下单层投影，未覆盖 dropout、适配器偏置或一般 F32 舍入。

## lean-resharding

[`Reshard.Optimizer.next_sharded`](https://github.com/shencebebetterme/lean-resharding/blob/3a463d860c070260e4dcf848d63b313bfe4921a6/Reshard/Optimizer.lean#L265) · [检查定义或辅助引理](https://github.com/shencebebetterme/lean-resharding/blob/3a463d860c070260e4dcf848d63b313bfe4921a6/Reshard/Optimizer.lean#L96) · [`adam.json`](https://github.com/shencebebetterme/lean-resharding/blob/3a463d860c070260e4dcf848d63b313bfe4921a6/examples/optimizer/adam.json)

- **已核前提** (`ResumeCapture.accepted`) 按参数全名核对 DCP 导出的状态来源、形状、参数组、超参数和步数。连续分片组装后的布局、权重及一阶和二阶矩须逐项匹配保存记录。
- **推论** (`ResumeCapture.reassembled`) 由名称唯一、覆盖完整和逐名匹配得出两边按名查询相同。对分片归纳，把局部下标加上全局偏移，证明分片做一步 AdamW 再组装与整体更新一致，含更新后的矩和步数。
- **边界** 信任导出完整、来源标注和目标布局正确。两路共用输入、随机状态、确定性梯度函数和标量算术，未验证 PyTorch 的舍入或分布式读写。

### continuation

[`Reshard.Continuation.continuation`](https://github.com/shencebebetterme/lean-resharding/blob/3a463d860c070260e4dcf848d63b313bfe4921a6/Reshard/Continuation.lean#L399) · [检查定义或辅助引理](https://github.com/shencebebetterme/lean-resharding/blob/3a463d860c070260e4dcf848d63b313bfe4921a6/Reshard/Continuation.lean#L99) · [`replay.json`](https://github.com/shencebebetterme/lean-resharding/blob/3a463d860c070260e4dcf848d63b313bfe4921a6/examples/continuation/replay.json)

- **已核前提** (`ContinuationReplay.checked`) checkpointOK 只核对优化器和检查点初态。采样排列、游标、批量大小、CPU 随机数状态和 StepLR 状态须符合模型约束且恢复前后一致。
- **推论** (`ContinuationReplay.result`) 每步更新保持分片连续，且先更新再组装等同于先组装再更新。对步数上限归纳，得到本轮剩余数据任意执行前缀的批次、掩码、损失、梯度及更新后状态相同。
- **边界** 两路须使用相同数据和同一确定性计算引擎。实采轨迹相等由 measured 另行直接检查，未证明 CPU 随机数算法或浮点内核。

## lean-apache-arrow

[`Arrow.Replay.uniqueTake`](https://github.com/shencebebetterme/lean-apache-arrow/blob/86683d43c5eb6344d6d3114156dee9ab8496c5fb/Arrow/Replay.lean#L186) · [检查定义或辅助引理](https://github.com/shencebebetterme/lean-apache-arrow/blob/86683d43c5eb6344d6d3114156dee9ab8496c5fb/Arrow/Replay.lean#L139) · [`keyed-shuffled.json`](https://github.com/shencebebetterme/lean-apache-arrow/blob/86683d43c5eb6344d6d3114156dee9ab8496c5fb/examples/keyed-shuffled.json)

- **已核前提** (`ArrowKeyedCase.checkedTake`) 证书从两张表的缓冲区核对解码值和列长，要求每个 ID 都是非空整数，两边各无重复且集合相同。按键配对并恢复源表顺序后，核对索引为 3、2、0、1。
- **推论** (`ArrowKeyedCase.uniqueTake`) 配对给出能恢复源 ID 序列的合法排列。候选表的 ID 互异，因此任何恢复该序列的索引列表都必须逐项等于这个排列。
- **边界** 信任缓冲区采集和 ID 的稳定含义。唯一性针对逻辑 ID，值列中空值下的原始字节可以不同。

### nested

[`Arrow.Nested.sound`](https://github.com/shencebebetterme/lean-apache-arrow/blob/86683d43c5eb6344d6d3114156dee9ab8496c5fb/Arrow/Nested.lean#L132) · [检查定义或辅助引理](https://github.com/shencebebetterme/lean-apache-arrow/blob/86683d43c5eb6344d6d3114156dee9ab8496c5fb/Arrow/Nested.lean#L55) · [`nested-safe.json`](https://github.com/shencebebetterme/lean-apache-arrow/blob/86683d43c5eb6344d6d3114156dee9ab8496c5fb/examples/nested-safe.json)

- **已核前提** (`NestedReplay.checked`) 核对 PyArrow 快照的缓冲区和长度，再逐列检查 21 行的时间掩码、4 个选中行号、过滤后的列表以及 8 个展平子项的归属和写回值。
- **推论** (`NestedReplay.result`) 证明物理解码与逻辑解码一致，再把分别核对的标签和值按序配对，得到与源行参考计算相同的嵌套和展平序列。还刻画了每个子项与原始组、行和槽位的双向对应。
- **边界** 样例的列表列另行构造。信任缓冲区与标签采集、列表同 Parquet 时间戳的对齐，未验证 IPC 实现。

## lean-safetensors

[`SafeTensors.BF16.Summary.changes`](https://github.com/shencebebetterme/lean-safetensors/blob/db72acaf03d928368b5cb6b8701448b3f37b4b3a/SafeTensors/BF16Policies.lean#L113) · [检查定义或辅助引理](https://github.com/shencebebetterme/lean-safetensors/blob/db72acaf03d928368b5cb6b8701448b3f37b4b3a/SafeTensors/BF16Half.lean#L56) · [`qwen-int8.json`](https://github.com/shencebebetterme/lean-safetensors/blob/db72acaf03d928368b5cb6b8701448b3f37b4b3a/docs/qwen-int8.json) · [`qwen-rounding.json`](https://github.com/shencebebetterme/lean-safetensors/blob/db72acaf03d928368b5cb6b8701448b3f37b4b3a/docs/qwen-rounding.json)

- **已核前提** (`PublishedINT8.valid`) 证书核对 168 份 Qwen 汇总的尺度、半峰值处的舍入与精度，直接检查各差异数按公式应为零或给定的半峰值频数。
- **推论** (`PublishedINT8.changes`) 利用峰值与 127 互素及精度界，证明两种策略的字节仅在绝对值为峰值一半且舍入码不同处有差异。对权重列表归纳，把公式对应到三种策略相对 FP32 除法的字节差异数。
- **边界** 应用到整张矩阵仍须给出正确的半峰值频数，并保证每个 BF16 权重有限、不超过峰值且满足四种策略的精度要求。

### qwen

[`SafeTensors.BF16.Block.count`](https://github.com/shencebebetterme/lean-safetensors/blob/db72acaf03d928368b5cb6b8701448b3f37b4b3a/SafeTensors/BF16Block.lean#L119) · [检查定义或辅助引理](https://github.com/shencebebetterme/lean-safetensors/blob/db72acaf03d928368b5cb6b8701448b3f37b4b3a/SafeTensors/BF16Block.lean#L46) · [`qwen-int8-block.json`](https://github.com/shencebebetterme/lean-safetensors/blob/db72acaf03d928368b5cb6b8701448b3f37b4b3a/docs/qwen-int8-block.json)

- **已核前提** (`QwenBlock.validated`) 对 Qwen 第 21 层第 567 行的 896 个 BF16 权重，证书核对峰值、尺度、零点和逐项舍入精度，并直接检查 ONNX 的每个 I8 字节等于 FP32 除法模型的输出。
- **推论** (`QwenBlock.changes`) 用已验的 FP32 结果替换记录字节，再把差异计数归约到半峰值处的舍入。该行有 3 个半峰值，精确比例、FP64 除法、FP32 倒数乘法分别改变 3、0、3 个字节。
- **边界** 信任从权重文件和 ONNX 初始化器提取的对应字节。结论限这一行，未验证推理执行。

### qwen-wide

[`SafeTensors.BF16.Block.count`](https://github.com/shencebebetterme/lean-safetensors/blob/db72acaf03d928368b5cb6b8701448b3f37b4b3a/SafeTensors/BF16Block.lean#L119) · [检查定义或辅助引理](https://github.com/shencebebetterme/lean-safetensors/blob/db72acaf03d928368b5cb6b8701448b3f37b4b3a/SafeTensors/BF16Policies.lean#L36) · [`qwen-int8-block-wide.json`](https://github.com/shencebebetterme/lean-safetensors/blob/db72acaf03d928368b5cb6b8701448b3f37b4b3a/docs/qwen-int8-block-wide.json)

- **已核前提** (`QwenBlock.validated`) 第 0 层第 1486 行另取 896 个 BF16 权重和对应 ONNX I8 字节。证书逐项核对 FP32 除法结果及各策略精度，并验证峰值、尺度和零点。
- **推论** (`QwenBlock.changes`) 只有一个权重的绝对值为峰值一半。由半峰值判据，精确比例、FP64 除法和 FP32 倒数乘法分别改变 0、1、0 个字节，另直接核对索引 144 的字节由原值 64 变为 63。
- **边界** 信任该行与 ONNX 初始化器列的提取和对齐。FP64 结果来自对已存 FP32 尺度的建模计算，未实测部署端算子。

### ties

[`SafeTensors.Ties.sound`](https://github.com/shencebebetterme/lean-safetensors/blob/db72acaf03d928368b5cb6b8701448b3f37b4b3a/SafeTensors/Ties.lean#L345) · [检查定义或辅助引理](https://github.com/shencebebetterme/lean-safetensors/blob/db72acaf03d928368b5cb6b8701448b3f37b4b3a/SafeTensors/Ties.lean#L100) · [`tied.json`](https://github.com/shencebebetterme/lean-safetensors/blob/db72acaf03d928368b5cb6b8701448b3f37b4b3a/examples/ties/tied.json)

- **已核前提** (`TiedReplay.checked`) 核对完整的单键检查点，并按各自参数绑定分别复算两次 PyTorch 记录的线性损失、梯度和精确 SGD 步。还要求两个输出头的偏移相同、与嵌入层共享参数对象的关系一致。
- **推论** (`TiedReplay.result`) 同一文件和相同的读写计划给出相同初值，由此推出两次损失、梯度和更新值相等。对任意共同的确定性反向计算和逐元素更新规则，任意步数后的两个视图也一致。
- **边界** 信任对象和存储身份、优化器枚举及张量采集。精确算术仅建模同一存储上的两个视图，未覆盖一般浮点舍入或有状态优化器。

## lean-dlpack

[`DLPack.Handoff.same_reads`](https://github.com/shencebebetterme/lean-dlpack/blob/0ea83bacdbf1fd0cc48133157af08f76622c1d6e/DLPack/Handoff.lean#L104) · [检查定义或辅助引理](https://github.com/shencebebetterme/lean-dlpack/blob/0ea83bacdbf1fd0cc48133157af08f76622c1d6e/DLPack/Exchange.lean#L33) · [`transpose.json`](https://github.com/shencebebetterme/lean-dlpack/blob/0ea83bacdbf1fd0cc48133157af08f76622c1d6e/examples/numpy/transpose.json)

- **已核前提** (`Evidence.decision`) NumPy 对 72 字节数组做反向切片和转置。检查器核对胶囊头，并分两段检查源数组、胶囊和接收视图的类型、形状、边界与地址映射。
- **推论** (`Evidence.allReads`) 对非空同形视图，起点和长度大于 1 的各轴步长决定所有地址。合成两段映射后，每个合法坐标的对应字节都同址且在界，因而在任一共享快照上读值相同。
- **边界** 依赖宿主提供共同的分配基址、容量和准确的描述符。证明不涉及并发写入或对象存活期。

### lifetime

[`DLPack.Lifetime.sound`](https://github.com/shencebebetterme/lean-dlpack/blob/0ea83bacdbf1fd0cc48133157af08f76622c1d6e/DLPack/Lifetime.lean#L576) · [检查定义或辅助引理](https://github.com/shencebebetterme/lean-dlpack/blob/0ea83bacdbf1fd0cc48133157af08f76622c1d6e/DLPack/Lifetime.lean#L87) · [`numpy.json`](https://github.com/shencebebetterme/lean-dlpack/blob/0ea83bacdbf1fd0cc48133157af08f76622c1d6e/examples/lifetime/numpy.json)

- **已核前提** (`Observed.checked`) C 生产者与 NumPy 记录接收、未使用和拒收三种会话。扫描器逐事件检查句柄存活、别名与副本的存储标识、销毁和回调时机，并直接核对每次读取的值。
- **推论** (`Observed.conclusion`) 前缀和终态条件保证每次访问都在句柄有效期内，每个句柄恰好丢弃一次。每个会话恰有一次回调，所有借用都已结束，存活的独立副本仍可在回调后读取。
- **边界** 依赖完整串行记录、准确标识、整数组内容不变和同步清理。回调记录不能证明原生内存已释放。

## lean-mxfp4-convert

[`ModelConversion.accepted_bf16`](https://github.com/shencebebetterme/lean-mxfp4-convert/blob/adf09eec983af1bf45aac797054413572ec9c729/ModelConversion/Activation.lean#L49) · [检查定义或辅助引理](https://github.com/shencebebetterme/lean-mxfp4-convert/blob/adf09eec983af1bf45aac797054413572ec9c729/ModelConversion/Literal.lean#L78) · [`tiled.json`](https://github.com/shencebebetterme/lean-mxfp4-convert/blob/adf09eec983af1bf45aac797054413572ec9c729/examples/pair/tiled.json)

- **已核前提** (`CheckedPair.decision`) 对 GPT-OSS 节选的 66 行、每行 5 组权重，逐组比对目标位置的 16 字节载荷和缩放码，逐行核对偏置，并检查有限性和规定的填充。
- **推论** (`CheckedPair.outputs`) 由整组相等推出各字节相等，再用权重解码和零填充扩展点积。对通过有限性检查的任意 BF16 激活，有效行的精确仿射输出相同，填充行输出为零。
- **边界** 信任 Safetensors 字段提取，范围限于所选投影与指定布局，不涵盖 GPU 舍入或整模型等价。

### row-words

[`ModelConversion.accepted_bf16`](https://github.com/shencebebetterme/lean-mxfp4-convert/blob/adf09eec983af1bf45aac797054413572ec9c729/ModelConversion/Activation.lean#L49) · [检查定义或辅助引理](https://github.com/shencebebetterme/lean-mxfp4-convert/blob/adf09eec983af1bf45aac797054413572ec9c729/ModelConversion/Whole.lean#L117) · [`tiled.json`](https://github.com/shencebebetterme/lean-mxfp4-convert/blob/adf09eec983af1bf45aac797054413572ec9c729/examples/pair/tiled.json)

- **已核前提** (`CheckedPair.decision`) 同一对 GPT-OSS 节选文件改用行表编码。检查器遍历 128 个目标行，比对整行 FP4 数据、偏置和分块布局中每四个缩放码组成的字，并核对有限性与填充。
- **推论** (`CheckedPair.outputs`) 按位拆解行和缩放字，证明每个有效及填充字节都满足布局要求。由此对任意有限 BF16 激活推出有效行精确仿射输出不变，填充行输出为零。
- **边界** 两种编码共用一份样本，依赖文件字段提取和约定的分块布局。精确算术结论不覆盖硬件累加舍入。

### mxfp4-shards

[`ModelConversion.Deploy.sound`](https://github.com/shencebebetterme/lean-mxfp4-convert/blob/adf09eec983af1bf45aac797054413572ec9c729/ModelConversion/Deploy.lean#L304) · [检查定义或辅助引理](https://github.com/shencebebetterme/lean-mxfp4-convert/blob/adf09eec983af1bf45aac797054413572ec9c729/ModelConversion/Deploy.lean#L168) · [`split.json`](https://github.com/shencebebetterme/lean-mxfp4-convert/blob/adf09eec983af1bf45aac797054413572ec9c729/examples/shards/split.json)

- **已核前提** (`ShardReplay.checked`) 对宽度为 21、53、22 的三个分片，核对总宽度、转置 BF16 权重的有限性、值与零符号，以及仅首片携带偏置的要求。另重放全一向量和列索引 21 的基向量对应的 Gloo 记录。
- **推论** (`ShardReplay.result`) 仅用矩阵检查即可证明各列按序恰好覆盖一次。按分片归纳合并点积且偏置只计一次，故任意整数输入和偏置倍率下逐行等于源投影，无需从两个探针外推。
- **边界** 信任文件提取、进程序号与实际输入切片的对应关系。等式使用精确整数求和，不保证浮点归约的舍入行为。

## lean-stablehlo

[`StableHLO.Profile.Request.same_reads`](https://github.com/shencebebetterme/lean-stablehlo/blob/879be2a438140af91371bb5771abf6762b520ca3/StableHLO/Profile.lean#L189) · [检查定义或辅助引理](https://github.com/shencebebetterme/lean-stablehlo/blob/879be2a438140af91371bb5771abf6762b520ca3/StableHLO/Profile.lean#L49) · [`aligned.json`](https://github.com/shencebebetterme/lean-stablehlo/blob/879be2a438140af91371bb5771abf6762b520ca3/examples/profile/aligned.json)

- **已核前提** (`checked`) 离线 JSON 给出导出约束及部署范围。对最小形状、下一档宽度和最大形状检查批量与分块范围、整除、偏置广播、前缀切片边界，并直接要求源和目标布局相同。
- **推论** (`reads`) 由前两档宽度可整除推出步长可整除，再用单调性覆盖全部 12 种形状。展开批量步长和偏置取模，证明直接索引与重塑后索引在每个输出位置读取相同且不越界的数据和偏置地址。
- **边界** 本证书未绑定 MLIR 文件。信任给定约束准确且部署遵守等差形状范围，未验证代码生成。

### window

[`StableHLO.Window.sound`](https://github.com/shencebebetterme/lean-stablehlo/blob/879be2a438140af91371bb5771abf6762b520ca3/StableHLO/Window.lean#L553) · [检查定义或辅助引理](https://github.com/shencebebetterme/lean-stablehlo/blob/879be2a438140af91371bb5771abf6762b520ca3/StableHLO/Window.lean#L525) · [`wrapped.json`](https://github.com/shencebebetterme/lean-stablehlo/blob/879be2a438140af91371bb5771abf6762b520ca3/examples/window/wrapped.json)

- **已核前提** (`WindowReplay.checked`) 核对固定二维尺寸、采样起点与四个轴向区间的负索引处理条件。对 JAX CPU 的原图和转置图，分别按各自模型复算更新后缓存和切片的实际值及来源编号。
- **推论** (`WindowReplay.result`) 按区间证明负索引修正与截断得到相同起点，再消去成对转置，推出所有允许起点和任意数据下两个输出都相同。来源编号的单射性把每个实测值唯一对应到界内的原矩阵或补丁坐标。
- **边界** 限一次二维写入后读取。信任图与模板的对应、CPU 采集及部署区间的执行，未覆盖存储别名和机器码。

## lean-microscaling

[`MX.GGML.Capture.accepted`](https://github.com/shencebebetterme/lean-microscaling/blob/46ee5cfedfd9a4a2ea1918b77f537d89937bbdb2/Microscaling/GGML/Replay.lean#L175) · [检查定义或辅助引理](https://github.com/shencebebetterme/lean-microscaling/blob/46ee5cfedfd9a4a2ea1918b77f537d89937bbdb2/Microscaling/GGML/Audit.lean#L26) · [`ggml-cpu.json`](https://github.com/shencebebetterme/lean-microscaling/blob/46ee5cfedfd9a4a2ea1918b77f537d89937bbdb2/examples/ggml-cpu.json)

- **已核前提** (`GGMLReplay.verdict`) GGML CPU 记录含 6 对 MXFP4 和 Q8_0 块，共 192 个位置。核对长度、字节范围和有限缩放值，按乘加分开舍入的规则逐块重算并直接比对每个 FP32 累加字。
- **推论** (`GGMLReplay.evidence`) 解码再编码保留全部输入字节和观测字。由逐步舍入误差界归纳推出每个非空前缀的累加值有限，与量化操作数精确点积的误差不超过对应上界。
- **边界** 依赖采集完整且声明的计算顺序属实。界限不含输入量化误差，也不覆盖改序的 SIMD 归约。

### narrow

[`MX.Narrow.Record.sound`](https://github.com/shencebebetterme/lean-microscaling/blob/46ee5cfedfd9a4a2ea1918b77f537d89937bbdb2/Microscaling/Narrow/Dot.lean#L143) · [检查定义或辅助引理](https://github.com/shencebebetterme/lean-microscaling/blob/46ee5cfedfd9a4a2ea1918b77f537d89937bbdb2/Microscaling/Narrow/Dot.lean#L75) · [`narrow-above.json`](https://github.com/shencebebetterme/lean-microscaling/blob/46ee5cfedfd9a4a2ea1918b77f537d89937bbdb2/examples/narrow-above.json)

- **已核前提** (`NarrowReplay.checked`) NumPy 的三块 MXFP4 记录须逐块给出精确 FP32 点积。检查器核对 FP32 总和与 FP16 转换，还将转换结果和较宽精度运行的对照字分别与精确总和做中点比较。
- **推论** (`NarrowReplay.result`) 单独检查直接舍入后，由中点判据和舍入唯一性推出两个 FP16 字相同，且在全部有限候选中误差最小、平局取偶。精确的 14 位整数乘加允许重排块内通道和块的顺序。
- **边界** 信任记录与运行的对应关系。置换结论要求精确缩放和块间求和，不涵盖任意浮点重排或未记录的中间步骤。

## lean-quantization

[`Quantization.Measured.Trace.word_at`](https://github.com/shencebebetterme/lean-quantization/blob/1cc0b4125c2c6ecf3dc7b3b4fd906bbc06b36687/Quantization/MeasuredTrace.lean#L101) · [检查定义或辅助引理](https://github.com/shencebebetterme/lean-quantization/blob/1cc0b4125c2c6ecf3dc7b3b4fd906bbc06b36687/Quantization/MeasuredTrace.lean#L90) · [`fit.json`](https://github.com/shencebebetterme/lean-quantization/blob/1cc0b4125c2c6ecf3dc7b3b4fd906bbc06b36687/examples/measured/fit.json)

- **已核前提** (`MeasuredReplay.checked`) 取 ONNX 参考执行器的前 256 个输出建表。按正反顺序核对全部 512 个 INT8 输入及参考执行、两种优化设置的 ONNX Runtime 和 TOSA 输出，逐码检查所选移位下的乘数区间。
- **推论** (`MeasuredReplay.deployment`) 各后端记录相等是直接检查项。由区间约束和 64 位乘加移位的精确性，推出每个记录位置都等于模型缩放并裁剪后的有符号字节。
- **边界** 信任单条 DQ→Q 边的提取与采集。实测表未从浮点语义推导，本例中按精确尺度比计算的结果在 −80 和 80 处与表不同。

### qdq-axis

[`Quantization.QAxis.Trace.sound`](https://github.com/shencebebetterme/lean-quantization/blob/1cc0b4125c2c6ecf3dc7b3b4fd906bbc06b36687/Quantization/QAxis.lean#L194) · [检查定义或辅助引理](https://github.com/shencebebetterme/lean-quantization/blob/1cc0b4125c2c6ecf3dc7b3b4fd906bbc06b36687/Quantization/QAxis.lean#L41) · [`nchw.json`](https://github.com/shencebebetterme/lean-quantization/blob/1cc0b4125c2c6ecf3dc7b3b4fd906bbc06b36687/examples/axis/nchw.json)

- **已核前提** (`AxisReplay.checked`) 核对转置排列将目标轴 −1 映回源轴 1，逐通道步长和零点须按序相同。校准与探测两次输入中，两侧 ONNX 参考和运行时的量化码及反量化值各自对照本侧模型。
- **推论** (`AxisReplay.result`) 由多维下标的分解与重组证明地址一一对应、通道相同且参数访问不越界。代入相同通道参数，推出对任意 1/16 网格输入，转置前后执行 QDQ 都得到相同的码和值。
- **边界** 信任图解析和运行时采集。限静态秩 2–6、最多 64 个元素和指定二次幂尺度，未覆盖其他舍入规则。

## lean-quant-audit

[`DeploymentAudit.Capture.agrees`](https://github.com/shencebebetterme/lean-quant-audit/blob/0857e2793bfcd5b00670848fe207c81b99656b3c/DeploymentAudit/Capture.lean#L58) · [检查定义或辅助引理](https://github.com/shencebebetterme/lean-quant-audit/blob/0857e2793bfcd5b00670848fe207c81b99656b3c/DeploymentAudit/Capture.lean#L32) · [`fanout.json`](https://github.com/shencebebetterme/lean-quant-audit/blob/0857e2793bfcd5b00670848fe207c81b99656b3c/examples/fanout.json) · [`fanout.repaired.json`](https://github.com/shencebebetterme/lean-quant-audit/blob/0857e2793bfcd5b00670848fe207c81b99656b3c/examples/fanout.repaired.json) · [`rows.json`](https://github.com/shencebebetterme/lean-quant-audit/blob/0857e2793bfcd5b00670848fe207c81b99656b3c/examples/rows.json) · [`cpu.json`](https://github.com/shencebebetterme/lean-quant-audit/blob/0857e2793bfcd5b00670848fe207c81b99656b3c/examples/cpu.json)

- **已核前提** (`ProjectionEvidence.sampled`) 核对原矩阵与规范修复的接口、拆分权重、Gather 索引和残差代价。将修复图在 ONNX Runtime CPU 上四行输入的 12 个实测值逐个与原矩阵的精确点积比较。
- **推论** (`ProjectionEvidence.observations`) 由两路的数值界和 Gather 对应关系，证明对任意合法 U8 行，两路各自任意重排配对元素后，32 位结果相加仍等于原点积。因此每个实测值都与所有允许的打包方式一致。
- **边界** 信任图到矩阵和索引的提取及 CPU 采集。对其他输入的保证限于两路算术模型。

### vnni

[`DeploymentAudit.VNNI.sound`](https://github.com/shencebebetterme/lean-quant-audit/blob/0857e2793bfcd5b00670848fe207c81b99656b3c/DeploymentAudit/VNNI.lean#L122) · [检查定义或辅助引理](https://github.com/shencebebetterme/lean-quant-audit/blob/0857e2793bfcd5b00670848fe207c81b99656b3c/DeploymentAudit/VNNI.lean#L55) · [`vnni.json`](https://github.com/shencebebetterme/lean-quant-audit/blob/0857e2793bfcd5b00670848fe207c81b99656b3c/examples/vnni.json)

- **已核前提** (`VNNIReplay.checked`) 检查 U8 行和 S8 列按同一排列打包，各用自身零点从 37 项补到 48 项，交叉项计数须为 48。由物理字节重算并核对 C 内核每块的两组寄存器、合并和标量结果，以及独立的 ONNX Runtime CPU 输出。
- **推论** (`VNNIReplay.result`) 逐块归纳得到每个前缀和每条寄存器通道的模 2³² 点积。利用共同排列、补位抵消和有符号范围界，推出两个实测输出等于中心化点积，且模型对同样打包的任意等长 U8 行都成立。
- **边界** 命令行限一行一列，长度 1–128。信任寄存器与标量采集和解码，未验证编译器或处理器实现。

## lean-moe-routing

[`Moe.EP.Trace.restored_exact`](https://github.com/shencebebetterme/lean-moe-routing/blob/08b989a71a9d4b2bfc41b4283ff851e002dcd9f9/Moe/Parallel.lean#L296) · [检查定义或辅助引理](https://github.com/shencebebetterme/lean-moe-routing/blob/08b989a71a9d4b2bfc41b4283ff851e002dcd9f9/Moe/Parallel.lean#L119) · [`ep.json`](https://github.com/shencebebetterme/lean-moe-routing/blob/08b989a71a9d4b2bfc41b4283ff851e002dcd9f9/examples/ep.json) · [`ep-transport.json`](https://github.com/shencebebetterme/lean-moe-routing/blob/08b989a71a9d4b2bfc41b4283ff851e002dcd9f9/examples/ep-transport.json)

- **已核前提** (`Captured.verdict`) 按分数重算前 k 个专家，核对含填充的槽位、门权和两次交换的分块与内容。逆索引从发送编号和返回值中选出的配对须匹配恢复序列的编号和值。
- **推论** (`Captured.restored`) 按来源和目标分桶，证明传输中的编号与响应对构成全部任务及其查表值的一个排列。每个编号唯一确定原任务，因此恢复值逐项等于按原任务顺序查表的结果。
- **边界** 信任分数、门权、稠密响应表及两次通信记录的对应关系。该路径未验证专家内部计算、机器整数溢出或网络实现。

### workers

[`Moe.Workers.Trace.sound`](https://github.com/shencebebetterme/lean-moe-routing/blob/08b989a71a9d4b2bfc41b4283ff851e002dcd9f9/Moe/Workers.lean#L494) · [检查定义或辅助引理](https://github.com/shencebebetterme/lean-moe-routing/blob/08b989a71a9d4b2bfc41b4283ff851e002dcd9f9/Moe/Workers.lean#L114) · [`workers.json`](https://github.com/shencebebetterme/lean-moe-routing/blob/08b989a71a9d4b2bfc41b4283ff851e002dcd9f9/examples/workers.json)

- **已核前提** (`WorkerReplay.checked`) 核对通信计数、分发特征、局部专家参数、每个有效槽的 ReLU 和标量投影。带编号的回复须守恒，并核对逆索引、门权及用实测恢复值合并的结果。
- **推论** (`WorkerReplay.result`) 用商和余数将局部专家行对应到全局专家，按接收偏移追踪计算。有效计算与单机任务一一对应，逆索引覆盖每个回包恰好一次，逐任务响应及每个词元的加权和都与单机结果相同。
- **边界** 信任源特征、全局模型参数、给定分数、门权和采集。使用整数运算，未验证路由分数生成、浮点计算或网络活性。

## lean-wallet-calls

[`Wallet.Evm.Capture.evidence`](https://github.com/shencebebetterme/lean-wallet-calls/blob/c3071bcc39471a8faed146315b0601436099ef97/Wallet/Evidence.lean#L62) · [检查定义或辅助引理](https://github.com/shencebebetterme/lean-wallet-calls/blob/c3071bcc39471a8faed146315b0601436099ef97/Wallet/Evm.lean#L133) · [`atomic.json`](https://github.com/shencebebetterme/lean-wallet-calls/blob/c3071bcc39471a8faed146315b0601436099ef97/examples/evm/atomic.json)

- **已核前提** (`accepted`) 对 Anvil 原子批次，直接核对钱包记录、区块内顺序、Multicall 编码、调用帧输入和收据日志。末次状态须对应交易结果，从帧和收据生成的调用记录须与钱包记录一致。
- **推论** (`certified`) 按调用位置标记帧日志，证明每条收据日志归属于输入相符的已提交调用，且确认等价于全部交易成功。证书另算出三次调用均提交，四条日志依次归属 0、0、1、1。
- **边界** 信任本地交易、合约身份和追踪帧的完整性及其日志语义。证明限于该执行模式，未验证 EVM 字节码、实际状态变化或链上最终性。

### wallet

[`Wallet.Recording.evidence`](https://github.com/shencebebetterme/lean-wallet-calls/blob/c3071bcc39471a8faed146315b0601436099ef97/Wallet/Recording.lean#L146) · [检查定义或辅助引理](https://github.com/shencebebetterme/lean-wallet-calls/blob/c3071bcc39471a8faed146315b0601436099ef97/Wallet/Receipts.lean#L135) · [`atomic.json`](https://github.com/shencebebetterme/lean-wallet-calls/blob/c3071bcc39471a8faed146315b0601436099ef97/examples/sdk/atomic.json)

- **已核前提** (`accepted`) 用 EIP-5792 轮询记录与主机提供的收录明细核对批次标识、链、能力和收据前缀。确认状态直接要求调用编号完整有序且收据全部成功，终态后的报告必须相同。
- **推论** (`certified`) 从同一收据列表的前缀与长度关系推出后续轮询保留已有收据。再由调用编号无重复证明每个已确认调用唯一对应一条成功记录，本例三个调用映射到同一交易是另算的结果。
- **边界** 信任主机对交易内部调用和日志的归属，并假设轮询期间无重组。这里没有执行帧，无法单凭收据发现未发日志的调用被替换。

### viem-allowed

[`Wallet.Evm.FallbackRun.evidence`](https://github.com/shencebebetterme/lean-wallet-calls/blob/c3071bcc39471a8faed146315b0601436099ef97/Wallet/Retry.lean#L71) · [检查定义或辅助引理](https://github.com/shencebebetterme/lean-wallet-calls/blob/c3071bcc39471a8faed146315b0601436099ef97/Wallet/Viem.lean#L60) · [`method-not-found.json`](https://github.com/shencebebetterme/lean-wallet-calls/blob/c3071bcc39471a8faed146315b0601436099ef97/examples/viem/method-not-found.json)

- **已核前提** (`executed`) 对照实验只把首次钱包响应替换为 -32601，Viem 随后向 Anvil 串行提交。执行检查要求显式启用回退、非原子请求，并逐项核对发送计划、交易哈希、调用帧、收据和 SDK 报告。
- **推论** (`certified`) 逐项匹配请求和已打包交易，推导成功收据对应的提交位置，并对两种错误分别判定策略。本例允许回退，状态 600 表示成败并存，位置 0 和 2 成功，原生批次未获确认。
- **边界** 仅涵盖约定的两种错误响应及完整的串行提交。信任本地合约、追踪记录和稳定链，未证明其他 SDK 版本或其他错误下的重试安全性。

### viem-blocked

[`Wallet.Evm.FallbackRun.evidence`](https://github.com/shencebebetterme/lean-wallet-calls/blob/c3071bcc39471a8faed146315b0601436099ef97/Wallet/Retry.lean#L71) · [检查定义或辅助引理](https://github.com/shencebebetterme/lean-wallet-calls/blob/c3071bcc39471a8faed146315b0601436099ef97/Wallet/Viem.lean#L153) · [`anvil.json`](https://github.com/shencebebetterme/lean-wallet-calls/blob/c3071bcc39471a8faed146315b0601436099ef97/examples/viem/anvil.json)

- **已核前提** (`executed`) Anvil 直接返回 -32602 后，Viem 仍发出了串行交易。证书核对非原子请求、回退授权、发送顺序、哈希、调用帧、收据和 SDK 报告，前提只要求执行记录相符。
- **推论** (`certified`) 参数错误不满足方法不可用条件，由此推出策略拒绝。独立的逐项收据对应关系仍能证明位置 0 和 2 提交、位置 1 回滚，状态 600 与成败并存一致，原生批次未获确认。
- **边界** 拒绝是对已记录重试的策略判定，不能阻止或撤销交易。结论限于两种约定错误和完整的本地串行执行，信任合约、追踪记录及稳定链。

### wallet-delivery

[`Wallet.Delivery.sound`](https://github.com/shencebebetterme/lean-wallet-calls/blob/c3071bcc39471a8faed146315b0601436099ef97/Wallet/DeliveryProof.lean#L277) · [检查定义或辅助引理](https://github.com/shencebebetterme/lean-wallet-calls/blob/c3071bcc39471a8faed146315b0601436099ef97/Wallet/Delivery.lean#L193) · [`reincluded.json`](https://github.com/shencebebetterme/lean-wallet-calls/blob/c3071bcc39471a8faed146315b0601436099ef97/examples/delivery/reincluded.json)

- **已核前提** (`DeliveryReplay.checked`) 直接核对 Anvil 两条分支的交易位置、nonce、请求输入、成功收据和逐块计数变化。回滚观测须等于共同锚点，Viem 刷新记录须与交易配对相符，旧、新收据均须达到确认门槛。
- **推论** (`DeliveryReplay.result`) 按请求位置绑定刷新结果，推导延迟收录导致的缓存深度偏差。由逐块归纳和旧操作的可逆性证明恢复后每个新区块前缀的状态与重放相符，并得出最终 nonce、总额和分项计数。
- **边界** 信任调用方选定的分支、完整的 RPC 观测和合约身份。模型限定单一发送方、确定性零费率交易和无溢出的计数器，未证明最终性或真实支付。

## lean-erc7683

[`Intents.checked_prefixes`](https://github.com/shencebebetterme/lean-erc7683/blob/f7f2d0ba7ae826062a64639b9a6acc5629692547/Intents/Evidence.lean#L34) · [检查定义或辅助引理](https://github.com/shencebebetterme/lean-erc7683/blob/f7f2d0ba7ae826062a64639b9a6acc5629692547/Intents/Check.lean#L29) · [`filled.json`](https://github.com/shencebebetterme/lean-erc7683/blob/f7f2d0ba7ae826062a64639b9a6acc5629692547/examples/filled.json)

- **已核前提** (`ConcreteIntent.accepted`) 对本地 EVM 的单笔订单，按约定 ABI 重编码并比对解析请求、响应和假设确认记录。检查器还要求事件按交付、付款和退款规则从已注资状态走到结清。
- **推论** (`ConcreteIntent.every_prefix`) 拆分结清的执行，用逐步守恒和阶段计数证明每个前缀的锁定额、付款和退款之和等于资金上限。交付、付款和退款各至多一次，交付量等于成交次数乘订单数量。
- **边界** 信任解码、资金、时间、授权额度及跨链事件。核对假设确认记录无法验证这些外部事实，证明只覆盖选定的结算规则。

### intent-batch

[`Intents.Batch.sound`](https://github.com/shencebebetterme/lean-erc7683/blob/f7f2d0ba7ae826062a64639b9a6acc5629692547/Intents/Batch.lean#L646) · [检查定义或辅助引理](https://github.com/shencebebetterme/lean-erc7683/blob/f7f2d0ba7ae826062a64639b9a6acc5629692547/Intents/Batch.lean#L191) · [`interleaved.json`](https://github.com/shencebebetterme/lean-erc7683/blob/f7f2d0ba7ae826062a64639b9a6acc5629692547/examples/batch/interleaved.json)

- **已核前提** (`BatchReplay.checked`) 本地 EVM 记录须按源链、资金池和订单号唯一标识订单，并满足预注资、同链顺序和逐单结清。付款须引用同单的先前交付，禁止向登记池转入，付款或退款后的余额加累计支出须等于初始资金。
- **推论** (`BatchReplay.result`) 从每单恰好交付和付款一次及同链位置唯一，推出所有交付凭据恰被引用一次。把单笔守恒按池汇总到任意前缀，再与转账和余额读数对照，证明观测余额等于未结资金。
- **边界** 信任记录完整、实验中的调用序号与日志配对准确、余额真实且代币足额转账。池隔离是本模型的规则，无法跨独立窗口排除重复领取。

## lean-agent-payments

[`Payments.Checkout.report_safe`](https://github.com/shencebebetterme/lean-agent-payments/blob/d0be7ae8690969621a36015470974f78eb755cb9/Payments/CheckoutEvidence.lean#L196) · [检查定义或辅助引理](https://github.com/shencebebetterme/lean-agent-payments/blob/d0be7ae8690969621a36015470974f78eb755cb9/Payments/CheckoutSafety.lean#L69) · [`checkout.json`](https://github.com/shencebebetterme/lean-agent-payments/blob/d0be7ae8690969621a36015470974f78eb755cb9/examples/checkout.json) · [`checkout.sdk.json`](https://github.com/shencebebetterme/lean-agent-payments/blob/d0be7ae8690969621a36015470974f78eb755cb9/examples/checkout.sdk.json)

- **已核前提** (`ConcreteCheckout.agrees`) agrees 核对策略和提交序列重放所得的完整报告，包括 AP2 判定、x402 SDK 结果及实际访问的 HTTP 请求与响应。另验期初支出和次数均在限额内。
- **推论** (`ConcreteCheckout.accounted`) 对提交序列归纳，证明每步用量不超限、使用次数按预留笔数增加，且许可中的网络与交易号组合不重复。每笔许可还须有报价绑定、授权和金额相符的结算响应支撑。
- **边界** 限单个主体按一份策略串行处理，预留更新须原子且持久。信任报价、主机记录和模拟服务响应，未证明真实清算或交付。

### settlement-retry

[`Payments.Settlement.sound`](https://github.com/shencebebetterme/lean-agent-payments/blob/d0be7ae8690969621a36015470974f78eb755cb9/Payments/SettlementSafety.lean#L320) · [检查定义或辅助引理](https://github.com/shencebebetterme/lean-agent-payments/blob/d0be7ae8690969621a36015470974f78eb755cb9/Payments/Settlement.lean#L110) · [`settlement-retry.json`](https://github.com/shencebebetterme/lean-agent-payments/blob/d0be7ae8690969621a36015470974f78eb755cb9/examples/settlement-retry.json)

- **已核前提** (`SettlementReplay.checked`) 检查期初额度和次数，按请求下标与退出码从模型状态预测下一步，逐次核对九份 SQLite 快照中的用量、预留、扣款和回执。
- **推论** (`SettlementReplay.insured`) 归纳证明扣款均有授权预留，且早先账目持续保留，因此跨快照的付款键或业务请求号相同就能确定同一笔扣款。已用金额可分为期初支出、已确认扣款、待确认扣款和未扣款预留。
- **边界** 模型规定服务方对同一账单幂等扣款。信任单主体的完整串行记录、退出码、报价和外部验证，不覆盖不可见写入、真实清算或最终恢复。

## lean-erc-vaults

[`Vault.Accrual.Abi.treasury_balance`](https://github.com/shencebebetterme/lean-erc-vaults/blob/7e46af4df9fb794a7af451ad9e8e66d4a4c6c432/Vault/Accrual/Abi.lean#L96) · [检查定义或辅助引理](https://github.com/shencebebetterme/lean-erc-vaults/blob/7e46af4df9fb794a7af451ad9e8e66d4a4c6c432/Vault/Accrual/Abi.lean#L71) · [`accrual.json`](https://github.com/shencebebetterme/lean-erc-vaults/blob/7e46af4df9fb794a7af451ad9e8e66d4a4c6c432/examples/accrual.json) · [`accrual.evm.json`](https://github.com/shencebebetterme/lean-erc-vaults/blob/7e46af4df9fb794a7af451ad9e8e66d4a4c6c432/examples/accrual.evm.json)

- **已核前提** (`ConcreteVault.Accrual.recorded`) 本地 EVM 的八个检查点中，recorded 的右项核对调用、返回或回滚及有序日志，agrees 另核对余额等读数。存款等式未用于这一步对账。
- **推论** (`ConcreteVault.Accrual.reconciled`) 逐步证明从金库转给费用收款人的底层代币金额等于两项费用的增量，再对检查点归纳。样例的管理费 806 加业绩费 214，与末次实测余额 1020 相符。
- **边界** 信任部署身份、ABI 解析、读数、时钟和损失输入，假定存款后份额供应固定且无外部转账。收费策略由本地合约设定，ERC-4626 提供接口。

### custody

[`Vault.Custody.every_prefix`](https://github.com/shencebebetterme/lean-erc-vaults/blob/7e46af4df9fb794a7af451ad9e8e66d4a4c6c432/Vault/Custody/History.lean#L120) · [检查定义或辅助引理](https://github.com/shencebebetterme/lean-erc-vaults/blob/7e46af4df9fb794a7af451ad9e8e66d4a4c6c432/Vault/Custody/Abi.lean#L109) · [`custody.evm.json`](https://github.com/shencebebetterme/lean-erc-vaults/blob/7e46af4df9fb794a7af451ad9e8e66d4a4c6c432/examples/custody.evm.json)

- **已核前提** (`ConcreteVault.Custody.checked`) 先比对初始读数，再从模型状态重放 21 步。每步核验动作范围、调用与返回或回滚、日志和事后读数，结算回调的成交与取消量之和不得超过待处理量。
- **推论** (`ConcreteVault.Custody.result`) 证明逐步汇总实际转账及结算日志与账本更新一致，再归纳到包含初态的任意前缀。两种代币各自守恒，退款不超过取消量，支付份额不超过成交资产的两倍。
- **边界** 信任本地部署、授权回调和完整读数。限单存入者、请求号零、预存份额及每资产两份额的固定兑换率，未证明合约字节码正确。

## lean-eth-requests

[`Prague.Electra.payload_sound`](https://github.com/shencebebetterme/lean-eth-requests/blob/55da2831869fc86c88d838c9ef527ea38a32caf7/Prague/Evidence.lean#L33) · [检查定义或辅助引理](https://github.com/shencebebetterme/lean-eth-requests/blob/55da2831869fc86c88d838c9ef527ea38a32caf7/Prague/Diagnostics.lean#L95) · [`evm-electra.json`](https://github.com/shencebebetterme/lean-eth-requests/blob/55da2831869fc86c88d838c9ef527ea38a32caf7/examples/evm-electra.json)

- **已核前提** (`accepted`) diagnose 检查各请求组的数据非空、类型标签严格递增，再按 Electra 核对记录宽度与数量上限。样例三组含标签分别为 193、77、117 字节。
- **推论** (`certified`) 由定长解码和组装互逆推出符合上限的载荷唯一，重新编码能逐字节还原输入。标签不重复，构造承诺时过滤空组不改变序列。
- **边界** 信任 JSON 和十六进制到字节的转换。承诺等式中的摘要函数是抽象参数，未核对实际区块头或区块有效性。

### encode

[`Prague.Electra.Production.encode_sound`](https://github.com/shencebebetterme/lean-eth-requests/blob/55da2831869fc86c88d838c9ef527ea38a32caf7/Prague/Production.lean#L17) · [检查定义或辅助引理](https://github.com/shencebebetterme/lean-eth-requests/blob/55da2831869fc86c88d838c9ef527ea38a32caf7/Prague/Electra.lean#L204) · [`evm-encode.json`](https://github.com/shencebebetterme/lean-eth-requests/blob/55da2831869fc86c88d838c9ef527ea38a32caf7/examples/evm-encode.json) · [`evm-encode.observed.json`](https://github.com/shencebebetterme/lean-eth-requests/blob/55da2831869fc86c88d838c9ef527ea38a32caf7/examples/evm-encode.observed.json)

- **已核前提** (`accepted`) 输入为一笔存款、一笔提款和两笔合并请求。encode 先检查三类数量上限，证书直接核对编码结果与 Lodestar 记录的字节相等。
- **推论** (`certified`) 由解码成功的充要条件推出实测字节能还原给定载荷，再由唯一性排除其他符合上限的载荷。输出字节相等本身已经在前提中核对。
- **边界** Lodestar 先解码同一批 EVM 与 EELS 字节，再重新编码并与原字节比对。该往返提供独立于 Lean 的对照，输入和输出共享采集来源。

### produce

[`Prague.Electra.Production.produce_sound`](https://github.com/shencebebetterme/lean-eth-requests/blob/55da2831869fc86c88d838c9ef527ea38a32caf7/Prague/Production.lean#L93) · [检查定义或辅助引理](https://github.com/shencebebetterme/lean-eth-requests/blob/55da2831869fc86c88d838c9ef527ea38a32caf7/Prague/Production.lean#L49) · [`evm-produce.json`](https://github.com/shencebebetterme/lean-eth-requests/blob/55da2831869fc86c88d838c9ef527ea38a32caf7/examples/evm-produce.json) · [`evm-produce.observed.json`](https://github.com/shencebebetterme/lean-eth-requests/blob/55da2831869fc86c88d838c9ef527ea38a32caf7/examples/evm-produce.observed.json)

- **已核前提** (`accepted`) 按地址和首个主题筛选存款日志，解码全部已准入的提款与合并调用。produce 的输出须与 EELS 提取的存款、EVM 系统调用返回及实测队尾一致。
- **推论** (`certified`) 由逐项解析和列表切分推出存款顺序、两类出队数量及队尾可解码性。已输出前缀和剩余队列按原序还原全部准入请求，样例三笔合并发出两笔、留下一笔。
- **边界** 信任回执与日志的完整顺序、调用者和准入结果。这里从已准入请求开始，不核验付费是否足以入队。

### queues

[`Prague.Electra.Production.queues_sound`](https://github.com/shencebebetterme/lean-eth-requests/blob/55da2831869fc86c88d838c9ef527ea38a32caf7/Prague/Production.lean#L297) · [检查定义或辅助引理](https://github.com/shencebebetterme/lean-eth-requests/blob/55da2831869fc86c88d838c9ef527ea38a32caf7/Prague/Production.lean#L161) · [`evm-queues.json`](https://github.com/shencebebetterme/lean-eth-requests/blob/55da2831869fc86c88d838c9ef527ea38a32caf7/examples/evm-queues.json) · [`evm-queues.observed.json`](https://github.com/shencebebetterme/lean-eth-requests/blob/55da2831869fc86c88d838c9ef527ea38a32caf7/examples/evm-queues.observed.json)

- **已核前提** (`accepted`) 从两条空队列和给定初始超额量重放三个区块。检查用户调用的发送方不是系统地址、金额在范围内且超额量不超过 2048，并比对逐块报告与最终队列。
- **推论** (`certified`) 用整数费用递推的终止性质核对报价与准入条件，再按区块归纳，证明各队列解码后的出队序列接上末尾余项，恰好按顺序还原全部准入项，包括重复项。
- **边界** 假定调用与日志记录完整有序，每条队列每块结束时执行一次系统调用。未证明 EVM 存储真实性、账户余额或 gas 行为。

### request-fork

[`Prague.Electra.Fork.sound`](https://github.com/shencebebetterme/lean-eth-requests/blob/55da2831869fc86c88d838c9ef527ea38a32caf7/Prague/Fork.lean#L357) · [检查定义或辅助引理](https://github.com/shencebebetterme/lean-eth-requests/blob/55da2831869fc86c88d838c9ef527ea38a32caf7/Prague/Fork.lean#L134) · [`fork.json`](https://github.com/shencebebetterme/lean-eth-requests/blob/55da2831869fc86c88d838c9ef527ea38a32caf7/examples/fork.json)

- **已核前提** (`ForkReplay.checked`) 从空队列出发，按区块标签和入队日志顺序确定来源。检查两段分支非空、标签唯一，逐块核对父块、返回项、指针、存量及来源，并直接比对恢复快照和共同前缀末态。
- **推论** (`ForkReplay.result`) 由单步队列切分归纳出两条历史的任意前缀均与重建一致，已发出项接上存量恰好按入队顺序覆盖每个来源一次。分支标签互斥，故替换后的规范历史不含废弃块来源。
- **边界** 信任分支选择、区块标识、完整有序的入队日志和存储快照，假定每块末尾一次系统调用。样例使用本地标识，未证明链上共识。

## lean-crypto-tactics

[`CryptoAutomation.Shuffle.check_iff`](https://github.com/shencebebetterme/lean-crypto-tactics/blob/62fcb78a0751371bc6312fa494864990cc8db1a9/CryptoAutomation/Shuffle.lean#L22) · [检查定义或辅助引理](https://github.com/shencebebetterme/lean-crypto-tactics/blob/62fcb78a0751371bc6312fa494864990cc8db1a9/CryptoAutomation/Shuffle.lean#L15) · [`halves.ll`](https://github.com/shencebebetterme/lean-crypto-tactics/blob/62fcb78a0751371bc6312fa494864990cc8db1a9/examples/shuffle/halves.ll)

- **已核前提** (`Recorded.verdict`) 脚本从 Clang 输出的单条 shufflevector 提取掩码。Lean 检查它恰有 16 项，且第 i 项等于 i 与 8 的按位异或。
- **推论** (`Recorded.exchange`) xor_half 证明前八个索引加 8、后八个索引减 8 就是这次异或。将任意取值函数作用于对应索引，便得到任意元素类型上的两半交换。
- **边界** 证明只覆盖提取出的掩码。LLVM 文本解析、编译及机器码执行仍需外部核对。

### pixels

[`CryptoAutomation.Pixels.sound`](https://github.com/shencebebetterme/lean-crypto-tactics/blob/62fcb78a0751371bc6312fa494864990cc8db1a9/CryptoAutomation/Pixels.lean#L192) · [检查定义或辅助引理](https://github.com/shencebebetterme/lean-crypto-tactics/blob/62fcb78a0751371bc6312fa494864990cc8db1a9/CryptoAutomation/Pixels.lean#L169) · [`top.json`](https://github.com/shencebebetterme/lean-crypto-tactics/blob/62fcb78a0751371bc6312fa494864990cc8db1a9/examples/pixels/top.json)

- **已核前提** (`PixelReplay.checked`) 检查器用 4×4 RGBA 图块的 64 个坐标分别检验打包和解包，并核对 CPU 实测字节。解包测试使用独立交错的参考行，往返测试使用实际打包结果。
- **推论** (`PixelReplay.result`) run_map 证明先给坐标赋值再重排与先重排再赋值等价。因此两个方向对任意像素值都符合布局且互为逆，解释器也能重现三组实测输出。
- **边界** 信任 LLVM 程序提取和 CPU 采集，假设四个输出地址有效且互异。编译和机器码执行在证明范围外。

## lean-ml-dsa-codec

[`MlDsa.Rust.canonical`](https://github.com/shencebebetterme/lean-ml-dsa-codec/blob/5ba819704375f8e404eeeda48ab3a66efc5f546d/MlDsa/Rust.lean#L146) · [检查定义或辅助引理](https://github.com/shencebebetterme/lean-ml-dsa-codec/blob/5ba819704375f8e404eeeda48ab3a66efc5f546d/MlDsa/Rust.lean#L96) · [`signature44.txt`](https://github.com/shencebebetterme/lean-ml-dsa-codec/blob/5ba819704375f8e404eeeda48ab3a66efc5f546d/examples/signature44.txt)

- **已核前提** (`Recorded.verdict`) 证书固定等级 44 和公开记录的 2420 个字节。Lean 直接检查 Rust 解码模型能解析三个字段，且响应字段通过范围检查。
- **推论** (`Recorded.result`) 从解码成功取得字段后，decode_exact 将结果对应到格式规范。规范的精确性和 encode_exact 再推出用这些字段重编码会逐字节恢复原记录。
- **边界** 用例号只作标签。结论限于格式往返，信任十六进制解析及 Rust 实现与 Lean 模型的对应。

### public-transfer

[`MlDsa.Transfer.sound`](https://github.com/shencebebetterme/lean-ml-dsa-codec/blob/5ba819704375f8e404eeeda48ab3a66efc5f546d/MlDsa/Transfer.lean#L279) · [检查定义或辅助引理](https://github.com/shencebebetterme/lean-ml-dsa-codec/blob/5ba819704375f8e404eeeda48ab3a66efc5f546d/MlDsa/Transfer.lean#L124) · [`ordered.json`](https://github.com/shencebebetterme/lean-ml-dsa-codec/blob/5ba819704375f8e404eeeda48ab3a66efc5f546d/examples/transfer/ordered.json)

- **已核前提** (`TransferReplay.checked`) 检查器按原顺序比对三条公开记录和经 CSV 导入 SQLite 后读回的 22 个分片。它检查源标签唯一、分组和分片非空、标签匹配、偏移连续，以及每组的总长度和合并后的小端整数。
- **推论** (`TransferReplay.result`) contents_iff 证明长度与整数同时相等就能恢复全部字节，包括末尾的零。再对分片和记录归纳，得到原标签、内容和行序，并证明每个偏移等于此前分片的总字节数。
- **边界** 信任源记录、CSV 与 SQLite 采集及字节转换。证明只比较给定的两份数据，载荷内容按原始字节处理。

## lean-ml-kem-ntt

[`MlKem.Object.PackingReplay.both_encoders`](https://github.com/shencebebetterme/lean-ml-kem-ntt/blob/7ace4308d2d8d0aba0e7f23794eac4cbcd3cdca9/MlKem/Object/PackingReplay.lean#L18) · [检查定义或辅助引理](https://github.com/shencebebetterme/lean-ml-kem-ntt/blob/7ace4308d2d8d0aba0e7f23794eac4cbcd3cdca9/MlKem/Object/PackingReplay.lean#L9) · [`encoding2.json`](https://github.com/shencebebetterme/lean-ml-kem-ntt/blob/7ace4308d2d8d0aba0e7f23794eac4cbcd3cdca9/examples/encoding2.json)

- **已核前提** (`Recorded.encoded`) 采集脚本分别取得 Lean 模型的两行数据和 RustCrypto 的公开输出。证书直接核对按规范打包每行 256 个值再追加 32 字节后缀，恰好得到记录的 800 字节。
- **推论** (`Recorded.result`) 对 2 至 4 行，标量编码器模型满足逐行字节规范，SSE2 模型在同一内存上与标量模型等价。代入本例的字节等式，两者对任意填充字节都生成该记录。
- **边界** 用例号只作标签。结论从给定的行和后缀开始，信任输入采集、代码提取及其与实际执行的对应。

### vectored

[`MlKem.Vectored.sound`](https://github.com/shencebebetterme/lean-ml-kem-ntt/blob/7ace4308d2d8d0aba0e7f23794eac4cbcd3cdca9/MlKem/Vectored.lean#L211) · [检查定义或辅助引理](https://github.com/shencebebetterme/lean-ml-kem-ntt/blob/7ace4308d2d8d0aba0e7f23794eac4cbcd3cdca9/MlKem/Vectored.lean#L84) · [`body.json`](https://github.com/shencebebetterme/lean-ml-kem-ntt/blob/7ace4308d2d8d0aba0e7f23794eac4cbcd3cdca9/examples/vectored/body.json)

- **已核前提** (`VectoredReplay.checked`) 检查器给 800 字节载荷加上两字节大端长度头，逐次核对写入偏移、向量和返回计数。独立读回的文件须等于实际写入的字节，每次读取还须符合剩余文件长度、缓冲区容量和未用区标记。
- **推论** (`VectoredReplay.result`) 对调用前缀归纳可得每段已传输字节都与原帧相应位置一致。由此推出文件和读回结果都等于整帧，解帧会恢复原载荷并保留任意后续字节。
- **边界** 信任 Linux 调用记录和字节解析。模型只覆盖单个普通文件上的顺序成功读写，未用区标记仅说明最终字节值。

## lean-weight-sync

[`WeightSync.sound`](https://github.com/shencebebetterme/lean-weight-sync/blob/a22c1e2903c391c7e5f3aa5f31c4e4673a152492/WeightSync.lean#L80) · [检查定义或辅助引理](https://github.com/shencebebetterme/lean-weight-sync/blob/a22c1e2903c391c7e5f3aa5f31c4e4673a152492/WeightSync.lean#L72) · [`baseline.json`](https://github.com/shencebebetterme/lean-weight-sync/blob/a22c1e2903c391c7e5f3aa5f31c4e4673a152492/examples/baseline.json)

- **已核前提** (`Replay.checked`) 对一版投影的 64 个 BF16 字，核对两个进程的融合缓冲区和这段采样区间。
- **推论** (`Replay.result`) 按进程和块内偏移划分行，推出行的唯一归属和源矩阵的逐项还原。由连续区间得到每个已记录 token 位置的版本归属。
- **边界** 限 CPU 工作进程和给定融合投影。信任训练端的字、进程顺序与前向采集，未覆盖未观测的层或 GPU 执行。

### weight-sync

[`WeightSync.sound`](https://github.com/shencebebetterme/lean-weight-sync/blob/a22c1e2903c391c7e5f3aa5f31c4e4673a152492/WeightSync.lean#L80) · [检查定义或辅助引理](https://github.com/shencebebetterme/lean-weight-sync/blob/a22c1e2903c391c7e5f3aa5f31c4e4673a152492/WeightSync.lean#L72) · [`good.json`](https://github.com/shencebebetterme/lean-weight-sync/blob/a22c1e2903c391c7e5f3aa5f31c4e4673a152492/examples/good.json)

- **已核前提** (`Replay.checked`) 核对两次发布、进程确认、本地 gate 与 up 切片以及采样区间。探针只覆盖给定输入。
- **推论** (`Replay.result`) 按进程和块内偏移划分行，推出行的唯一归属和源矩阵的逐项还原。由连续区间得到每个已记录 token 位置的版本归属。
- **边界** 限 CPU 工作进程和给定融合投影。信任训练端的字、进程顺序与前向采集，未覆盖未观测的层或 GPU 执行。

## lean-iceberg

[`Iceberg.sound`](https://github.com/shencebebetterme/lean-iceberg/blob/aae04b61071303d7ac5c54eb661c441b9be17116/Iceberg.lean#L203) · [检查定义或辅助引理](https://github.com/shencebebetterme/lean-iceberg/blob/aae04b61071303d7ac5c54eb661c441b9be17116/Iceberg.lean#L186) · [`baseline.json`](https://github.com/shencebebetterme/lean-iceberg/blob/aae04b61071303d7ac5c54eb661c441b9be17116/examples/baseline.json)

- **已核前提** (`Replay.checked`) 在快照 303 中核对文件序号、后续提交的位置删除、扫描计划、完整返回结果与有序页面。
- **推论** (`Replay.result`) 全量扫描按含重复次数的排列等价，同时符合任务计划和快照规则。按物理行身份排序后，页面必须逐项等于对应前缀。
- **边界** 限指定快照与谓词，信任清单和 Parquet 解码所得的原始行号。未覆盖等值删除和并发提交。

### iceberg

[`Iceberg.sound`](https://github.com/shencebebetterme/lean-iceberg/blob/aae04b61071303d7ac5c54eb661c441b9be17116/Iceberg.lean#L203) · [检查定义或辅助引理](https://github.com/shencebebetterme/lean-iceberg/blob/aae04b61071303d7ac5c54eb661c441b9be17116/Iceberg.lean#L186) · [`good.json`](https://github.com/shencebebetterme/lean-iceberg/blob/aae04b61071303d7ac5c54eb661c441b9be17116/examples/good.json)

- **已核前提** (`Replay.checked`) 快照 202 中，数据文件和位置删除的序号相同。把加载的删除标记、全量命中和两行首页与独立文件清单及 DuckDB 观测核对。
- **推论** (`Replay.result`) 全量扫描按含重复次数的排列等价，同时符合任务计划和快照规则。按物理行身份排序后，页面必须逐项等于对应前缀。
- **边界** 限指定快照与谓词，信任清单和 Parquet 解码所得的原始行号。未覆盖等值删除和并发提交。

## lean-stablecoin-ledger

[`StablecoinLedger.sound`](https://github.com/shencebebetterme/lean-stablecoin-ledger/blob/1074b1eae2fa5b598a7611bdb405cebb888cf927/StablecoinLedger.lean#L163) · [检查定义或辅助引理](https://github.com/shencebebetterme/lean-stablecoin-ledger/blob/1074b1eae2fa5b598a7611bdb405cebb888cf927/StablecoinLedger.lean#L55) · [`baseline.json`](https://github.com/shencebebetterme/lean-stablecoin-ledger/blob/1074b1eae2fa5b598a7611bdb405cebb888cf927/examples/baseline.json)

- **已核前提** (`Replay.checked`) 策略要求一次确认，核对两笔达标转账、一个原子批次和两个已记账余额。通知列表可以为空。
- **推论** (`Replay.result`) 核对重复出现的区块哈希对应同一内容。对各次提交归纳，保留上次达标行和累计分录。撤销离开的行并加入新行后，按任意日志和订单筛选的净额都一致，已移除日志净额为零。
- **边界** 本地测试代币与 SQLite 分录。信任给定规范链、账户登记与采集结果，未证明链的最终性或银行结算。

### stablecoin-ledger

[`StablecoinLedger.sound`](https://github.com/shencebebetterme/lean-stablecoin-ledger/blob/1074b1eae2fa5b598a7611bdb405cebb888cf927/StablecoinLedger.lean#L163) · [检查定义或辅助引理](https://github.com/shencebebetterme/lean-stablecoin-ledger/blob/1074b1eae2fa5b598a7611bdb405cebb888cf927/StablecoinLedger.lean#L55) · [`good.json`](https://github.com/shencebebetterme/lean-stablecoin-ledger/blob/1074b1eae2fa5b598a7611bdb405cebb888cf927/examples/good.json)

- **已核前提** (`Replay.checked`) 按两次确认策略检查五个历史截面，涉及重复通知、替换区块和部分退款。逐批核对 SQLite 已提交分录与达标集合的变化。
- **推论** (`Replay.result`) 核对重复出现的区块哈希对应同一内容。对各次提交归纳，保留上次达标行和累计分录。撤销离开的行并加入新行后，按任意日志和订单筛选的净额都一致，已移除日志净额为零。
- **边界** 本地测试代币与 SQLite 分录。信任给定规范链、账户登记与采集结果，未证明链的最终性或银行结算。

## lean-kv-cache

[`KVCache.sound`](https://github.com/shencebebetterme/lean-kv-cache/blob/98cad7d03fc9b451787174b1c2d4ccf403c134fc/KVCache/Replay.lean#L52) · [检查定义或辅助引理](https://github.com/shencebebetterme/lean-kv-cache/blob/98cad7d03fc9b451787174b1c2d4ccf403c134fc/KVCache/Replay.lean#L19) · [`baseline.json`](https://github.com/shencebebetterme/lean-kv-cache/blob/98cad7d03fc9b451787174b1c2d4ccf403c134fc/examples/baseline.json)

- **已核前提** (`Replay.checked`) 在版本 7 下检查一次分叉、两次释放和随后的前缀命中，核对三次运行的物理读写和页租约。
- **推论** (`Replay.result`) 逐次将前向过程读到的投影维度与权重字对照声明，并回放各段前缀，证明每个事件在当时的状态下合法。沿复用页回溯到写入者，得到相同版本、适配器与前缀。加载后的首次运行不能沿用旧前缀。
- **边界** 对 CPU 缓存记录应用版本隔离策略。信任块访问记录与版本分配，未判断模型质量或未采集的设备读写。

### kv-cache

[`KVCache.sound`](https://github.com/shencebebetterme/lean-kv-cache/blob/98cad7d03fc9b451787174b1c2d4ccf403c134fc/KVCache/Replay.lean#L52) · [检查定义或辅助引理](https://github.com/shencebebetterme/lean-kv-cache/blob/98cad7d03fc9b451787174b1c2d4ccf403c134fc/KVCache/Replay.lean#L19) · [`good.json`](https://github.com/shencebebetterme/lean-kv-cache/blob/98cad7d03fc9b451787174b1c2d4ccf403c134fc/examples/good.json)

- **已核前提** (`Replay.checked`) 跟踪清空缓存以及从版本 7 到 8 的切换。检查三次运行的适配器、当前版本与缓存页历史是否相容。
- **推论** (`Replay.result`) 逐次将前向过程读到的投影维度与权重字对照声明，并回放各段前缀，证明每个事件在当时的状态下合法。沿复用页回溯到写入者，得到相同版本、适配器与前缀。加载后的首次运行不能沿用旧前缀。
- **边界** 对 CPU 缓存记录应用版本隔离策略。信任块访问记录与版本分配，未判断模型质量或未采集的设备读写。

## lean-tensor-layout

[`TensorLayout.sound`](https://github.com/shencebebetterme/lean-tensor-layout/blob/63251338b9d0fa69a773517a5e3f7480ca70e58d/TensorLayout.lean#L7) · [检查定义或辅助引理](https://github.com/shencebebetterme/lean-tensor-layout/blob/63251338b9d0fa69a773517a5e3f7480ca70e58d/TensorLayout/Audit.lean#L66) · [`baseline.json`](https://github.com/shencebebetterme/lean-tensor-layout/blob/63251338b9d0fa69a773517a5e3f7480ca70e58d/examples/baseline.json)

- **已核前提** (`Replay.checked`) 对两个 128 × 64 矩阵，在行数刚好填满分块时核对每个缩放因子的地址与字节。
- **推论** (`Replay.result`) 对每个物理槽求逆得到覆盖范围内的逻辑坐标。代回正向地址后，范围内各槽的字节及来源都符合要求，包括填充位置。
- **边界** 核对主机端布局与给定缩放值，信任操作数和形状的选择。未执行 GPU 内核，未证明数值误差界或任一库有普遍缺陷。

### tensor-layout

[`TensorLayout.sound`](https://github.com/shencebebetterme/lean-tensor-layout/blob/63251338b9d0fa69a773517a5e3f7480ca70e58d/TensorLayout.lean#L7) · [检查定义或辅助引理](https://github.com/shencebebetterme/lean-tensor-layout/blob/63251338b9d0fa69a773517a5e3f7480ca70e58d/TensorLayout/Audit.lean#L66) · [`good.json`](https://github.com/shencebebetterme/lean-tensor-layout/blob/63251338b9d0fa69a773517a5e3f7480ca70e58d/examples/good.json)

- **已核前提** (`Replay.checked`) 对两个 96 × 64 矩阵，在 1,024 字节的物理布局中核对 768 个缩放组及其填充。
- **推论** (`Replay.result`) 对每个物理槽求逆得到覆盖范围内的逻辑坐标。代回正向地址后，范围内各槽的字节及来源都符合要求，包括填充位置。
- **边界** 核对主机端布局与给定缩放值，信任操作数和形状的选择。未执行 GPU 内核，未证明数值误差界或任一库有普遍缺陷。

## lean-ai-metering

[`AIMetering.sound`](https://github.com/shencebebetterme/lean-ai-metering/blob/dff0571be71dc0d352cfb8c7a926c517c71f2615/AIMetering.lean#L117) · [检查定义或辅助引理](https://github.com/shencebebetterme/lean-ai-metering/blob/dff0571be71dc0d352cfb8c7a926c517c71f2615/AIMetering/Model.lean#L164) · [`baseline.json`](https://github.com/shencebebetterme/lean-ai-metering/blob/dff0571be71dc0d352cfb8c7a926c517c71f2615/examples/baseline.json)

- **已核前提** (`Replay.checked`) 核对一次已交付的调用，按给定的服务商费率和零售费率以整数纳美元分别计价。
- **推论** (`Replay.result`) 由尝试编号的唯一性与收费行出现次数相同，推出每次物理尝试对应一笔成本，且每个已交付请求恰好扣一次款，未交付请求不扣款。两项合计随之成立。
- **边界** 本地流式请求与固定费率。信任服务商用量和请求登记，缺失用量不能推出零成本。未触及真实客户账单。

### ai-metering

[`AIMetering.sound`](https://github.com/shencebebetterme/lean-ai-metering/blob/dff0571be71dc0d352cfb8c7a926c517c71f2615/AIMetering.lean#L117) · [检查定义或辅助引理](https://github.com/shencebebetterme/lean-ai-metering/blob/dff0571be71dc0d352cfb8c7a926c517c71f2615/AIMetering/Model.lean#L164) · [`good.json`](https://github.com/shencebebetterme/lean-ai-metering/blob/dff0571be71dc0d352cfb8c7a926c517c71f2615/examples/good.json)

- **已核前提** (`Replay.checked`) 核对三次尝试，其中一次中断的流没有最终用量事件。检查服务商明细、重试关联和租户扣款。若缺失相应的服务商明细，该次尝试仍待核实。
- **推论** (`Replay.result`) 由尝试编号的唯一性与收费行出现次数相同，推出每次物理尝试对应一笔成本，且每个已交付请求恰好扣一次款，未交付请求不扣款。两项合计随之成立。
- **边界** 本地流式请求与固定费率。信任服务商用量和请求登记，缺失用量不能推出零成本。未触及真实客户账单。

## lean-nccl-trace

[`NCCLTrace.sound`](https://github.com/shencebebetterme/lean-nccl-trace/blob/36139c6dce4747c8015063c5dee66378bed0d176/NCCLTrace.lean#L100) · [检查定义或辅助引理](https://github.com/shencebebetterme/lean-nccl-trace/blob/36139c6dce4747c8015063c5dee66378bed0d176/NCCLTrace.lean#L92) · [`baseline.json`](https://github.com/shencebebetterme/lean-nccl-trace/blob/36139c6dce4747c8015063c5dee66378bed0d176/examples/baseline.json)

- **已核前提** (`Replay.checked`) 把一个双进程集合通信与两个梯度桶对应，核对每个槽的参数及偏移、输入字和归约字。
- **推论** (`Replay.result`) 对任意记录坐标，由槽位一致和组成员齐全，把通信缓冲区的求和转为按参数名的求和。在指定精确网格上，归约结果乘以组大小即为该和。
- **边界** 限 CPU Gloo 实测操作与参数元数据。假定采集和参数标识可信，未证明 GPU 执行、通信进度或 NCCL 实现。

### nccl-trace

[`NCCLTrace.sound`](https://github.com/shencebebetterme/lean-nccl-trace/blob/36139c6dce4747c8015063c5dee66378bed0d176/NCCLTrace.lean#L100) · [检查定义或辅助引理](https://github.com/shencebebetterme/lean-nccl-trace/blob/36139c6dce4747c8015063c5dee66378bed0d176/NCCLTrace.lean#L92) · [`good.json`](https://github.com/shencebebetterme/lean-nccl-trace/blob/36139c6dce4747c8015063c5dee66378bed0d176/examples/good.json)

- **已核前提** (`Replay.checked`) 检查成员有交集的两个进程组。先按通信键、组成员、大小和有序参数槽对齐梯度桶，再检查归约。
- **推论** (`Replay.result`) 对任意记录坐标，由槽位一致和组成员齐全，把通信缓冲区的求和转为按参数名的求和。在指定精确网格上，归约结果乘以组大小即为该和。
- **边界** 限 CPU Gloo 实测操作与参数元数据。假定采集和参数标识可信，未证明 GPU 执行、通信进度或 NCCL 实现。

## lean-cctp

[`CCTP.sound`](https://github.com/shencebebetterme/lean-cctp/blob/9fd4e85d32d2a01bcb0083da1b2512a0fe117637/CCTP/Settlement.lean#L145) · [检查定义或辅助引理](https://github.com/shencebebetterme/lean-cctp/blob/9fd4e85d32d2a01bcb0083da1b2512a0fe117637/CCTP/Settlement.lean#L50) · [`baseline.json`](https://github.com/shencebebetterme/lean-cctp/blob/9fd4e85d32d2a01bcb0083da1b2512a0fe117637/examples/baseline.json)

- **已核前提** (`Replay.checked`) 核对一笔零实收费的标准转账，从源端扣减跟踪到目标测试代币余额和商户入账。
- **推论** (`Replay.result`) 用唯一性和排列关系证明每次销毁都对应唯一回执和分录。逐笔的费用分解推出扣减总额等于入账总额加实收费用。
- **边界** 限本地 EVM 合约和测试资产。信任域配置、事件采集与外部证明，未核验链共识或认证公共交易。

### cctp

[`CCTP.sound`](https://github.com/shencebebetterme/lean-cctp/blob/9fd4e85d32d2a01bcb0083da1b2512a0fe117637/CCTP/Settlement.lean#L145) · [检查定义或辅助引理](https://github.com/shencebebetterme/lean-cctp/blob/9fd4e85d32d2a01bcb0083da1b2512a0fe117637/CCTP/Settlement.lean#L50) · [`good.json`](https://github.com/shencebebetterme/lean-cctp/blob/9fd4e85d32d2a01bcb0083da1b2512a0fe117637/examples/good.json)

- **已核前提** (`Replay.checked`) 两笔不同的销毁对应两笔相等的铸造净额。核对消息体、实收费用、确认等级、订单号、nonce 和余额变化。
- **推论** (`Replay.result`) 用唯一性和排列关系证明每次销毁都对应唯一回执和分录。逐笔的费用分解推出扣减总额等于入账总额加实收费用。
- **边界** 限本地 EVM 合约和测试资产。信任域配置、事件采集与外部证明，未核验链共识或认证公共交易。

## lean-async-nav

[`AsyncNAV.sound`](https://github.com/shencebebetterme/lean-async-nav/blob/b9234b55dcf823b7a6c9b58c59be1c66c8e9e6ba/AsyncNAV.lean#L23) · [检查定义或辅助引理](https://github.com/shencebebetterme/lean-async-nav/blob/b9234b55dcf823b7a6c9b58c59be1c66c8e9e6ba/AsyncNAV.lean#L10) · [`baseline.json`](https://github.com/shencebebetterme/lean-async-nav/blob/b9234b55dcf823b7a6c9b58c59be1c66c8e9e6ba/examples/baseline.json)

- **已核前提** (`Replay.checked`) 检查一笔申购和一笔赎回的期初余额、结算估值、请求及领取时发生的转移。
- **推论** (`Replay.result`) 原轮次估值决定每笔向下取整的分配。对各轮等式求和，推出现金、份额与计入重估后资产的平衡关系，并给出舍入余量上界。
- **边界** 本地 EVM 与测试代币。信任给定资产估值、合约身份与转移记录。未对底层资产组合定价或证明偿付能力。

### async-nav

[`AsyncNAV.sound`](https://github.com/shencebebetterme/lean-async-nav/blob/b9234b55dcf823b7a6c9b58c59be1c66c8e9e6ba/AsyncNAV.lean#L23) · [检查定义或辅助引理](https://github.com/shencebebetterme/lean-async-nav/blob/b9234b55dcf823b7a6c9b58c59be1c66c8e9e6ba/AsyncNAV.lean#L10) · [`good.json`](https://github.com/shencebebetterme/lean-async-nav/blob/b9234b55dcf823b7a6c9b58c59be1c66c8e9e6ba/examples/good.json)

- **已核前提** (`Replay.checked`) 检查两轮、四笔申购和四笔赎回。核对账上轮次与原结算轮次，并计入留存现金和份额。
- **推论** (`Replay.result`) 原轮次估值决定每笔向下取整的分配。对各轮等式求和，推出现金、份额与计入重估后资产的平衡关系，并给出舍入余量上界。
- **边界** 本地 EVM 与测试代币。信任给定资产估值、合约身份与转移记录。未对底层资产组合定价或证明偿付能力。

## lean-paid-inference

[`PaidInference.sound`](https://github.com/shencebebetterme/lean-paid-inference/blob/b0f3680049bac3fb5923e46874380de56a51efb1/PaidInference.lean#L35) · [检查定义或辅助引理](https://github.com/shencebebetterme/lean-paid-inference/blob/b0f3680049bac3fb5923e46874380de56a51efb1/PaidInference.lean#L25) · [`baseline.json`](https://github.com/shencebebetterme/lean-paid-inference/blob/b0f3680049bac3fb5923e46874380de56a51efb1/examples/baseline.json)

- **已核前提** (`Replay.checked`) 对固定价格的服务，核对一次支付意图、授权、实际结算、存储的执行结果和流式应答。
- **推论** (`Replay.result`) 通过任务和结算标识把每份已完成响应对应到自身保存的结果。实收金额可按已交付和待交付意图分解，因此通过的记录仍可能含有未交付任务。
- **边界** 本地 HTTP、EVM 测试代币和 CPU 推理模型。信任授权校验、事件采集与任务标识。未使用真实资金，未验证模型准确率。

### paid-inference

[`PaidInference.sound`](https://github.com/shencebebetterme/lean-paid-inference/blob/b0f3680049bac3fb5923e46874380de56a51efb1/PaidInference.lean#L35) · [检查定义或辅助引理](https://github.com/shencebebetterme/lean-paid-inference/blob/b0f3680049bac3fb5923e46874380de56a51efb1/PaidInference.lean#L25) · [`good.json`](https://github.com/shencebebetterme/lean-paid-inference/blob/b0f3680049bac3fb5923e46874380de56a51efb1/examples/good.json)

- **已核前提** (`Replay.checked`) 跟踪两个任务、四次授权和流中断。把已付费任务及保存的推理结果与恢复后交付的响应逐一匹配。
- **推论** (`Replay.result`) 通过任务和结算标识把每份已完成响应对应到自身保存的结果。实收金额可按已交付和待交付意图分解，因此通过的记录仍可能含有未交付任务。
- **边界** 本地 HTTP、EVM 测试代币和 CPU 推理模型。信任授权校验、事件采集与任务标识。未使用真实资金，未验证模型准确率。

## lean-cdc

[`CDC.sound`](https://github.com/shencebebetterme/lean-cdc/blob/8538ff70c57351a2916b2fbd23fd24515c1a7219/CDC.lean#L297) · [检查定义或辅助引理](https://github.com/shencebebetterme/lean-cdc/blob/8538ff70c57351a2916b2fbd23fd24515c1a7219/CDC.lean#L247) · [`baseline.json`](https://github.com/shencebebetterme/lean-cdc/blob/8538ff70c57351a2916b2fbd23fd24515c1a7219/examples/baseline.json)

- **已核前提** (`Replay.checked`) 在库存键变换后，对照源端事务核验初始物化结果以及连续三次提交。
- **推论** (`Replay.result`) 按投递序列归纳，把游标关联到源事务前缀。新提交对应精确的写入次数。重发提交必须保持上个完整截面，且不触发任何写入。
- **边界** 限一条 pgoutput 流及给定事务边界、键映射、落表截面和写入记录。信任解码与记录完整性，未覆盖任意 SQL 或主备切换。

### cdc

[`CDC.sound`](https://github.com/shencebebetterme/lean-cdc/blob/8538ff70c57351a2916b2fbd23fd24515c1a7219/CDC.lean#L297) · [检查定义或辅助引理](https://github.com/shencebebetterme/lean-cdc/blob/8538ff70c57351a2916b2fbd23fd24515c1a7219/CDC.lean#L247) · [`good.json`](https://github.com/shencebebetterme/lean-cdc/blob/8538ff70c57351a2916b2fbd23fd24515c1a7219/examples/good.json)

- **已核前提** (`Replay.checked`) 提交 2 的检查点之后，服务器在提交 3 前重发提交 1、2。逐次核对独立读取的落表状态和触发写入次数。
- **推论** (`Replay.result`) 按投递序列归纳，把游标关联到源事务前缀。新提交对应精确的写入次数。重发提交必须保持上个完整截面，且不触发任何写入。
- **边界** 限一条 pgoutput 流及给定事务边界、键映射、落表截面和写入记录。信任解码与记录完整性，未覆盖任意 SQL 或主备切换。

## lean-fix

[`FIX.sound`](https://github.com/shencebebetterme/lean-fix/blob/4db0b71894b0b5b250ddc4a02d80c7a3cf8a259c/FIX.lean#L94) · [检查定义或辅助引理](https://github.com/shencebebetterme/lean-fix/blob/4db0b71894b0b5b250ddc4a02d80c7a3cf8a259c/FIX/Model.lean#L186) · [`baseline.json`](https://github.com/shencebebetterme/lean-fix/blob/4db0b71894b0b5b250ddc4a02d80c7a3cf8a259c/examples/baseline.json)

- **已核前提** (`Replay.checked`) 跟踪委托确认和单笔成交，逐帧核对报告标识、数量与账上成交总额。
- **推论** (`Replay.result`) 在任意截面由已接受的前缀还原有效成交。重发应保持原有账本且没有新回调，更正必须撤销其引用的那笔成交。
- **边界** 合成 FIX 会话与本地 SQLite 账本。信任报文解析、会话与回调记录，未覆盖所有订单类型或交易所撮合引擎。

### fix

[`FIX.sound`](https://github.com/shencebebetterme/lean-fix/blob/4db0b71894b0b5b250ddc4a02d80c7a3cf8a259c/FIX.lean#L94) · [检查定义或辅助引理](https://github.com/shencebebetterme/lean-fix/blob/4db0b71894b0b5b250ddc4a02d80c7a3cf8a259c/FIX/Model.lean#L186) · [`good.json`](https://github.com/shencebebetterme/lean-fix/blob/4db0b71894b0b5b250ddc4a02d80c7a3cf8a259c/examples/good.json)

- **已核前提** (`Replay.checked`) 检查七帧会话中的更正和重发。将仍有效的成交编号集合与独立记录的回调及账本核对。
- **推论** (`Replay.result`) 在任意截面由已接受的前缀还原有效成交。重发应保持原有账本且没有新回调，更正必须撤销其引用的那笔成交。
- **边界** 合成 FIX 会话与本地 SQLite 账本。信任报文解析、会话与回调记录，未覆盖所有订单类型或交易所撮合引擎。

## lean-rosbag

[`ROSBag.sound`](https://github.com/shencebebetterme/lean-rosbag/blob/dbb6afc4e5f02b3fae5666961567f9eaf16b8c38/ROSBag/Policy.lean#L55) · [检查定义或辅助引理](https://github.com/shencebebetterme/lean-rosbag/blob/dbb6afc4e5f02b3fae5666961567f9eaf16b8c38/ROSBag/Policy.lean#L34) · [`baseline.json`](https://github.com/shencebebetterme/lean-rosbag/blob/dbb6afc4e5f02b3fae5666961567f9eaf16b8c38/examples/baseline.json)

- **已核前提** (`Replay.checked`) 在时间戳各不相同的 ROS 2 记录里对照 SQLite 原始顺序和 MCAP 回放，逐点核验传输、报告读数与源标定。
- **推论** (`Replay.result`) 分别在两种顺序中还原最后一个匹配的位姿，证明其编号、时间戳和各次读数相符。不改变必要关联的独立消息可以重排。
- **边界** 限给定同时间戳策略与合成测量点、变换消息。信任 CDR 解码、话题标识与采集。不涉及物理标定或机器人控制。

### rosbag

[`ROSBag.sound`](https://github.com/shencebebetterme/lean-rosbag/blob/dbb6afc4e5f02b3fae5666961567f9eaf16b8c38/ROSBag/Policy.lean#L55) · [检查定义或辅助引理](https://github.com/shencebebetterme/lean-rosbag/blob/dbb6afc4e5f02b3fae5666961567f9eaf16b8c38/ROSBag/Policy.lean#L34) · [`good.json`](https://github.com/shencebebetterme/lean-rosbag/blob/dbb6afc4e5f02b3fae5666961567f9eaf16b8c38/examples/good.json)

- **已核前提** (`Replay.checked`) 跟踪两个传感器在同一时间戳的记录经过 MCAP 转换后的顺序。按给定并列策略，测量点须使用最近适用的变换。
- **推论** (`Replay.result`) 分别在两种顺序中还原最后一个匹配的位姿，证明其编号、时间戳和各次读数相符。不改变必要关联的独立消息可以重排。
- **边界** 限给定同时间戳策略与合成测量点、变换消息。信任 CDR 解码、话题标识与采集。不涉及物理标定或机器人控制。
