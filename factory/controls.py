"""One typed intervention per certificate, after parsing and before the CLI verdict."""
from dataclasses import dataclass

from .anchors import ANCHORS
from .projects import HERE
from .refutations import RESULT_PROOFS


@dataclass(frozen=True)
class Control:
    en: str
    zh: str
    edit: str
    target: str = ""
    tactic: str = "decide +kernel"
    extra: str = ""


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
        "Flip one stored bit in the merged projection.", "翻转合并后实存权重的一位。",
        "{ @ with candidate := @.candidate.modify 0 (fun w => w.modify 0 (· ^^^ 1)) }"),
    "lean-wallet-calls": Control(
        "Set gas use on the first mined receipt to zero.", "将首份已打包交易收据的耗气量改为零。",
        "{ @ with transactions := @.transactions.modify 0 (fun tx => { tx with receipt := { tx.receipt with gasUsed := 0 } }) }"),
    "lean-erc7683": Control(
        "Duplicate the final refund event.", "重复最后的退款事件。",
        "{ @ with events := @.events ++ @.events.drop 3 }",
        extra="""def swapped := { ConcreteIntent.observed with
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
    return ((HERE / "factory/intervention.lean.in").read_text()
            .replace("EDIT_TARGET", step.target or anchor.record)
            .replace("RESULT_NAME", anchor.result)
            .replace("WITNESS_NAME", anchor.witness))
