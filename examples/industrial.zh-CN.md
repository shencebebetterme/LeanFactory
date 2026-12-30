# 13 个工业验证案例

[English](industrial.md) · [项目和命令](../PROJECTS.md) · [重新采集](../evidence/SOURCES.md) · [按记录查看前提](../evidence/PREMISES.zh-CN.md) · [独立复算](../evidence/RECOMPUTE.zh-CN.md)

可在[统一验收入口](../integrations/ACCEPTANCE.zh-CN.md)替换自己的采集记录。[模型服务](../integrations/serving/README.zh-CN.md)、[Iceberg](../integrations/iceberg/README.zh-CN.md) 和[商户账本](../integrations/credit/README.zh-CN.md)共用离线报告、JUnit 和跨批次防重。

**优先从权重交接、湖仓升级、稳定币对账中选一个试用。** 第一个能定位到具体的权重字，第二个能用同一张表对比两代读取器，第三个能解释余额对上时订单为什么仍然错。下表的数字都来自各仓所列版本与输入。[版本锁](../projects.json)给出完整 Git 提交。

## 按使用场景选择

| 顺序 | 项目及实际运行的实现 | 回归测试能发现什么 |
|---|---|---|
| A1 | [lean-weight-sync](../PROJECTS.md#lean-weight-sync) · Transformers、PyTorch Gloo、vLLM、verl | 两个进程都确认 v8，80 项 BF16 输出全相同。128 个源权重字中有一处未更新，rank 1 的 `up[4,1]` 仍为 16072，应为 15944。 |
| A2 | [lean-iceberg](../PROJECTS.md#lean-iceberg) · PyIceberg 0.10.0、0.12.0、DuckDB 2.0.0 | 快照 202 的数据文件与位置删除序号相同。旧版下推谓词后，已删的物理位置 2 返回，首页从 3、4 变为 2、3，两页金额均为 8、8。新版、DuckDB 和独立全扫在此例上一致。 |
| A3 | [lean-stablecoin-ledger](../PROJECTS.md#lean-stablecoin-ledger) · Ganache、OpenZeppelin ERC-20、SQLite，另测 Circle FiatTokenV2_2 | 两笔各 1,000,000 单位的收款按到达顺序错配给订单 4101、4102。经过重组和部分退款，五个截面的逐账户余额仍都相同。 |
| B1 | [lean-kv-cache](../PROJECTS.md#lean-kv-cache) · Transformers Llama 分页缓存 | 请求 12 复用 v7 留在物理块 7 的前缀。256 项 K/V 和 36 项分数一致，改变首个 token 后末步 12 项分数全部不同。另有清空缓存后前向仍读旧权重的案例。 |
| B2 | [lean-tensor-layout](../PROJECTS.md#lean-tensor-layout) · TorchAO 0.16.0、CUTLASS 4.2.0 CuTe 主机端 | 批量 NVFP4 张量先拼平再填充。384 个缩放位置与目标布局不符，5,376 个解码系数改变，全 1 输入的 192 个行和仍一致。 |
| B3 | [lean-ai-metering](../PROJECTS.md#lean-ai-metering) · OpenAI SDK 本地 SSE、tiktoken、LiteLLM、SQLite | 中断重试产生的供应商成本为 5,440,000 纳美元，客户应付 3,360,000。错误关联把 480,000 从租户 7 转给租户 9，总额没变。另测缺失用量。 |
| 训练通信 | [lean-nccl-trace](../PROJECTS.md#lean-nccl-trace) · PyTorch DDP、Flight Recorder、CPU Gloo | 梯度桶的参数次序不一致，按位置和按名称归约的总和均为 40，8 项按名归属错误。等值梯度还能掩盖全部数值差异。另测每个进程 2,098,176 个 FP32 元素的布局。 |
| 跨链 | [lean-cctp](../PROJECTS.md#lean-cctp) · Circle CCTP V2 合约、EthereumJS EVM、SQLite | 反序到账时按行号关联会错配两张回执，净额共 2,000,000，费用 27。两条完整 nonce 不同，低 64 位均为 17。 |
| 异步金库 | [lean-async-nav](../PROJECTS.md#lean-async-nav) · Lagoon 0.5.2、OpenZeppelin ERC-4626、本地 EVM | 两轮申赎后才领取。按领取时的最新净值补账会把四笔领取关联到错误的结算期，收款人和实付金额仍相同。 |
| 付费推理 | [lean-paid-inference](../PROJECTS.md#lean-paid-inference) · x402 2.35.0、Circle 合约、HTTP 流、ONNX Runtime CPU | 两个任务断线重试，共四份授权、两次扣款。58,000 个测试单位的收入正确，结果却交付给了相反的任务。另测重复扣款和待交付。 |
| 变更数据捕获 | [lean-cdc](../PROJECTS.md#lean-cdc) · PostgreSQL 16.16 逻辑复制、pgoutput | 重启重投后，检查点 2 两个租户的库存从 30、70 变成 50、50。总库存仍为 105，最后两张表也相同。 |
| 成交回报 | [lean-fix](../PROJECTS.md#lean-fix) · QuickFIX/J 2.3.2 双会话、SQLite | 序号 5 的更正撤掉了另一笔同价同量成交，汇总仍为 10 单位、109.00。再撤销一笔后，正常账为 6 单位、69.00，错误账仍为 10 单位、109.00。 |
| 工业回放 | [lean-rosbag](../PROJECTS.md#lean-rosbag) · rosbags、ROS 2 SQLite、MCAP、CDR | 同时间戳消息换序，第 6 号点使用变换 1，应为 5。五个读数都不变，将输入 x 加 1 后，重放为 13，预期为 11。 |

PyIceberg 案例复现了指定历史发行版的行为。其余案例包含特意构造的接线、顺序、生命周期、归属或缺失证据问题。结论限于记录中的实现、配置和输入，不能据此认定上游项目普遍存在缺陷。

**湖仓升级验收。** [60 次扫描与页长证明](iceberg/README.zh-CN.md)覆盖两种删除时机、两代 PyIceberg 和十组条件。8 组违例中有 7 组首页金额相同，其中 2 组连行号也相同。工业复验脚本包含这项实验。

## 从零复验

在总仓根目录运行。使用 Git、Bash、Python 3.11+、C 编译器和锁定的 [Lean 4.35.0](../lean-toolchain)。第一次通过 HTTPS 取库和工具链。已有干净的同级项目时可跳过克隆，将下面的 `../industrial-work` 改为 `..`。重放无需下载模型、运行链节点或安装框架。

一次复验全部 13 个项目可用[专用脚本](../scripts/reproduce-industrial.sh)。它在新目录中克隆锁定版本，检查证书、交叉配对、逐份签发、读回、复算、证明路径和两项联合证明，最后运行各子仓的离线测试。加 `--local` 可直接使用总仓的同级目录。

```sh
JOBS=4 ./scripts/reproduce-industrial.sh ../industrial-review
```

也可以分步运行。以下示例使用另一个目录，若用上面的 HTTPS 脚本，可直接复用 `../industrial-review/work`。

```sh
python3 factory.py --root ../industrial-work --jobs 4 clone --https industrial
python3 factory.py --root ../industrial-work --jobs 4 demo industrial
python3 factory.py --root ../industrial-work --jobs 4 certify industrial
python3 -BS scripts/check_intake.py --root ../industrial-work --jobs 4
```

`demo` 核对预期通过和预期拒绝。只想试一个方向，可把 `industrial` 换成项目全名。下例在子仓签发一份**违规证明**，签发和复验都应返回 1，查看 `resurrected` 字段。0 表示通过，2 表示输入、文件或工具问题。

```sh
(
  cd ../industrial-work/lean-iceberg
  lake build
  out=$(mktemp -d)
  python3 -S scripts/verify.py examples/bad.json --write "$out/Rejected.lean"
  python3 -S scripts/verify.py examples/bad.json --verify "$out/Rejected.lean"
)
```

## 接入自己的记录

先用对应子仓的采集器或导入器转换为其主记录格式，再把一个或多个 JSON 交给[统一入口](../factory/intake.py)。例如可用 Iceberg 本地元数据、DDP 追踪、账单导出、FIX 消息和入账记录、SQLite 与 MCAP 文件对。下面用公开样本示范。输出路径须为新目录，复验时提供原来的输入及顺序。

```sh
root=../industrial-work
cases="$root/lean-ai-metering/examples"
out=$(mktemp -d)
python3 -BS -m factory.intake ai-metering "$cases/good.json" "$cases/pending.json" --root "$root" --out "$out/run"
python3 -BS -m factory.intake ai-metering "$cases/good.json" "$cases/pending.json" --root "$root" --verify "$out/run"
```

两条命令预期都返回 3。`report.json` 记录版本、原始输入摘要、子库退出码、具体观察值与各项文件摘要。每个 `R序号` 目录保存 Lean 证明、独立重建的等式和编译后读回的 `record.json`。复验会重新生成并逐字节比较，已保存的 Lean 源码按数据读取。

| 退出码 | 批次含义 | 处理建议 |
|---|---|---|
| 0 | 全部通过 | 只在所列策略和输入范围内使用结论。 |
| 1 | 至少一份有明确反例 | 查看 `observation` 里的差异和对应证书。批次中也可能有待处理项。 |
| 2 | 输入损坏、超范围、证据不符或工具失败 | 排查格式与执行环境。不得解释为业务违规或通过。 |
| 3 | 有待处理项且无明确反例 | 等待供应商结单或检查履约状态。 |

59 份主格式记录中有 39 份通过、18 份被反证、2 份待处理。计量案例缺失尝试 11 的供应商结单，不满足闭账条件，子库返回 1。付费推理任务 7075 记为待交付，账目如实区分了已交付和未交付，子库返回 0。统一入口保留两个原始判定并标为 `pending`。`verified` 仅表示证明经核验。

每份输入最多 4 MiB，子库还会限制形状、数量及字段。分桶计划和大规模梯度布局使用各子库的专项工具。请只在可信的固定版本上运行，并在提供输入前脱敏，证明和读回文件也会包含记录数据。

## 从原始导出文件重建判定

[重放程序](../factory/exports.py)使用四个子仓自带的导入器。它先将原始文件与锁定的 Git 对象按字节比较，再从这些文件重建九份输入，重新签发 Lean 证书并独立读回。七份与前述 59 份记录重合，另两份用于测试跨账期重试。无需安装采集框架。

```sh
out=$(mktemp -d)
python3 -BS -m factory.exports --root ../industrial-work --out "$out/exports"
python3 -BS -m factory.exports --root ../industrial-work --verify "$out/exports"
```

| 原始文件 | 复验内容 |
|---|---|
| 计价表、调用 JSONL、供应商和客户 CSV | 两个账期各自通过。同一费率下按原顺序拼接，不对请求去重。请求 101 已在调用 13 交付，下一期调用 14 又记了 4,800,000 纳美元。合并后拒绝，冲突原因为 `retryAfterDelivery`。另测两租户错账。 |
| 三个进程的 Flight Recorder JSON、梯度桶映射、调用清单 | 按通信组和次序找回实际归约，把梯度位置还原到参数名。 |
| CCTP 的合约调用、余额观察和两份分录 | 复用同一组调用，分别验证正确配对和顺序错配。 |
| Lagoon 申赎和领取调用 | 复用同一组调用，对比按原结算期和按最新结算期重建的账。 |

`summary.json` 记录原文件及证书摘要。可查看 `ai-metering/proofs/report.json` 中的第三项，并在 `ai-metering/proofs/R3/Replay.lean` 复核冲突。两次运行都会在九份记录符合预期时返回 0，包含五份反证。此命令用于重放锁定样本。自有数据请先用相应导入器转换，再使用上节的 `factory.intake`。来源是否真实完整仍需在采集端核查。

## 联合证明

```sh
out=$(mktemp -d)
python3 -m factory.joins Rollout --root ../industrial-work --out "$out/rollout.json"
cmp evidence/rollout.json "$out/rollout.json"
python3 -m factory.joins Credit --root ../industrial-work --out "$out/credit.json"
cmp evidence/credit.json "$out/credit.json"
```

**训练到前向。** [Rollout.lean](Rollout.lean) 连接五份证书。逐个核对 gate、up 的形状和权重字，将实际前向消费的版本顺序与训练发布对齐，再追溯复用页的写入者。把旧字写回声明可以让单个缓存检查通过，却无法匹配训练源。只加载 v8 就结束，同样不能证明 v8 已被前向使用。两项实验各自采集，通过完整投影值建立联系。[复验记录](../evidence/rollout.json)

**跨链到商户。** [Credit.lean](Credit.lean) 核对订单、目标链、收款人、净额和代币身份。两套独立本地部署的订单条款恰好相同，代币合约地址不同，不能合并为同一笔资产交付。链重组后，一笔离开规范视图的收款净额从 1,000,000 归零，逐账户余额保持不变。[复验记录](../evidence/credit.json)

**同资产转付。** [本地 EVM 实验](forwarding/README.zh-CN.md)在铸造完成后保留同一个代币合约，两位收款人分别实际转付 1,000,000 单位。SQLite 在两次确认后入账。只交换订单登记和相应分录，两套商户账均独立通过。联合证明可以逐笔建立正确一侧从销毁到商户入账的联系，另一侧的两笔都无法建立。这两份跨库记录单独计数。区块分组和标识由测试给定。

## 从实验走向试用

1. 权重发布前，记录训练源、每个接收端的实际参数和采样区间。verl 延迟读取实验中，有一组 64 个字错了 32 个。Qwen3-4B 的专项预检使用 399 个 FP32 meta 张量的有序清单和真实的发送端分桶循环。单缓冲、延迟读取且预算不超过 2048 MiB 时，这份清单能通过的最大整 MiB 容量为 2020。换精度、排列、参数去重方式或拷贝策略都要重算。没有加载 Qwen 真权重或验证 GPU 通信。
2. 湖仓升级前，在同一快照上锁定文件身份、物理位置和排序，同时保留完整扫描、实际页和独立读取器结果。先核对被删除行是否重新出现，再看计数和金额。
3. 对账时分别保留订单登记、事件、账本和退款。按每次提交重放，输出有争议的具体分录。计费缺证据或履约未完成时保留待处理状态，避免自动补账。

测试使用本地 CPU、主机端布局、隔离数据库和模拟链。没有验证 CUDA/NCCL 内核、公共链最终性、市场估值、真实资金结算或生产系统的完整性。采集的可信度、日志是否齐全，以及数据到模型的映射仍需单独核验。Lagoon 使用 BUSL 1.1，实验按固定提交单独获取源码，仅限非生产环境。
