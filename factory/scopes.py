"""Reviewed boundaries for the L5 paths. An entry covers a single named capability."""
from dataclasses import dataclass

from .pair_cases import PAIRS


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
        "Attribution, rollback and skipped calls on local EVM batches. Additional proofs cover wallet decisions and complete viem retries for two RPC errors. Trusts capture, chain context and log attribution in ordinary mode. No finality claim.",
        "本地 EVM 批次的归属、回滚与跳过项。另核验普通钱包决策及两种 RPC 错误下的完整 viem 重试。信任采集和链上下文，普通模式还信任日志归属。未证明终局性。"),
    "lean-erc7683": Scope(
        "One finalized resolver order under a fixed ERC-7683 protocol. Covers ABI values, prefix accounting "
        "and recipient. Trusts custody, finality and exact transfers.",
        "固定 ERC-7683 resolver 协议下单笔终局订单的 ABI、逐前缀会计与收款人。信任托管、终局性与精确转账。"),
    "lean-ai-labs": Scope(
        "Seeded gradient increments for scalar FX addition and multiplication. Seven more CPU experiments test layout, strided views, E2M1, attention, signed division, Gloo and cache writes. Extraction and general floating-point rounding remain external.",
        "标量加乘 FX 图的带种子梯度增量。另有七组 CPU 实验核验布局、步长视图、E2M1、注意力、有符号除法、Gloo 和缓存写入。未证明导出、通用浮点舍入或 GPU 执行。"),
    "lean-apache-arrow": Scope(
        "Unique take indices and per-row differences for ordinary --by-id. File replay also checks partition "
        "order and IPC indices. Trusts PyArrow decoding and stable ID assignment.",
        "普通 --by-id 模式下重排索引的唯一性和逐行差异。文件复验还检查分区顺序和 IPC 索引。信任 PyArrow 解码与稳定 ID 分配。"),
    "lean-safetensors": Scope(
        "The 168 Qwen INT8 summaries require frequency and per-word accuracy assumptions. Two full rows separately discharge these assumptions from 1,792 observed BF16 words and matching I8 bytes. Model extraction and full inference remain external.",
        "Qwen INT8 的 168 份汇总需要频次与逐字精度前提。两整行另从实测的 1,792 个 BF16 权重与对应 I8 字节直接证明差异数。模型提取和完整推理在内核外。"),
    "lean-dlpack": Scope(
        "Read addresses across a versioned CPU DLPack handoff. Trusts the NumPy ABI and common allocation. "
        "Lifetime events, writes and GPU execution are outside the model.",
        "版本化 CPU DLPack 交接中的读取地址。信任 NumPy ABI 和共同分配区。未证明释放时序、写入和 GPU 执行。"),
    "lean-mxfp4-convert": Scope(
        "Six Safetensors fields and exact finite BF16 affine outputs. The small pair runs offline. The full replay reads layer 0, expert 0 of GPT-OSS 20B and checks 5,760 rows. Trusts extraction and integer encoding. No GPU rounding guarantee.",
        "两份 Safetensors 的六个字段与有限 BF16 激活的精确仿射输出。小样本离线复验，完整路径读取 GPT-OSS 20B 第 0 层第 0 个专家的 5,760 行。信任提取及整数编码，未证明 GPU 舍入。"),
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
        "Electra order, uniqueness and byte reconstruction. Encoding, production and fee queues have separate observations. Assume complete logs, trusted callers, empty initial queues, one system call per block and excess up to 2,048. Block validity is external.",
        "Electra 顺序、唯一性与字节还原。编码、生产和费用队列有独立实测记录。假定日志完整、调用者可信、起始队列为空、每块一次系统调用且超额量不超过 2,048。未证明区块有效性。"),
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

