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
    "lean-reorg": Entry(
        "web3", "Reorg/Model.lean", "recovery",
        "examples/fork-replay.json", ".lake/build/bin/reorg examples/fork-replay.json",
        "Replay a fork, duplicate deliveries and a backfill. Compare the index with a rebuild from canonical logs.",
        "重放链分叉、重复通知和断线补扫，将增量索引与规范链日志全量重建结果逐条比对。",
        '"indexed":3'),
    "lean-parquet": Entry(
        "data", "Parquet.lean", "accepted_preserves_scan",
        "examples/midnight-safe.json", ".lake/build/bin/parquet-prune examples/midnight-safe.json",
        "Check Parquet row group pruning under SQL null semantics. A timestamp range crosses midnight.",
        "按 SQL 三值逻辑检查 Parquet 行组剪枝，重放时间戳跨午夜时的漏行案例。",
        '"accepted":true'),
    "lean-collectives": Entry(
        "training", "Collectives.lean", "accepted_transfer",
        "examples/gloo.json", ".lake/build/bin/collectives examples/gloo.json",
        "Check six Gloo operations across three ranks, including uneven AllToAll splits and per-element delivery.",
        "重放三个进程的六种 Gloo 通信，检查不等长 AllToAll 切分与逐元素传输。",
        '"rounds":6'),
    "lean-ai-labs": Entry(
        "training", "MiniGPU/LowerBound.lean", "need_nine",
        "MiniGPU/Demo.lean", "lake exe academy MiniGPU",
        "Eight short labs. See why 512 GPU addresses need at least nine binary probes.",
        "八个教学实验。从 512 个 GPU 地址入手，证明至少需要九组二值探针。",
        "different_addresses = 504"),
    "lean-seq-packing": Entry(
        "training", "Packing/Accumulation.lean", "normalized",
        "examples/ddp.json", "lake exe window examples/ddp.json",
        "Check TRL packing, Llama attention isolation and shifted supervision. Compare DDP loss and gradients.",
        "检查 TRL 打包、Llama 注意力隔离和移位监督，核对 DDP 窗口的损失与梯度归一化。",
        '"global_count":5'),
    "lean-lora": Entry(
        "training", "Lora/Merge.lean", "accepts_iff_all_inputs",
        "examples/conv1d/case.json", "lake exe lora examples/conv1d/case.json",
        "Check a PEFT LoRA merge in either weight layout. Exact outputs agree, but the FP16 example gives 6144 vs 6148.",
        "检查两种权重布局下的 PEFT LoRA 合并。精确算术下输出等价，FP16 样例却得到 6144 和 6148。",
        '"scale":"3/2"'),
    "lean-resharding": Entry(
        "training", "Reshard/Optimizer.lean", "next_step",
        "examples/optimizer/adam.json", ".lake/build/bin/resume check examples/optimizer/adam.json",
        "Check Hugging Face index routes and PyTorch DCP restore bytes. Match AdamW state by parameter name.",
        "核对 Hugging Face 索引和 PyTorch DCP 恢复的每个字节，再按参数名检查 AdamW 状态。",
        '"valid":true'),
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
        "inference", "StableHLO/Profile.lean", "Request.inputs",
        "examples/profile/aligned.json", "python3 tools/check_profile.py examples/profile/aligned.json",
        "Check that a deployment profile implies symbolic reshape, slice and broadcast constraints from a JAX export.",
        "核对部署形状范围与步长能否保证 JAX 导出的符号 reshape、slice 和 broadcast 约束。",
        'preserved'),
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
        "inference", "Moe/Parallel.lean", "combined_exact",
        "examples/ep.json", "lake exe moe --ep examples/ep.json examples/ep-transport.json",
        "Trace expert jobs through two Gloo AllToAll calls, undo the permutation and compare weighted outputs with a single-rank reference.",
        "追踪两次 Gloo AllToAll 的专家任务，逆置换后将加权输出与单进程参考结果比较。",
        '"valid":true'),
    "lean-wallet-calls": Entry(
        "web3", "Wallet/Audit.lean", "confirmed_attribution",
        "examples/atomic.json", "lake exe wallet examples/atomic.json",
        "Check EIP-5792 capabilities, atomicRequired and fallback. Trace viem requests to Anvil calls, logs and rollbacks.",
        "核对 EIP-5792 能力协商、atomicRequired 与降级条件，追踪 viem 请求在 Anvil 中的执行、日志和回滚。",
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
        "web3", "Vault/Accrual/Ledger.lean", "every_frame",
        "examples/accrual.evm.json", ".lake/build/bin/vault examples/accrual.evm.json",
        "Replay an EVM vault policy for interest, management fees and performance fees. Check conservation and the high-water mark.",
        "重放本地 EVM 金库的计息、管理费和业绩费策略，核对守恒与高水位。",
        '"checked":8'),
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
    "lean-stablehlo": Counterexample(
        "python3 tools/check_profile.py examples/profile/dense.json", 1, 'rejected',
        "The dense profile admits a shape outside the export guards.",
        "连续取值的部署范围允许不满足导出约束的形状。"),
    "lean-moe-routing": Counterexample(
        "lake exe moe --ep examples/ep.json examples/ep-transport-bad.json", 1, 'transport',
        "The exchange disagrees with the expected expert jobs or responses.",
        "通信记录与应分发的任务或返回的专家结果不一致。"),
    "lean-reorg": Counterexample(
        ".lake/build/bin/reorg examples/missing-backfill.json", 1, '"firstDifference":2',
        "An interrupted backfill misses the third canonical log.",
        "断线后的补扫漏掉了第三条规范链日志。"),
    "lean-parquet": Counterexample(
        ".lake/build/bin/parquet-prune examples/midnight-unsafe.json", 1, '"lost":[[0,1]]',
        "Casting the timestamp bounds to time of day hides the midnight match.",
        "只转换时间戳上下界会漏掉午夜的匹配行。"),
    "lean-collectives": Counterexample(
        ".lake/build/bin/collectives examples/bad-split.json", 1, 'send/recv count',
        "The sender and receiver disagree on the size of one transfer.",
        "同一条传输的收发两端记录了不同的元素数。"),
    "lean-resharding": Counterexample(
        ".lake/build/bin/resume check examples/optimizer/positional.json", 1, 'optimizer state came from',
        "Positional loading swaps the states of equal-shaped parameters.",
        "按位置加载时，同形参数的优化器状态被互换。"),
    "lean-seq-packing": Counterexample(
        "lake exe window examples/local-mean.json", 1, 'denominator',
        "A local mean gives the wrong weight to ranks with fewer supervised tokens.",
        "按本地均值计算使监督 token 较少的进程权重偏高。"),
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
        ".lake/build/bin/vault examples/accrual-invalid.json", 1, '"mismatch":3',
        "The reported accounting differs from the policy at step index 3.",
        "下标为 3 的会计记录不符合计费策略。"),
}


