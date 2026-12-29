"""Typed changes for the supplemental profiles, including actual faulty CPU runs."""
from .controls import CONTROLS, RESULT_PROOFS, Control, wallet_audit, wallet_extra
from .projects import Failure
from .pair_cases import PAIRS

# Use the negative capture itself. The fixed input grids in MiniGPU,
# MiniFloat and MiniCompiler are part of their Lean definitions.
NEGATIVES = {
    "MiniGPU": ("Use row-major reads.", "按行读取。",
                "exact fun h => refuted ((h MiniGPU.tiled).mpr rfl)", ""),
    "MiniTensor": ("Transpose the observed basis output.", "转置实测基向量输出。",
                   """intro h
  exact absurd (congrFun (h (MiniTensor.basis 0)) 1) (by decide +kernel)""",
                   "changed.storage = @.storage"),
    "MiniFloat": ("Round after perturbing each magnitude.", "幅值扰动后再舍入。",
                  """intro h
  obtain ⟨m, code, nearest⟩ := h false 2
  have bounds := nearest .m0
  cases m <;> revert code bounds <;> decide +kernel""", ""),
    "MiniCompiler": ("Use an arithmetic shift.", "使用算术右移。",
                     """intro h
  have wrong := h (-127) (by decide) (by decide)
  exact absurd wrong (by decide +kernel)""", ""),
    "MiniCollectives": ("Use stride two with the same final sums.", "保持最终和不变，使用步长二。",
                        """intro h
  exact absurd (h.1 1 0) (by decide +kernel)""",
                        "changed.inputs = @.inputs ∧ changed.reference = @.reference ∧ "
                        "changed.totals[3] = @.totals[3]"),
    "MiniAttention": ("Omit the cross-chunk rescaling.", "遗漏跨分块重缩放。",
                      "exact fun h => absurd h.1 (by decide +kernel)",
                      "changed.cap = @.cap ∧ changed.first = @.first ∧ changed.second = @.second ∧ "
                      "changed.a = @.a ∧ changed.b = @.b"),
    "MiniKVCache": ("Write the shared page in place.", "原地改写共享页。",
                    """intro h
  exact absurd (congrFun (h.2 1 (by decide)) 1) (by decide +kernel)""",
                    "changed.before = @.before ∧ changed.write = @.write"),
}

ROW_EDIT = "{ @ with cells := @.cells.modify 0 fun c => { c with observed := c.observed ^^^ 1 } }"
ROW = Control("Flip bit 0 of the first ONNX byte.", "翻转首个 ONNX 字节的最低位。", ROW_EDIT,
              tactic="""intro h
  have obs := (changed.cell h changed.cells[0] (List.getElem_mem _)).2.2.1
  exact absurd obs (by decide +kernel)""")
VIEM = Control(
    "Revert the last transaction at status 600. Check the committed slots and the opposite retry decision.",
    "保留状态码 600，让末笔交易回滚，复核提交位置和相反的重试决策。",
    """{ @ with transactions := @.transactions.modify 2 fun tx =>
  let receipt := { tx.receipt with ok := false, logs := [] }
  { tx with receipt := receipt, root := { tx.root with ok := false } } }""",
    extra=wallet_extra("viem"), audit=wallet_audit(policy=True))
EDITS = {
    "wallet": Control(
        "Omit the last call index with polls and receipts fixed. Recheck confirmation and transaction attribution.",
        "保留轮询和收据，省略末次调用的编号，复核确认状态与交易归属。",
        """{ @ with trace := { @.trace with journal := @.trace.journal.modify 0 fun row =>
  { row with callIndices := row.callIndices.dropLast } } }""",
        extra=wallet_extra("recording"), audit=wallet_audit()),
    "viem-allowed": VIEM, "viem-blocked": VIEM,
    "encode": Control("Shorten the first encoded request.", "截短第一组编码请求。", "@.modify 0 List.dropLast"),
    "produce": Control("Discard the pending consolidation.", "丢弃等待中的合并请求。",
                       "{ @ with consolidations := [] }"),
    "queues": Control("Add one to the first withdrawal excess.", "将首块的提款超额值加一。",
                      """{ @ with blocks := @.blocks.modify 0 fun f =>
  { f with withdrawals := { f.withdrawals with nextExcess := f.withdrawals.nextExcess + 1 } } }"""),
    "qwen": ROW, "qwen-wide": ROW, "row-words": Control("Flip the first scale bit in the destination tile.", "翻转目标分块的首个尺度位。",
                         "{ @ with scales := fun i => if i = 0 then @.scales i ^^^ 1 else @.scales i }",
                         tactic=CONTROLS["lean-mxfp4-convert"].tactic.replace("Literal", "Image")),
}

DECISION = """intro h
  exact absurd (congrArg Wallet.Trace.Decision.transactionByCall h.2) (by decide +kernel)"""
VIEM_DECISION = """intro h
  exact absurd (congrArg Wallet.Evm.FallbackRun.Decision.observedCommitted h.2) (by decide +kernel)"""
REFUTE = {
    "wallet": DECISION,
    "viem-allowed": VIEM_DECISION,
    "viem-blocked": VIEM_DECISION,
    "encode": "exact fun h => different (h.2.1.symm.trans certified.2.1)",
    "produce": """intro h
  obtain ⟨_, _, _, _, _, _, _, _, tail, _⟩ := h
  exact absurd tail (by decide +kernel)""",
    "queues": """intro h
  have fee := h.1.1.1.2.2.2.2.2.2.2.1
  exact absurd fee (by decide +kernel)""",
    "qwen": "exact fun h => absurd h.1 (by decide +kernel)",
    "qwen-wide": "exact fun h => absurd h.1 (by decide +kernel)",
    "row-words": RESULT_PROOFS["lean-mxfp4-convert"].replace("Literal.", "Image."),
}


def control(label):
    if label in PAIRS:
        return PAIRS[label].edit, PAIRS[label].refute
    if label in NEGATIVES:
        en, zh, proof, held = NEGATIVES[label]
        same = ""
        if held:
            retained = held.replace("@", "Observed.sample")
            values = ["rfl"] * (1 + held.count(" ∧ "))
            evidence = "rfl" if len(values) == 1 else "⟨" + ", ".join(values) + "⟩"
            same = f"theorem heldFixed : {retained} := {evidence}"
        edit = Control(en, zh, "Fault.sample", tactic="exact Fault.rejected", extra=same)
        return edit, proof
    return EDITS[label], REFUTE[label]


def include_observation(original, negative):
    if negative is None:
        return original
    text = negative.decode()
    if text.count("namespace Observed\n") != 1 or text.count("end Observed\n") != 1:
        raise Failure("expected one generated rejection namespace")
    fault = text.replace("namespace Observed\n", "namespace Fault\n").replace("end Observed\n", "end Fault\n")
    return original.replace("import FactoryReplay\n", "import FactoryReplay\n" + fault)