# Each caption accompanies a checked command, its input links and its actual Lean rule.
EXTRA_SCOPES = {
    "MiniGPU": Scope(
        "Nine CPU tensor probes identify one fixed scale address per slot. Row-major reads displace 504 slots.",
        "九轮 CPU 张量探针确定每个位置的固定读取地址。按行读取导致 504 个位置错位。"),
    "MiniTensor": Scope(
        "Two basis queries determine all integer scores for the measured strided view.",
        "用两组基向量的观测推导给定步长视图的任意整数查询得分。"),
    "MiniFloat": Scope(
        "Check nearest-even E2M1 rounding on 98 observed codes, including both signs of zero.",
        "核验含正负零的 98 个 E2M1 观测码及最近偶数舍入。"),
    "MiniAttention": Scope(
        "Two exact masked chunks. Omitting rescaling changes the ratio from −4/5 to +1.",
        "两个带遮蔽的精确分块，遗漏重缩放后比值由 −4/5 变成 +1。"),
    "MiniCompiler": Scope(
        "Compare all signed bytes through compiled C. Right shift disagrees on 64 negative odd inputs.",
        "穷举已编译 C 函数的有符号字节输入，右移替代除法错在 64 个负奇数上。"),
    "MiniCollectives": Scope(
        "Four Gloo ranks finish with equal sums under both strides. Their intermediate observations differ 18 times.",
        "四进程 Gloo 两种步长的最终和相同，中间观测有 18 处差异。"),
    "MiniKVCache": Scope(
        "One shared-page write. Check every physical lane and derive that the other logical view is unchanged.",
        "一次共享页写入，核对每个物理位置并推出另一个逻辑视图保持不变。"),
    "wallet": Scope(
        "Atomic SDK batch. Check polling, receipt attribution and transaction hashes from a supplied journal.",
        "原子 SDK 批次。给定执行日志，核验轮询、收据归属和交易哈希。"),
    "viem-allowed": Scope(
        "A controlled −32601 followed by mined transactions. The policy allows fallback.",
        "受控注入 −32601，后续交易实际打包。策略允许降级。"),
    "viem-blocked": Scope(
        "Anvil returned −32602. The SDK submitted transactions. Issuance exits 1 for policy refusal. Verification exits 0 for a correct rejection proof.",
        "Anvil 返回 −32602，SDK 仍然提交。策略拒绝使发证退出 1，拒绝证明正确使核验退出 0。"),
    "encode": Scope(
        "Derive canonical Electra bytes from typed deposit, withdrawal and consolidation requests.",
        "由类型化存款、提款和合并请求核验 Electra 编码。"),
    "produce": Scope(
        "Check request production from deposit logs, system returns and queue tails.",
        "核验存款日志、系统返回和队列尾部对应的请求生产结果。"),
    "queues": Scope(
        "Block-by-block admission, fee, excess and FIFO order with empty initial queues.",
        "从空队列出发逐块核对准入、费用、超额与先进先出顺序。"),
    "qwen": Scope(
        "Layer 21, row 567. All 896 BF16 words and matching ONNX I8 bytes. Difference counts are 3, 0, 3 for exact ratio, FP64 division and FP32 reciprocal.",
        "第 21 层第 567 行全部 896 个 BF16 权重及对应 ONNX I8 字节。精确比例、FP64 除法、FP32 倒数乘法分别相差 3、0、3 处。"),
    "qwen-wide": Scope(
        "Layer 0, row 1486. The same three comparisons give 0, 1, 0 differences on 896 weights.",
        "第 0 层第 1486 行的 896 个权重。相同三项比较分别相差 0、1、0 处。"),
    "row-words": Scope(
        "Exercise the row and tile proof on a small pair. The optional full replay uses all 16,588,800 weights in one expert projection.",
        "用小投影复验逐行和分块证明。可选的完整复验覆盖一个专家投影的全部 16,588,800 个权重。"),
}

EXTRA_SCOPES.update({label: Scope(spec.en, spec.zh) for label, spec in PAIRS.items()})
