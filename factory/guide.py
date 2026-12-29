"""Editorial source for the home pages, project map, offline guide and runnable examples.

Keep commit hashes in projects.json. A proof is a declaration in an audited
library module, while the example may live outside that library.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import PurePosixPath
import re
import shlex

from .projects import Failure, Project


@dataclass(frozen=True)
class Entry:
    topic: str
    proof: str
    theorem: str
    example: str
    command: str
    en: str
    zh: str
    signal: str = ""
    status: int = 0


@dataclass(frozen=True)
class Route:
    en: str
    zh: str
    projects: tuple[str, ...]


TOPICS = {
    "training": ("Training & teaching", "训练与教学"),
    "data": ("Data & weights", "数据与权重"),
    "inference": ("Inference & compilers", "编译与推理"),
    "web3": ("Wallets & Web3", "钱包与 Web3"),
    "implementation": ("Implementation correctness", "实现正确性"),
}

ENTRIES = {
    "lean-ai-labs": Entry(
        "training", "MiniGPU/LowerBound.lean", "need_nine",
        "MiniGPU/Demo.lean", "lake exe academy MiniGPU",
        "Eight short labs. See why 512 GPU addresses need at least nine binary probes.",
        "八个教学实验。从 512 个 GPU 地址入手，证明至少需要九组二值探针。",
        "different_addresses = 504"),
    "lean-seq-packing": Entry(
        "training", "Packing/Equivalence.lean", "packing_equivalence",
        "examples/transformers.json", "lake exe packing examples/transformers.json",
        "Check cu_seqlens, position resets, causal attention and shifted loss against separate unpadded samples.",
        "检查 cu_seqlens 和位置重置，验证打包后的注意力与移位损失不会越过样本边界。",
        '"supervised":3'),
    "lean-lora": Entry(
        "training", "Lora/Merge.lean", "accepts_iff_all_inputs",
        "examples/conv1d/case.json", "lake exe lora examples/conv1d/case.json",
        "Check a PEFT LoRA merge in either weight layout. Exact outputs agree, but the FP16 example gives 6144 vs 6148.",
        "检查两种权重布局下的 PEFT LoRA 合并。精确算术下输出等价，FP16 样例却得到 6144 和 6148。",
        '"scale":"3/2"'),
    "lean-resharding": Entry(
        "training", "Reshard/Distributed.lean", "checkRanks_local_reassembles",
        "examples/dcp.json", "lake exe reshard replay examples/dcp.json examples/values.json",
        "Reconstruct checkpoint shards by global coordinate. Replay six PyTorch DCP reads from two writers to three readers.",
        "按全局坐标重组分布式权重。重放两个进程写入、三个进程加载时的六条 PyTorch DCP 复制记录。",
        '"values_checked":35'),
    "lean-apache-arrow": Entry(
        "data", "Arrow/Keyed.lean", "alignment",
        "examples/keyed-shuffled.json", ".lake/build/bin/arrow-slice --by-id examples/keyed-shuffled.json",
        "Compare Arrow results by ID. All four rows move but the predictions still match.",
        "按 ID 核对 Arrow 推理结果。四行全部换位，逐条预测依然相同。",
        '"moved_count":4'),
    "lean-safetensors": Entry(
        "data", "SafeTensors/BF16Matrix.lean", "changed",
        "examples/qwen_int8_excerpt.py", "python3 -S examples/qwen_int8_excerpt.py",
        "Check checkpoint bytes and locate BF16 weights whose INT8 magnitude changes from 64 to 63.",
        "核对权重文件，定位 BF16 转 INT8 时绝对值从 64 变成 63 的位置。",
        "1,075 supplied half-peak positions"),
    "lean-dlpack": Entry(
        "data", "DLPack/Exchange.lean", "every_read",
        "examples/square.json", ".lake/build/bin/dlpack-check examples/square.json",
        "Check a CPU view and its ownership. Catch an incorrect transpose that stays in bounds.",
        "检查 CPU 视图和所有权。两个视图都没越界，转置依然可能读错地址。",
        "address_mismatch", 1),
    "lean-mxfp4-convert": Entry(
        "data", "ModelConversion/Activation.lean", "accepted_bf16",
        "examples/GptOss.lean", "lake env lean examples/GptOss.lean",
        "Verify GPT-OSS gate/up repacking preserves the exact affine map on finite BF16 inputs.",
        "核对 GPT-OSS 的 gate/up 重排，证明有限 BF16 输入的精确仿射值保持不变。"),
    "lean-stablehlo": Entry(
        "inference", "StableHLO/GQA.lean", "compatible_iff",
        "tests/GQA.lean", "lake env lean tests/GQA.lean",
        "Check static StableHLO rewrites. Find when a grouped-query attention layout selects the wrong head.",
        "核对 StableHLO 静态改写，判断分组查询注意力在哪些布局下会取错头。"),
    "lean-microscaling": Entry(
        "inference", "Microscaling/GGML/Reduce.lean", "drift",
        "examples/ggml.batch", ".lake/build/bin/mx demo ggml",
        "Bound the difference between two successful MXFP4 × Q8_0 reductions of the same blocks.",
        "比较 GGML 中同一批 MXFP4 × Q8_0 分块的两种求和方式，给出结果差异上界。",
        "abs_error"),
    "lean-quantization": Entry(
        "inference", "Quantization/Obstruction.lean", "no_single_rescale",
        "examples/tosa/Half.lean", "lake env lean examples/tosa/Half.lean",
        "Prove that a single modeled TOSA rescale cannot reproduce ONNX rounding at scale ½ for every INT8 input.",
        "证明在比例 ½ 时，模型中的单次 TOSA 缩放无法对所有 INT8 输入复现 ONNX 舍入。"),
    "lean-quant-audit": Entry(
        "inference", "DeploymentAudit/Plan.lean", "verify_sound",
        "examples/fanout.repaired.json", "./lean-audit verify examples/fanout.json examples/fanout.repaired.json",
        "Verify a stored U8 × S8 repair for all pairings and prove its total absolute residual is minimal.",
        "核对写回的 U8 × S8 修复，证明任意配对都安全且残差绝对值之和最小。",
        '"replayed": true'),
    "lean-moe-routing": Entry(
        "inference", "Moe/RobustCapacity.lean", "robust_capacity_iff",
        "examples/tie.json", "lake exe moe examples/tie.json",
        "Find the minimum expert capacity that prevents drops under bounded integer score changes.",
        "给定整数分数扰动范围，求保证路由不丢任务的最小统一专家容量。",
        '"epsilon":1'),
    "lean-wallet-calls": Entry(
        "web3", "Wallet/Audit.lean", "confirmed_attribution",
        "examples/atomic.json", "lake exe wallet examples/atomic.json",
        "Check EIP-5792 capability negotiation, atomicRequired and fallback. Account for three calls across two receipts.",
        "核对 EIP-5792 能力协商、atomicRequired 与降级条件，追踪三次调用如何对应两份回执。",
        '"receipts":2'),
    "lean-erc7683": Entry(
        "web3", "Intents/Check.lean", "checked_accounting",
        "examples/filled.json", "lake exe intents examples/filled.json",
        "Replay an ERC-7683 resolver order. This escrow model pays 101 and returns 9 only under the order constraints.",
        "重放 ERC-7683 resolver 订单。核对履约条件和收款人，再看 110 个托管单位如何分成 101 付款和 9 退款。",
        '"outcome":"fulfilled"'),
    "lean-agent-payments": Entry(
        "web3", "Payments/Recovery.lean", "permit_once",
        "examples/durable.json", "lake exe payments examples/durable.json",
        "Replay AP2 and x402 checkout. Recover from a lost acknowledgement without issuing a second permit.",
        "重放 AP2 与 x402 结算。确认丢失后依靠持久日志恢复，避免重复发放许可。",
        '"acked"'),
    "lean-erc-vaults": Entry(
        "web3", "Vault/Multi/Accounting.lean", "every_frame",
        "examples/multi.json", "lake exe vault examples/multi.json",
        "Track one ERC-7575 share token across two asset entries. Separate quantity conservation from rounding value at fixed prices.",
        "追踪 ERC-7575 两种资产共用的份额，分别核对数量守恒和固定价格假设下的舍入差额。",
        '"dust":"12"'),
    "lean-eth-requests": Entry(
        "web3", "Prague/Diagnostics.lean", "first_fault",
        "examples/tag-only.json", "lake exe requests examples/tag-only.json",
        "Locate the first malformed Prague request and see how a type-only entry affects the commitment input.",
        "定位首个格式错误的 Prague 请求，比较只有类型字节的记录在 RPC 与承诺输入中的处理。",
        "EmptyExecutionRequest"),
    "lean-crypto-tactics": Entry(
        "implementation", "CryptoAutomation/Table.lean", "range",
        "tests/Tables.lean", "lake env lean tests/Tables.lean",
        "Turn a finite table check into a proof and test the first row where a bad claim fails.",
        "把有限查表转成证明，并用反例检查错误断言最先在哪一行失败。"),
    "lean-ml-dsa-codec": Entry(
        "implementation", "MlDsa/Rust.lean", "canonical",
        "tests/HintDemo.lean", "lake env lean tests/HintDemo.lean",
        "Show that re-encoding a successfully parsed ML-DSA signature recovers every input byte.",
        "证明 ML-DSA 签名通过格式解析后，重新编码可以逐字节还原输入。",
        "rejected at row 0"),
    "lean-ml-kem-ntt": Entry(
        "implementation", "MlKem/Object/Refinement.lean", "product_correct",
        "tests/Smoke.lean", "lake env lean tests/Smoke.lean",
        "Check that the modeled ML-KEM multiplication routine agrees with its polynomial specification.",
        "核对 ML-KEM 乘法的对象代码模型，证明结果符合多项式规格。"),
}

@dataclass(frozen=True)
class Counterexample:
    command: str
    status: int
    signal: str
    en: str
    zh: str

    @property
    def example(self) -> str:
        return shlex.split(self.command)[-1]


COUNTERS = {
    "lean-resharding": Counterexample(
        "lake exe reshard check examples/shifted.json", 1, '"reason":"changed_read"',
        "Every destination has one writer, but the second shard copies the wrong source cells.",
        "每个位置都只写了一次，第二个分片却重复读取了源数据的前半段。"),
    "lean-seq-packing": Counterexample(
        "lake exe packing examples/unmasked-boundary.json", 1, '"expected":-100',
        "The first token of the next sample becomes a training target across the boundary.",
        "下一个样本的首 token 被当作上一个样本的预测目标。"),
    "lean-lora": Counterexample(
        "lake exe lora examples/bad/hidden-weight.json", 1, '"witness_input":["0","0","1"]',
        "The supplied input hides a wrong coefficient. A basis vector exposes it.",
        "给定输入未触及错误权重，换成基向量就能发现。"),
    "lean-wallet-calls": Counterexample(
        "lake exe wallet examples/unsafe-fallback.json", 1, '"reason":"serial_fallback"',
        "A client attempts separate transactions despite a mandatory atomic batch.",
        "调用方要求原子执行，客户端却尝试拆成独立交易。"),
    "lean-erc7683": Counterexample(
        "lake exe intents examples/wrong-recipient.json", 1, '"reason":"invalidTransition"',
        "The amounts balance, but the payment goes to the wrong recipient.",
        "金额平衡，收款人却与订单不符。"),
    "lean-erc-vaults": Counterexample(
        "lake exe vault examples/multi-invalid.json", 2, "inconsistent ERC-7575 entry",
        "The second asset entry advertises a different share token.",
        "第二种资产的入口声明了不同的份额代币。"),
}


ROUTES = {
    "start": Route("Start with a wrong address, then follow a token to an expert",
                   "从读错地址开始，跟着一个 token 找到专家",
                   ("lean-ai-labs", "lean-dlpack", "lean-moe-routing")),
    "finetune": Route("Pack examples, merge a LoRA adapter and reload the checkpoint",
                      "打包样本、合并 LoRA 适配器，再换分片加载权重",
                      ("lean-seq-packing", "lean-lora", "lean-resharding")),
    "release": Route("Follow a checkpoint through conversion, repair and routing",
                     "从权重文件一路读到格式转换、修复与路由",
                     ("lean-safetensors", "lean-mxfp4-convert", "lean-quant-audit", "lean-moe-routing")),
    "ledger": Route("Read wallet traces, orders and share accounting",
                    "从钱包批次读到订单结算、预算与金库份额",
                    ("lean-wallet-calls", "lean-erc7683", "lean-agent-payments", "lean-erc-vaults")),
    "source": Route("Go from finite tables to an implementation proof",
                    "从有限查表读到实现正确性证明",
                    ("lean-crypto-tactics", "lean-ml-dsa-codec", "lean-ml-kem-ntt")),
}


def validate_entries(projects: list[Project]) -> None:
    names = {p.name for p in projects}
    if names != ENTRIES.keys() or len(names) != len(projects):
        raise Failure("the directory and project lock must name exactly the same repositories")
    if {e.topic for e in ENTRIES.values()} != TOPICS.keys():
        raise Failure("unknown or empty topic")
    if {p.name for p in projects if p.group in ("new", "extended")} - COUNTERS.keys():
        raise Failure("each new or extended project needs a counterexample")
    for name, case in COUNTERS.items():
        if (name not in names or not re.fullmatch(r"examples/[a-z0-9/-]+\.json", case.example)
                or case.status <= 0 or not case.signal or not case.en or not case.zh):
            raise Failure(f"incomplete counterexample for {name}")
    for name, entry in ENTRIES.items():
        for path in (entry.proof, entry.example):
            if (not re.fullmatch(r"[A-Za-z0-9._/-]+", path) or path.startswith("/")
                    or ".." in PurePosixPath(path).parts or str(PurePosixPath(path)) != path):
                raise Failure(f"bad directory link in {name}: {path}")
        if not entry.proof.endswith(".lean") or not entry.theorem or not entry.en or not entry.zh:
            raise Failure(f"incomplete directory entry for {name}")
        if not shlex.split(entry.command) or (entry.status != 0 and not entry.signal):
            raise Failure(f"missing command or diagnostic for {name}")
    for key, route in ROUTES.items():
        if (len(set(route.projects)) != len(route.projects) or not route.projects
                or not set(route.projects) <= names or key in TOPICS):
            raise Failure(f"invalid reading route {key}")


def select(projects: list[Project], selectors: list[str]) -> list[Project]:
    """One named route keeps its reading order. Mixed selectors are a union in lock order."""
    if not selectors:
        return projects
    by_name = {p.name: p for p in projects}
    if len(selectors) == 1 and selectors[0] in ROUTES:
        return [by_name[n] for n in ROUTES[selectors[0]].projects]
    selected = set()
    for word in selectors:
        if word in ROUTES:
            selected.update(ROUTES[word].projects)
        elif word in TOPICS:
            selected.update(n for n, e in ENTRIES.items() if e.topic == word)
        elif word in by_name:
            selected.add(word)
        elif word in {p.group for p in projects}:
            selected.update(p.name for p in projects if p.group == word)
        else:
            raise Failure(f"unknown selection: {word}")
    return [p for p in projects if p.name in selected]
