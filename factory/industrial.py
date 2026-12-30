"""Studies sharing a trace and certificate interface.

A capture emits four different traces. The baseline gets its own proof
and typed intervention. The other three run together in one profile.
"""
from dataclasses import dataclass


VERIFY = "python3 -S scripts/verify.py"
BASELINE = "examples/baseline.json"
FAULT = "examples/bad.json"
ACCEPT = '"accepted": true'
REJECT = '"accepted": false'


@dataclass(frozen=True)
class Study:
    library: str
    topic: str
    task: tuple[str, str]
    finding: tuple[str, str]
    limits: tuple[str, str]
    intervention: tuple[str, str]
    edit: str
    capture: str = "{python} scripts/capture.py {out}"
    module: str = ""
    supplemental: tuple[str, ...] = ()

    @property
    def proof(self):
        return (self.module or self.library) + ".lean"

    @property
    def deny(self):
        return f"exact fun h => refuted ({self.library}.complete h)"


STUDIES = {
    "lean-weight-sync": Study(
        "WeightSync", "training",
        ("Follow BF16 gate and up projections from training through tensor-parallel loading to sampling.",
         "跟踪训练端的 BF16 gate 与 up 投影，核对张量并行加载和采样区间。"),
        ("One rank retains part of the previous release despite a new version label.",
         "版本标签已经更新，一个进程仍在使用上一版的部分权重。"),
        ("CPU workers and a bounded fused projection. Trust the captured trainer words, rank order and "
         "forward observations. No guarantee about unobserved layers or GPU execution.",
         "限 CPU 工作进程和给定融合投影。信任训练端的字、进程顺序与前向采集，未覆盖未观测的层或 GPU 执行。"),
        ("Advance the start of the first sampling interval by one token.", "首个采样区间的起点向后移动一个 token。"),
        "{ @ with frames := @.frames.modify 0 fun f => { f with start := f.start + 1 } }"),
    "lean-iceberg": Study(
        "Iceberg", "systems",
        ("Check Iceberg v2 position deletes against source Parquet file identities and positions.",
         "从 Parquet 文件和原始行号核对 Iceberg v2 的位置删除。"),
        ("Pushing a filter into PyIceberg 0.10.0 changes the first two positions from 3, 4 to 2, 3. "
         "Both pages contain the values 8, 8.",
         "PyIceberg 0.10.0 下推过滤条件后，前两个位置从 3、4 变为 2、3。两页的值都是 8、8。"),
        ("One snapshot and a fixed predicate. Trust the manifest and Parquet readers, including the original "
         "row positions. Equality deletes and concurrent commits are outside the proof.",
         "限指定快照与谓词，信任清单和 Parquet 解码所得的原始行号。未覆盖等值删除和并发提交。"),
        ("Discard the returned page.", "清空已返回的页面。"), "{ @ with page := [] }"),
    "lean-stablecoin-ledger": Study(
        "StablecoinLedger", "web3",
        ("Reconcile ERC-20 receipts with merchant accounts across a fork, retries and a refund.",
         "在分叉、重试和退款过程中，核对 ERC-20 收据和商户账户。"),
        ("Matching deposits by amount alone credits the wrong order while preserving the total.",
         "仅按金额匹配两笔等额收款，总额正确却入错了订单。"),
        ("A local test token and SQLite journal. The supplied canonical history, account registry and "
         "recordings are trusted. This check does not establish chain finality or bank settlement.",
         "本地测试代币与 SQLite 分录。信任给定规范链、账户登记与采集结果，未证明链的最终性或银行结算。"),
        ("Increase the first posted balance by one base unit.", "首个已入账余额增加一个最小单位。"),
        "{ @ with frames := @.frames.modify 0 (fun f => { f with posted := f.posted.modify 0 (· + 1) }) }",
        capture="python3 -S scripts/capture.py {out}"),
    "lean-kv-cache": Study(
        "KVCache", "inference",
        ("Check which release populated each physical page read during a Llama prefix hit.",
         "检查 Llama 命中前缀时，各物理缓存页来自哪个权重版本。"),
        ("A masked weight change leaves the logits unchanged even when the request reads a stale prefix.",
         "权重变化被后续运算掩盖，读取旧版前缀时 logits 仍然相同。"),
        ("A recorded CPU cache under a version isolation policy. Trust the block observations and version "
         "assignments. Output quality and unobserved device memory accesses are external.",
         "对 CPU 缓存记录应用版本隔离策略。信任块访问记录与版本分配，未判断模型质量或未采集的设备读写。"),
        ("Change the first page read.", "修改首次读页的地址。"),
        "{ @ with events := @.events.modify 0 fun | .run f => .run { f with reads := "
        "f.reads.modify 0 (· + 1) } | e => e }", module="KVCache/Replay", supplemental=("drift", "stale")),
    "lean-tensor-layout": Study(
        "TensorLayout", "inference",
        ("Compare TorchAO NVFP4 scale bytes with the batched addresses reported by CUTLASS.",
         "对照 TorchAO 的 NVFP4 缩放字节与 CUTLASS 计算的批量地址。"),
        ("Flattening matrices before padding can preserve the byte count while moving the second batch's scales.",
         "先将矩阵拼平再填充，字节总数可以保持不变，第二批缩放因子却发生错位。"),
        ("The host layout and the recorded scale values. Trust the selected operand and shape. No GPU kernel, "
         "numerical error bound or general claim of a defect in either library.",
         "核对主机端布局与给定缩放值，信任操作数和形状的选择。未执行 GPU 内核，未证明数值误差界或任一库有普遍缺陷。"),
        ("Clear the packed scale table.", "清空打包后的缩放表。"), "{ @ with packed := 0 }"),
    "lean-ai-metering": Study(
        "AIMetering", "systems",
        ("Match streaming attempts and usage to customer charges after an interrupted response.",
         "流式响应中断后，把各次尝试和用量与客户账单逐项对应。"),
        ("An incorrect join preserves the invoice total but assigns charges to the wrong tenant.",
         "关联键用错，账单总额未变，费用却分给了错误的租户。"),
        ("Local streaming responses and a fixed tariff. Trust provider usage and the request registry. "
         "Absent observations cannot establish a zero cost. No live customer billing.",
         "本地流式请求与固定费率。信任服务商用量和请求登记，缺失用量不能推出零成本。未触及真实客户账单。"),
        ("Drop the customer ledger.", "清空客户账本。"), "{ @ with ledger := [] }", supplemental=("pending",)),
    "lean-nccl-trace": Study(
        "NCCLTrace", "training",
        ("Compare PyTorch Flight Recorder collectives with DDP gradient bucket membership.",
         "对照 PyTorch Flight Recorder 通信记录与 DDP 梯度桶的参数归属。"),
        ("Changing the parameter order on one rank moves gradients between parameters. Both sums are 40.",
         "一个进程的参数次序不同，梯度分给了错误的参数，两边的总和都是 40。"),
        ("The captured CPU Gloo operations and parameter metadata. Trace collection and parameter identity "
         "are assumed. GPU execution, progress and NCCL internals are outside the claim.",
         "限 CPU Gloo 实测操作与参数元数据。假定采集和参数标识可信，未证明 GPU 执行、通信进度或 NCCL 实现。"),
        ("Increment the first reduced value.", "首个归约值增加一。"),
        "{ @ with buckets := @.buckets.modify 0 fun b => { b with reduced := b.reduced.modify 0 (· + 1) } }",
        capture="{python} scripts/capture.py --out {out} --extended",
        supplemental=("masked",)),
    "lean-cctp": Study(
        "CCTP", "web3",
        ("Follow CCTP v2 messages from a source burn to the destination mint and net posting.",
         "从源端销毁跟踪 CCTP v2 消息，核对目标端铸造和净额入账。"),
        ("Two equal net amounts leave the total unchanged when the wrong message is used for an order.",
         "两笔净额相同，订单引用错了消息，总额仍然吻合。"),
        ("Local EVM contracts with test assets. Trust the chosen domains, event extraction and attestation. "
         "This replay does not establish consensus or authenticate public transactions.",
         "限本地 EVM 合约和测试资产。信任域配置、事件采集与外部证明，未核验链共识或认证公共交易。"),
        ("Add one base unit to the first net posting.", "首笔入账净额增加一个最小单位。"),
        "{ @ with journal := @.journal.modify 0 (fun p => { p with net := p.net + 1 }) }",
        capture="node scripts/capture.mjs {out}", module="CCTP/Settlement"),
    "lean-async-nav": Study(
        "AsyncNAV", "web3",
        ("Reconcile subscription and redemption requests with Lagoon settlement epochs and vault cash flows.",
         "对照 Lagoon 结算轮次及金库资产流，核验申购与赎回请求。"),
        ("Looking up the latest valuation at claim time misattributes four requests even though the recipients, "
         "amounts and balances all agree.",
         "领取时关联最新净值，四笔请求被归到错误轮次，收款人、金额和余额却都相同。"),
        ("Local EVM and test tokens. Trust supplied asset valuations, contract identities and recorded "
         "movements. This experiment does not price the underlying portfolio or establish solvency.",
         "本地 EVM 与测试代币。信任给定资产估值、合约身份与转移记录。未对底层资产组合定价或证明偿付能力。"),
        ("Set the valuation cutoff to zero.", "将估值截止点改成零。"), "{ @ with cutoff := 0 }",
        capture="python3 -S scripts/capture.py {out}"),
    "lean-paid-inference": Study(
        "PaidInference", "web3",
        ("Reconcile x402 authorizations and settlements with ONNX executions and streamed responses.",
         "核对 x402 授权、结算、ONNX 执行及流式结果交付。"),
        ("A client retries two paid jobs after disconnecting. Both charges are correct, but the recovered "
         "streams return the results of the opposite jobs.",
         "断线后同一客户重试两个任务，收费正确，恢复的流却把两份任务结果对调了。"),
        ("Local HTTP, EVM test tokens and a CPU inference model. Trust authorization verification, event "
         "collection and job identity. No real funds or independent proof of model accuracy.",
         "本地 HTTP、EVM 测试代币和 CPU 推理模型。信任授权校验、事件采集与任务标识。未使用真实资金，未验证模型准确率。"),
        ("Add one base unit to the recorded revenue.", "将实收总额增加一个最小单位。"),
        "{ @ with collected := @.collected + 1 }", supplemental=("pending", "duplicate")),
    "lean-cdc": Study(
        "CDC", "systems",
        ("Reconcile PostgreSQL logical replication with the transformed inventory after each delivery.",
         "逐次对照 PostgreSQL 逻辑复制与转换后的库存。"),
        ("Replaying an old commit changes two tenants' stocks from 30 and 70 to 50 and 50. The total "
         "stays 105 and the final tables agree.",
         "重复应用旧提交，两个租户的库存从 30、70 变成 50、50，总量仍是 105，最终表也相同。"),
        ("One pgoutput stream with the supplied transaction boundaries, key transform, materialized cuts "
         "and writes. Trust decoding and completeness. No guarantee about arbitrary SQL or failover.",
         "限一条 pgoutput 流及给定事务边界、键映射、落表截面和写入记录。信任解码与记录完整性，未覆盖任意 SQL 或主备切换。"),
        ("Remove the replication sessions.", "清空复制会话。"), "{ @ with sessions := [] }"),
    "lean-fix": Study(
        "FIX", "systems",
        ("Trace FIX execution corrections and resends from QuickFIX/J to a booking ledger.",
         "跟踪 QuickFIX/J 的 FIX 成交更正与重发，核对成交账本。"),
        ("A correction removes fill 7001 instead of 7002. Final quantity 10 and gross value 10,900 in "
         "hundredths still agree.",
         "更正误撤成交 7001，保留了本应撤销的 7002。最终数量仍为 10，按百分之一计价的总额仍为 10,900。"),
        ("Synthetic FIX sessions and a local SQLite book. Trust message parsing, session and callback "
         "observations. This profile does not model all order types or an exchange matching engine.",
         "合成 FIX 会话与本地 SQLite 账本。信任报文解析、会话与回调记录，未覆盖所有订单类型或交易所撮合引擎。"),
        ("Discard all booking frames.", "清空全部入账记录。"), "{ @ with frames := [] }"),
    "lean-rosbag": Study(
        "ROSBag", "systems",
        ("Check calibration identity when replaying ROS 2 recordings from SQLite through MCAP.",
         "核对 ROS 2 记录从 SQLite 转入 MCAP 后各测量点使用的标定版本。"),
        ("Sorting ties by topic assigns point 6 to transform 1 instead of 5. All five world readings remain equal.",
         "同时间戳按话题排序，测量点 6 错用了变换 1，应使用变换 5。五个世界坐标读数都相同。"),
        ("Synthetic point and transform messages under an explicit tie policy. Trust CDR decoding, topic "
         "identity and logging. Physical calibration and robot control are outside this replay.",
         "限给定同时间戳策略与合成测量点、变换消息。信任 CDR 解码、话题标识与采集。不涉及物理标定或机器人控制。"),
        ("Change the first applied calibration ID.", "修改首个读数所用的标定编号。"),
        "{ @ with readings := @.readings.modify 0 fun r => { r with calibration := r.calibration + 1 } }",
        module="ROSBag/Policy", supplemental=("drift",)),
}