# Preserve the original examples and add a second checked run at the same revision.
INTEGRATIONS = {
    "lean-resharding": (
        Entry("training", "Reshard/Dense.lean", "verify_byte", "examples/hf/restore.json",
              ".lake/build/bin/reshard restore examples/hf/restore.json examples/hf/model.safetensors.index.json",
              "Follow a rank-local PyTorch DTensor value to a byte of a Hugging Face shard.",
              "把 PyTorch DTensor 的进程局部值追溯到 Hugging Face 分片里的具体字节。",
              '"values_checked":85'),
        Counterexample(".lake/build/bin/reshard restore examples/hf/restore.json examples/hf/swapped.index.json",
                       1, '"reason":"index_mismatch"',
                       "The reader still loads the weights after two index entries trade files.",
                       "索引把两项权重指向了对方的文件，读取器依然能恢复原值。")),
    "lean-seq-packing": (
        Entry("training", "Packing/SFT/Objective.lean", "objective_equivalence", "examples/sft/trl.json",
              ".lake/build/bin/packing --sft examples/sft/trl.json",
              "Replay TRL packing, assistant labels and shifted targets across three bins.",
              "重放 TRL 打包、助手掩码和标签移位，核对三个窗口各自的监督项。",
              '"bin_supervised":[4,3,0]'),
        Counterexample(".lake/build/bin/packing --sft examples/sft/all-ones.json",
                       1, '"field":"trace.first_key"',
                       "An all-ones mask lets position 6 attend to the previous sample.",
                       "全 1 掩码让位置 6 看到了前一条样本。")),
    "lean-wallet-calls": (
        Entry("web3", "Wallet/Evm.lean", "confirmed_atomic", "examples/evm/atomic.json",
              ".lake/build/bin/wallet --evm examples/evm/atomic.json",
              "Bind viem requests to Anvil Multicall frames and four logs, including identical calls.",
              "核对 viem 请求、Anvil 的 Multicall 执行帧及四条日志，区分内容相同的调用。",
              '"logOwners":[0,0,1,1]'),
        Counterexample(".lake/build/bin/wallet --evm examples/evm/mismatch.json",
                       1, '"reason":"calldata"',
                       "The request changed while its receipt and journal stayed the same.",
                       "回执和执行日志保持不变，请求数据却被改写。")),
}

ROUTES = {
    "replay": Route("Recheck a packed Llama batch and a local ERC-20 delivery",
                    "重放 Llama 打包训练和本地 ERC-20 交付",
                    ("lean-lora", "lean-safetensors", "lean-resharding", "lean-seq-packing",
                     "lean-wallet-calls", "lean-erc7683")),
    "parallel": Route("From gradient normalization to expert dispatch and return",
                      "从梯度归一化读到专家分发与回传",
                      ("lean-seq-packing", "lean-collectives", "lean-moe-routing")),
    "scan": Route("Check row group pruning and then match results by ID",
                  "先核对行组剪枝，再按 ID 比较查询结果",
                  ("lean-parquet", "lean-apache-arrow")),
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
                    ("lean-wallet-calls", "lean-erc7683", "lean-agent-payments", "lean-reorg", "lean-erc-vaults")),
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
    for name, (extra, _) in INTEGRATIONS.items():
        if name not in names or extra.topic != ENTRIES[name].topic or not extra.signal:
            raise Failure(f"inconsistent integration for {name}")
    cases = list(COUNTERS.items()) + [(name, bad) for name, (_, bad) in INTEGRATIONS.items()]
    for name, case in cases:
        if (name not in names or not shlex.split(case.command)
                or not re.fullmatch(r"examples/(?:[a-z0-9_-]+/)*[a-z0-9_-]+(?:\.[a-z0-9_-]+)*\.json",
                                    case.example)
                or case.status <= 0 or not case.signal or not case.en or not case.zh):
            raise Failure(f"incomplete counterexample for {name}")
    entries = list(ENTRIES.items()) + [(name, extra) for name, (extra, _) in INTEGRATIONS.items()]
    for name, entry in entries:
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
