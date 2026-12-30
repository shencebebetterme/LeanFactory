"""Typed changes to the inputs of the compiled witnesses and conclusions."""
from dataclasses import dataclass

from .anchors import ANCHORS
from .industrial import STUDIES
from .projects import HERE
from .peft import one_bit_source
from .refutations import RESULT_PROOFS


@dataclass(frozen=True)
class Control:
    en: str
    zh: str
    edit: str
    target: str = ""
    tactic: str = "decide +kernel"
    extra: str = ""
    audit: str = ""


def wallet_extra(kind):
    experiment = (HERE / f"factory/wallet_{kind}.lean.in").read_text()
    return (HERE / "factory/wallet_control.lean.in").read_text().replace("WALLET_EXPERIMENT", experiment)


def wallet_audit(*, policy=False):
    extra = (",\n    (`FactoryControl.policyFlip, `FactoryControl.flipExecuted, "
             "`FactoryControl.flipFails, false)") if policy else ""
    return (HERE / "factory/wallet_check.lean.in").read_text().replace("POLICY_CASE", extra)


CONTROLS = {
    "lean-collectives": Control(
        "Increment one result on the first rank.", "首个 rank 的一项输出加一。",
        """{ @ with ranks := @.ranks.modify 0 fun r =>
  { r with events := r.events.modify 0 fun e =>
    { e with output := e.output.modify 0 (· + 1) } } }"""),
    "lean-parquet": Control(
        "Skip the all-null group that satisfies IS NULL.", "剪去能命中 IS NULL 的全空行组。",
        "@.modify 1 (fun g => { g with skip := true })"),
    "lean-reorg": Control(
        "Omit a log in the first backfill, leaving a complete later scan.", "首次补扫丢一条日志，保留后续的完整扫描。",
        "@.modify 6 (fun | .scan logs => .scan logs.dropLast | a => a)",
        extra="theorem sameFinal : Reorg.replay changed = Reorg.rebuild blocks := by decide +kernel"),
    "lean-resharding": Control(
        "Flip one bit of one restored second moment.", "翻转一个已恢复二阶矩的一位。",
        """{ @ with loaded := @.loaded.modify 0 fun q =>
  { q with shards := q.shards.modify 0 fun s =>
    { s with cells := s.cells.modify 0 fun c => { c with second := c.second ^^^ 1 } } } }"""),
    "lean-seq-packing": Control(
        "Move one rank's gradient by one grid unit with the loss unchanged.", "只将一个 rank 的梯度改动一个网格单位，保持损失不变。",
        """{ @ with ranks := @.ranks.modify 0 fun r =>
  { r with values := r.values.modify 17 (· + 1) } }""", target="MeasuredReplay.probe"),
    "lean-erc-vaults": Control(
        "Remove the first settlement's logs.", "去掉首笔结算的日志。",
        "@.modify 0 (fun c => { c with logs := [] })"),
    "lean-moe-routing": Control(
        "Increment a restored value after the return exchange.", "将返回交换后恢复的一个值加一。",
        "{ @ with restored := @.restored.modify 0 (· + 1) }",
        extra="""def identityInverse := { Captured.trace with inverse := List.range Captured.trace.inverse.length }

theorem wrongInverse : identityInverse.accept Captured.ranks ≠ true := by decide +kernel

theorem sameRestored :
    identityInverse.restored = identityInverse.work.map (Moe.EP.Trace.read identityInverse.responses) :=
  Captured.restored"""),
    "lean-stablehlo": Control(
        "Admit width 9 by reducing the width step to 1.", "将宽度步长改成 1，使配置允许宽度 9。",
        "{ @ with width := { @.width with step := 1 } }",
        tactic="rw [changed.iff_probes]\n  decide +kernel"),
    "lean-lora": Control(
        "Flip one weight bit at a zero input coordinate. Rebind the decoded weight and show that "
        "the sampled outputs still agree but a basis vector exposes the error.",
        "在输入为零的坐标上翻转一个权重位。同步解码后，实测输出仍一致，基向量却能暴露偏差。",
        "{ @ with candidate := @.candidate.modify 4 (fun w => w.modify 0 (· ^^^ 1)) }",
        extra=(HERE / "factory/peft_control.lean.in").read_text().replace("PEFT_REISSUE", one_bit_source()),
        audit=(HERE / "factory/peft_check.lean.in").read_text()),
    "lean-wallet-calls": Control(
        "Move a log to the next frame with all receipts fixed. Recheck its position and owner.",
        "保留全部收据，把一条日志移到下一帧，复核日志位置与所属调用。",
        """{ @ with transactions := @.transactions.modify 0 fun tx =>
  let logs := (tx.children.take 1).flatMap (fun a : Wallet.Evm.Action => a.frame.logs)
  let xs := tx.children.modify 0 fun a => { a with frame := { a.frame with logs := [] } }
  { tx with children := xs.modify 1 fun a =>
    { a with frame := { a.frame with logs := logs ++ a.frame.logs } } } }""",
        tactic="""intro h
  exact absurd (Wallet.Evm.Capture.valid_iff.mp h).2.2.2.2.2.2.1 (by decide +kernel)""",
        extra=wallet_extra("native"), audit=wallet_audit()),
    "lean-erc7683": Control(
        "Duplicate the final refund event.", "重复最后的退款事件。",
        "{ @ with events := @.events ++ @.events.drop 3 }",
        extra="""theorem duplicateStops : Intents.run changed.order .funded changed.events = none :=
  by decide +kernel

def swapped := { ConcreteIntent.observed with
  response := { ConcreteIntent.observed.response with value := ConcreteIntent.observed.response.value ^^^ 1 } }

theorem changedResponse : Intents.checkWith Intents.ABI.pack swapped ≠ Intents.Verdict.accepted :=
  by decide +kernel

theorem retainedAccounting : Intents.PrefixAccounting swapped.order swapped.events :=
  ConcreteIntent.every_prefix"""),
    "lean-ai-labs": Control(
        "Change a gradient while preserving the forward result.", "改变梯度，保留前向结果。",
        "{ @ with observed := @.observed.modify 0 (· + 1) }"),
    "lean-apache-arrow": Control(
        "Reverse the observed take indices.", "反转实际的重排索引。",
        "@.reverse"),
    "lean-safetensors": Control(
        "Increment the first projection's stated ideal-policy change count.", "首个投影的理想策略变化计数加一。",
        "@.modify 0 (fun s => { s with ideal := s.ideal + 1 })"),
    "lean-dlpack": Control(
        "Move just the receiving view by two bytes.", "仅将接收视图偏移两字节。",
        "{ @ with received := { @.received with dataOffset := @.received.dataOffset + 2 } }"),
    "lean-mxfp4-convert": Control(
        "Flip a destination scale bit.", "翻转目标尺度的一位。",
        "{ @ with scales := @.scales ^^^ 1 }",
        tactic="""exact ModelConversion.Literal.rejected CheckedPair.dims CheckedPair.src changed
    .scales ⟨0, by decide⟩ (some ⟨0, by decide⟩) 122 123
    (by decide +kernel) (by decide) (by decide +kernel) (by decide +kernel)"""),
    "lean-microscaling": Control(
        "Flip the second prefix's low bit while keeping the final word.", "仅翻转第二段前缀的末位，最终字不变。",
        "{ @ with blocks := @.blocks.modify 1 (fun b => { b with word := b.word ^^^ 1 }) }"),
    "lean-quantization": Control(
        "Change one optimized output only.", "只改一个优化后输出。",
        "{ @ with enabled := @.enabled.modify 0 (· + 1) }"),
    "lean-quant-audit": Control(
        "Increment one observed CPU output.", "一个 CPU 实测输出加一。",
        """{ @ with outputs := @.outputs.modify 0 fun o =>
  (o.1, o.2.modify 0 (fun r => r.modify 0 (· + 1))) }"""),
    "lean-agent-payments": Control(
        "Claim an extra permission in the report.", "把报告中的许可数加一。",
        "{ @ with permits := @.permits + 1 }"),
    "lean-eth-requests": Control(
        "Truncate the first payload by one byte.", "首个载荷截短一字节。",
        "@.modify 0 List.dropLast"),
    "lean-crypto-tactics": Control(
        "Read lane 9 twice in the shuffle.", "洗牌时重复读取第 9 号通道。",
        "@.modify 0 (fun _ => 9)"),
    "lean-ml-dsa-codec": Control(
        "Drop the final byte of a public serialized signature.", "移除公开签名序列的最后一字节。",
        "@.dropLast"),
    "lean-ml-kem-ntt": Control(
        "Drop the final byte of a public encoding.", "移除公开编码的最后一字节。",
        "@.dropLast"),
}


for name, study in STUDIES.items():
    CONTROLS[name] = Control(*study.intervention, study.edit)


def control_source(name):
    return template(CONTROLS[name], ANCHORS[name], RESULT_PROOFS[name])


def template(step, anchor, proof):
    target = step.target or anchor.record
    return ((HERE / "factory/control.lean.in").read_text()
            .replace("WITNESS_NAME", anchor.witness)
            .replace("RESULT_NAME", anchor.result)
            .replace("RESULT_PROOF", proof)
            .replace("EDIT_TARGET", target)
            .replace("EDIT_VALUE", step.edit.replace("@", target))
            .replace("EDIT_PROOF", step.tactic)
            .replace("EDIT_EXTRA", step.extra))


def intervention_check(step, anchor):
    checks = (HERE / "factory/intervention.lean.in").read_text() + step.audit
    return (checks
            .replace("EDIT_TARGET", step.target or anchor.record)
            .replace("RESULT_NAME", anchor.result)
            .replace("WITNESS_NAME", anchor.witness))
