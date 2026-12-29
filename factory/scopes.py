"""Reviewed boundaries for the L5 paths. An entry covers a single named capability."""
from dataclasses import dataclass


@dataclass(frozen=True)
class Scope:
    en: str
    zh: str


SCOPES = {
    "lean-collectives": Scope(
        "Element semantics of six operations in one completed integer Gloo group. Assumes ordered, "
        "complete records and in-range sums. Progress and backend implementation are outside the proof.",
        "一个已完成 Gloo 进程组内六种整数通信的逐元素语义。假定记录有序完整、求和不溢出。未证明通信进度和后端实现。"),
    "lean-parquet": Scope(
        "Preservation of matching row positions under SQL null semantics. Offline replay binds a plan. "
        "File decoding and DataFusion’s single-group metrics are checked separately.",
        "按 SQL 空值语义证明剪枝保留匹配行的位置。离线证书绑定计划。另核对文件解码和 DataFusion 单行组实测指标。"),
    "lean-reorg": Scope(
        "Structural fork recovery with a retained prefix and complete ordered backfill. The canonical chain "
        "is supplied. Use --require-recovery to exclude final-state comparison alone.",
        "在给定规范链、保留前缀及完整有序补扫下证明分叉恢复。使用 --require-recovery 排除只比较最终状态的路径。"),
    "lean-resharding": Scope(
        "AdamW identity and reassembled shard updates. Requires complete named state and identical inputs, "
        "RNG and deterministic arithmetic. The CPU test uses two logical ranks.",
        "按参数名核对 AdamW 状态，证明各分片独立更新后重组等价。假定记录完整、输入和随机状态相同、算术确定。CPU 实验使用两个逻辑进程。"),
    "lean-seq-packing": Scope(
        "Source-token loss and 64 measured gradient coordinates in an 8 × 8 DDP probe on a 10⁻¹² grid. "
        "The general normalization result assumes exact linear averaging.",
        "8 × 8 DDP 探针从原始 token 对推出损失和 64 个实测梯度坐标，网格为 10⁻¹²。一般归一化定理假设精确线性平均。"),
    "lean-erc-vaults": Scope(
        "Per-step fees, conservation and treasury receipts for a fixed-share policy. Trusts the EVM capture "
        "and supplied time and loss. The policy is a fixture choice beyond ERC-4626.",
        "固定份额策略下的逐步计费、守恒和金库收款。信任 EVM 记录、时间与损失输入。费率策略由样例选定，ERC-4626 没有规定这些费率。"),
    "lean-moe-routing": Scope(
        "Job identity, inverse and weighted merge through two Gloo exchanges. The dense scores, gates and "
        "integer expert responses are trusted. The proof covers routing around the expert kernels.",
        "两次 Gloo 通信中的任务身份、逆置换与加权合并。信任稠密评分、门控和整数专家响应，未验证专家计算内核。"),
    "lean-stablehlo": Scope(
        "Dynamic guards and read correspondence for the supported JAX reshape, slice and broadcast graph. "
        "The offline request supplies source constraints. MLIR replay checks the exported graph separately.",
        "指定 JAX reshape、slice、broadcast 图的动态约束及读取位置对应。离线请求给出源约束，另用 MLIR 模式核对导出图。"),
    "lean-lora": Scope(
        "One PEFT projection, six original files, exact rational comparison of stored weights and observed "
        "outputs. Trusts tensor selection and capture. Arbitrary floating-point rounding is outside scope.",
        "一层 PEFT 投影的六份原文件。按精确有理数核对实存权重和输出。信任张量选择与采集，未覆盖任意浮点舍入。"),
    "lean-wallet-calls": Scope(
        "Attribution of calls, logs, rollback and skipped calls in the supported EVM wallet capture. "
        "Trusts the execution journal and chain context.",
        "支持的 EVM 钱包批次中调用与日志的归属、回滚和跳过情况。信任执行日志和链上下文。"),
    "lean-erc7683": Scope(
        "One finalized resolver order under a fixed ERC-7683 protocol. Covers ABI values, prefix accounting "
        "and recipient. Trusts custody, finality and exact transfers.",
        "固定 ERC-7683 resolver 协议下单笔终局订单的 ABI、逐前缀会计与收款人。信任托管、终局性与精确转账。"),
    "lean-ai-labs": Scope(
        "MiniAutodiff only. Seeded gradient increments for scalar integer FX graphs with addition and "
        "multiplication. Extraction and float64 rounding remain external.",
        "限 MiniAutodiff。证明整数标量加乘 FX 图的带种子梯度增量。导出过程与 float64 舍入仍在证明外。"),
    "lean-apache-arrow": Scope(
        "Unique take indices and per-row differences for ordinary --by-id. File replay also checks partition "
        "order and IPC indices. Trusts PyArrow decoding and stable ID assignment.",
        "普通 --by-id 模式下重排索引的唯一性和逐行差异。文件复验还检查分区顺序和 IPC 索引。信任 PyArrow 解码与稳定 ID 分配。"),
    "lean-safetensors": Scope(
        "Two Qwen INT8 reports. Conditional change counts require half-peak frequencies, bounds and policy "
        "coverage. The public proof checks selected score comparisons. Full-model inference is external.",
        "两份 Qwen INT8 报告。变化计数依赖半峰频次、幅值界与舍入策略覆盖前提。公开证明核对选定分数，全模型推理在外部复验。"),
    "lean-dlpack": Scope(
        "Read addresses across a versioned CPU DLPack handoff. Trusts the NumPy ABI and common allocation. "
        "Lifetime events, writes and GPU execution are outside the model.",
        "版本化 CPU DLPack 交接中的读取地址。信任 NumPy ABI 和共同分配区。未证明释放时序、写入和 GPU 执行。"),
    "lean-mxfp4-convert": Scope(
        "Two small Safetensors files embedded in a pair record. Six fields and exact finite BF16 affine "
        "outputs are covered. The full-size projection still relies on external byte observations at L4.",
        "小投影记录内嵌两份完整 Safetensors，覆盖六个字段及有限 BF16 输入的精确仿射结果。完整大投影仍依赖外部字节观测，评 L4。"),
    "lean-microscaling": Scope(
        "All finite MXFP4 × Q8_0 prefix words under the declared split or fused policy, up to 16 blocks "
        "per proof. Trusts capture and policy choice. Backend dispatch is outside scope.",
        "指定分步或融合策略下 MXFP4 × Q8_0 的逐前缀有限值，每张证书最多 16 块。信任采集和策略选择，未证明后端分派。"),
    "lean-quantization": Scope(
        "One static scalar INT8 DQ to Q trace, rank at most 32 and at most 2,048 total positions. Checks "
        "every captured value against one modeled TOSA rescale. Trusts graph extraction and runtimes.",
        "静态标量 INT8 DQ→Q 轨迹，秩至多 32，总位置数至多 2,048。逐项核对单次 TOSA 缩放模型。信任图提取和运行时采集。"),
    "lean-quant-audit": Scope(
        "U8 × S8 repair in the supported matrix and Gather format, including the observed CPU batch. "
        "Trusts graph extraction and captured results. Backend behavior beyond the sample is unverified.",
        "指定矩阵和 Gather 格式的 U8 × S8 修复及 CPU 实测批次。信任图提取与采集，未证明其他运行时输入的真实后端行为。"),
    "lean-agent-payments": Scope(
        "AP2 and x402 checkout decisions, reservations and permissions in a supplied SDK transcript. "
        "Trusts the recorded external results and host state. Network settlement is outside scope.",
        "给定 SDK 记录下 AP2 与 x402 结算决策、额度预留与许可。信任外部结果及主机状态，未证明网络清算。"),
    "lean-eth-requests": Scope(
        "Prague execution request envelopes and typed Electra payloads. Covers order, uniqueness and byte "
        "reconstruction. Trusts event provenance. Block validity and signatures remain external.",
        "Prague 请求数组和 Electra 类型化载荷的顺序、唯一性与字节还原。信任事件来源，未证明区块有效性与签名。"),
    "lean-crypto-tactics": Scope(
        "The single supported Clang IR shuffle exchanges two eight-byte halves for all lane values. "
        "Trusts the narrow IR reader. Whole-program compiler behavior is outside scope.",
        "指定 Clang IR 洗牌指令对任意数据交换两个八字节半区。信任受限 IR 读取器，未证明整个编译器。"),
    "lean-ml-dsa-codec": Scope(
        "Canonical decoding and re-encoding of public ML-DSA signature bytes. Trusts text extraction and "
        "fixture provenance. Signature verification is outside scope.",
        "公开 ML-DSA 签名字节的规范解码与重新编码。信任文本提取和样例来源，未验证签名有效性。"),
    "lean-ml-kem-ntt": Scope(
        "Public serialization of two to four rows plus a 32-byte suffix under two packing models. "
        "Trusts the recorded rows and linked-code extraction. Coverage ends at the byte format.",
        "两个打包模型下 2 至 4 行与 32 字节后缀的公开序列化。信任所给行数据和链接代码提取，结论限于字节格式。"),
}
