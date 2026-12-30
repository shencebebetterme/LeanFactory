"""Independent runtime observations and the typed interventions they motivate."""
from .anchors import ANCHORS, link
from .controls import CONTROLS, Control
from .industrial import REJECT, STUDIES, VERIFY
from .industrial_observations import OBSERVED
from .paired import Pair


def ex(*names: str):
    return tuple("examples/" + name + ".json" for name in names)


def by_field(field):
    return f"intro h\n  exact absurd (congrArg (fun x => x.{field}) h) (by decide +kernel)"


GROUPS = dict(verified=True, rows=21, groups=7)
RESTORE = dict(cells=17, dropout_bits=40, optimizer_valid=True, parameters=4, rng_bytes=5056, samples=8)
MIXED = dict(active=2, rows=6, adapters=2, checks=118, outputs=60, base_rows=2, output_mismatches=0)
LIFETIME = dict(adoptions=1, aliases=2, copies=1, events=19, reads=4, refusals=1, releases=3, sessions=3,
                word_mismatches=0)
CUSTODY = dict(checked=21, logs=28, posted="115", prefixes=22, reverts=4, valid=True)

OVERLAP = dict(ranks=3, groups=3, calls=6, syncs=6, submits=6)
OVERLAP_FIRST = [[0, 0], [1, 0], [2, 0], [2, 1], [1, 1], [0, 1]]
OVERLAP_SECOND = [[1, 0], [2, 0], [0, 0], [0, 1], [1, 1], [2, 1]]

BATCH = ex("batch/interleaved", "batch/alternate", "batch/reused", "batch/swapped", "batch/stale",
           "pools/stale-credit", "pools/actual-credit", "pools/late-credit", "pools/refund-credit", "pools/other-chain")

PIXELS = dict(accepted=True, shuffles=16, pack_origin_errors=0, unpack_origin_errors=0,
              packed_errors=0, decoded_errors=0, restored_errors=0, round_trip_origin_errors=0)

PAIRS = {
    "groups": Pair(
        "lean-parquet", "python3 -S scripts/groups.py", *ex("groups-safe", "groups-alt", "groups-unsafe"),
        '"lost": [3]', link("GroupReplay", "result", "sample", "checked", "Parquet.Multi.sound"),
        dict(GROUPS, accepted=True, full=[3, 9, 10, 16], hits=[3, 9, 10, 16], kept=[1, 3, 5],
             lost=[], scanRows=11, unjustified=[]),
        dict(GROUPS, accepted=True, full=[12, 15], hits=[12, 15], kept=[1, 3, 4, 5], lost=[],
             scanRows=14, unjustified=[]),
        dict(GROUPS, accepted=False, full=[3, 9, 10, 16], hits=[9, 10, 16], kept=[3, 4, 5],
             lost=[3], lostLocal=[[1, 1]], scanRows=11, unjustified=[1]),
        "{python} scripts/capture_groups.py {out}",
        "Compare DataFusion leaf rows with the ordered full scan for one timestamp filter. Two plans "
        "keep three groups and read 11 rows, yet one loses row 3. Leaf execution is measured separately.",
        "对照时间戳过滤下的 DataFusion 叶节点记录和有序全表结果。两个计划都保留三组、扫描 11 行，其中一个漏掉行号 3。叶节点单独执行采集。",
        Control("Replace group 1 with group 4 of equal size, preserving both scan counters.",
                "用等长的第 4 组替换第 1 组，保持两项扫描计数不变。",
                """let kept := [3, 4, 5]
  let scan := Parquet.Multi.materialize kept @.groups
  { @ with kept, scan, hits := (Parquet.Multi.filterSQL @.query @.query.guard scan).map Prod.fst }""",
                extra="""theorem countsStillAgree :
    changed.coherent = true ∧ changed.leaf = GroupReplay.sample.leaf ∧
    changed.filtered = GroupReplay.sample.filtered ∧ changed.lost = [3] := by decide +kernel"""),
        "exact fun h => absurd h.1 (by decide +kernel)", captures=("examples/groups.parquet",),
        distinct=by_field("kept"),
        deny="exact fun h => FactoryFault.GroupReplay.lostRows h.1"),
    "continuation": Pair(
        "lean-resharding", "python3 -S scripts/continuation.py",
        *ex("continuation/replay", "continuation/reseeded", "continuation/rng-drift"),
        "CPU RNG state mismatch",
        link("ContinuationReplay", "result", "sample", "checked", "Reshard.Continuation.continuation"),
        dict(RESTORE, valid=True, steps=3, first_weight_mismatch=None, theorem="ContinuationReplay.result"),
        dict(RESTORE, valid=True, steps=2, first_weight_mismatch=None, theorem="ContinuationReplay.result"),
        dict(RESTORE, valid=False, steps=3, first_weight_mismatch=1, detail="CPU RNG state mismatch",
             theorem="ContinuationReplay.rejected"),
        "{python} scripts/continuation_capture.py --out {out}",
        "Resume a materialized sampler, CPU dropout, StepLR and AdamW under shared deterministic operations. "
        "One stray random draw changes all 17 updated values on the first step.",
        "在共同的确定性运算假设下恢复固定的采样顺序、CPU dropout、StepLR 和 AdamW。多抽一次随机数就改变首步全部 17 个更新值。",
        Control("Reset the sampler cursor while keeping the named AdamW checkpoint.",
                "参数和 AdamW 状态保持不变，只重置采样游标。",
                "{ @ with restored := { @.restored with cursor := 0 } }",
                extra="theorem named : Reshard.Optimizer.check changed.optimizer = true := by decide +kernel"),
        """intro h
  have ids := congrArg (fun xs : List Reshard.Continuation.Outcome => xs.map (·.batch.ids))
    (h ⟨⟨id, id, id, 1, Nat.add, Nat.sub, Nat.mul, Nat.div, id, Nat.pow⟩,
        fun g n => (List.replicate n 1, g), fun _ _ => 0, fun _ _ _ _ => 0⟩ 1)
  exact absurd ids (by decide +kernel)""",
        distinct=by_field("saved.order"),
        captures=ex("continuation/cursor", "continuation/order", "continuation/scheduler"),
        deny="""intro h
  let e : Reshard.Continuation.Engine :=
    ⟨⟨id, id, id, 1, Nat.add, Nat.sub, Nat.mul, Nat.div, id, Nat.pow⟩,
     fun g n => (List.replicate n 1, g), fun _ _ => 0, fun _ _ _ _ => 0⟩
  exact FactoryFault.ContinuationReplay.divergingRun e (h _ 1)"""),
    "mixed": Pair(
        "lean-lora", "python3 -S scripts/verify_mixed.py", *ex("mixed", "mixed-reversed", "mixed-bad"),
        "routing mismatch", link("Observed", "conclusion", "sample", "checked", "Lora.Mixed.sound"),
        dict(MIXED, accepted=True, differences=0, route_mismatches=0),
        dict(MIXED, accepted=True, differences=0, route_mismatches=0),
        dict(MIXED, accepted=False, differences=2, route_mismatches=2,
             probe=dict(actual="3/2", basis=0, expected="7/2", output=0, path="mixed", row=0)),
        "{python} scripts/capture_mixed.py --out {out}",
        "Check PEFT mixed adapters and the active stack on one linear layer. Two misrouted rows preserve "
        "all 60 measured outputs. A basis input separates the rational maps, giving 3/2 versus 7/2.",
        "检查单层 PEFT 混批和多适配器合并。两行错派仍保留全部 60 个实测输出，换成基向量后有理数映射分别给出 3/2 与 7/2。",
        Control("Swap the first two adapter assignments without changing the observations.",
                "互换前两行的适配器，保持观测输出不变。",
                """{ @ with
  dispatched := fun j => if j = 0 then @.dispatched 1 else if j = 1 then @.dispatched 0 else @.dispatched j
  dispatchNames := fun j => if j = 0 then @.dispatchNames 1 else if j = 1 then @.dispatchNames 0 else @.dispatchNames j }""",
                extra="""theorem heldFixed :
    changed.inputs = Observed.sample.inputs ∧ changed.mixed = Observed.sample.mixed ∧
    changed.isolated = Observed.sample.isolated ∧ changed.bank = Observed.sample.bank :=
  ⟨rfl, rfl, rfl, rfl⟩"""),
        "intro h\n  exact absurd (congrFun (h.1 0 (Lora.basis 0)) 0) (by decide +kernel)",
        captures=ex("mixed-partial"), distinct=by_field("activeNames"),
        deny="exact FactoryFault.Observed.counterexample"),
    "receipt-window": Pair(
        "lean-reorg", "python3 -S scripts/receipts.py",
        *ex("receipt-window", "receipt-narrow", "receipt-collision"), "receipt_log_index",
        link("ReceiptReplay", "result", "sample", "checked", "Reorg.Receipts.audit_sound"),
        dict(valid=True, blocks=4, transactions=4, receipts=4, reverted=1, receiptLogs=9, matched=4,
             observed=4, fromBlock=4, toBlock=7, chainId=31337),
        dict(valid=True, blocks=2, transactions=2, receipts=2, reverted=0, receiptLogs=6, matched=1,
             observed=1, fromBlock=6, toBlock=7, chainId=31337),
        dict(valid=False, reason="receipt_log_index", matched=6, observed=6, firstDifference=3,
             detail=dict(block=5, transaction=1, receiptLogIndex=0, expectedLogIndex=3)),
        "node scripts/capture-receipts.mjs {out}",
        "Rebuild a filtered log window from complete transaction lists and receipts. For the second transaction "
        "in a Ganache block the receipt gives log indices 0–2 where the range query returns 3–5.",
        "从完整交易列表和收据重建过滤日志。Ganache 同一区块第二笔交易的收据给出编号 0–2，区间查询返回 3–5。",
        Control("Drop the reverted transaction's log-free receipt.", "删除执行回退交易的无日志收据。",
                """{ @ with blocks := @.blocks.modify 1 fun b =>
  { b with receipts := b.receipts.dropLast } }""",
                extra="""theorem sameIndex : changed.observed = ReceiptReplay.sample.observed ∧
    changed.index = ReceiptReplay.sample.index := ⟨rfl, rfl⟩"""),
        """intro h
  have complete := h.coverage changed.blocks[1] (List.getElem_mem _)
  obtain ⟨r, slot⟩ := complete.forward 1 changed.blocks[1].transactions[1] rfl
  have impossible : none = some r := slot.located
  contradiction""", distinct=by_field("query.first"), captures=ex("receipt-stale", "receipt-omission"),
        deny="exact FactoryFault.ReceiptReplay.inconsistent"),
    "lifetime": Pair(
        "lean-dlpack", "python3 -S tools/check_lifetime.py",
        *ex("lifetime/numpy", "lifetime/numpy-alt", "lifetime/numpy-bad"), "copy_aliases_parent",
        link("Observed", "conclusion", "sample", "checked", "DLPack.Lifetime.sound"),
        dict(LIFETIME, valid=True, reads_after_release=2, callback_indices=[[8], [1], [2]]),
        dict(LIFETIME, valid=True, reads_after_release=2, callback_indices=[[7], [1], [2]]),
        dict(LIFETIME, valid=False, reads_after_release=0, callback_indices=[[13], [1], [2]],
             session=0, index=2, error="copy_aliases_parent"),
        "{python} tools/capture_lifetime.py --out {out}",
        "Follow serial DLPack adoption, discard and refusal on NumPy CPU. Returning a view for a copy "
        "delays the callback from event 8 to 13 even though all 16 words and the total of three callbacks agree.",
        "跟踪 NumPy CPU 顺序接管、丢弃和拒收 DLPack。用视图代替复制会把回调从事件 8 推迟到 13，16 个读数和三次回调总数都不变。",
        Control("Move the callback ahead of the last borrowed handle's release.",
                "将回调提前到最后一个借用句柄丢弃之前。",
                "@.modify 0 fun t => { t with events := t.events.take 7 ++ [.release, .drop ⟨1, 0⟩] ++ t.events.drop 9 }",
                extra="""def snapshots (t : DLPack.Lifetime.Trace) :=
  t.events.filterMap (fun | .read h ws => some (h, ws) | _ => none)

theorem sameReads : snapshots changed[0] = snapshots Observed.sample[0] := by decide +kernel

theorem sameCount : changed[0].events.count .release = Observed.sample[0].events.count .release :=
  by decide +kernel"""),
        """intro h
  have dropped := (h changed[0] (List.getElem_mem _)).noEarly
    (changed[0].events.take 7) (changed[0].events.drop 8) (by decide +kernel)
    ⟨1, 0⟩ (by decide +kernel) rfl
  exact absurd dropped (by decide +kernel)""",
        deny="exact FactoryFault.Observed.conclusion"),
    "workers": Pair(
        "lean-moe-routing", "python3 -S scripts/workers.py", *ex("workers", "workers-alt", "workers-bad"),
        "worker_input", link("WorkerReplay", "result", "sample", "checked", "Moe.Workers.Trace.sound"),
        dict(accepted=True, error=None, ranks=2, experts=4, tokens=4, jobs=8, topK=2, features=3, hidden=2,
             combined=[4, 97, -1, 180], restored=[-3, 2, -19, 21, 32, -11, -36, 36]),
        dict(accepted=True, error=None, ranks=2, experts=4, tokens=3, jobs=3, topK=1, features=2, hidden=3,
             combined=[-136, 12, -8], restored=[-34, -6, -4]),
        dict(accepted=False, error="worker_input", ranks=2, experts=4, tokens=4, jobs=8, topK=2,
             detail=dict(rank=1, localExpert=0, slot=1, component=0, job=5, offset=1, expected=-2, observed=-1),
             features=3, hidden=2, combined=[4, 97, -1, 180], restored=[-3, 2, -19, 21, 32, -11, -36, 36]),
        "{python} scripts/capture_workers.py --extended --export {out}",
        "Check each expert's local inputs, weights and ReLU activations against an integer reference. "
        "A wrong read survives three Gloo exchanges and leaves every combined value unchanged.",
        "逐一核对专家读取的输入、本地权重和 ReLU 激活与整数参考实现。一次错读能通过三轮 Gloo 通信，所有合并值仍相同。",
        Control("Increase one input of job 5 by one before the worker MLP.",
                "任务 5 在进入专家前将第一个输入加一。",
                """{ @ with workers := @.workers.modify 1 fun w =>
  { w with rows := w.rows.modify 0 fun row =>
    { row with slots := row.slots.modify 1 (Option.map fun c =>
      { c with features := c.features.modify 0 (· + 1) }) } } }""",
                extra="""theorem sameReturn : changed.wire = WorkerReplay.sample.wire ∧
    changed.combined = WorkerReplay.sample.combined ∧ changed.restored = WorkerReplay.sample.restored :=
  by decide +kernel"""),
        "exact fun h => absurd h.2.2.2 (by decide +kernel)", distinct=by_field("combined"),
        captures=ex("workers-output-bad", "extended/redistributed"),
        deny="exact fun h => absurd h.2.2.2 (by decide +kernel)"),
    "settlement-retry": Pair(
        "lean-agent-payments", "python3 -S scripts/verify_settlement.py",
        *ex("settlement-retry", "settlement-pending", "settlement-duplicate"), "duplicate_charge",
        link("SettlementReplay", "insured", "sample", "checked", "Payments.Settlement.sound"),
        dict(valid=True, attempts=9, crashes=6, denied=1, reservations=2, spent=74, charges=2,
             chargedCents=74, acknowledgements=2),
        dict(valid=True, attempts=4, crashes=2, denied=1, reservations=2, spent=74, charges=1,
             chargedCents=29, acknowledgements=1),
        dict(valid=False, error="duplicate_charge", index=6, acknowledgements=1, chargedCents=103, charges=3,
             reservations=2, spent=74),
        "python3 -S scripts/capture_settlement.py --out {out}",
        "Check both SQLite journals after each process exit. A retry after a split commit records "
        "103 cents against 74 reserved and a 100-cent cap. These are local test balances.",
        "逐次退出后核对两份 SQLite 账本。拆分提交后重试，74 美分的预留实际记账 103 美分，超过 100 美分上限。仅用本地测试余额。",
        Control("Append a second debit for the same job at cut 6, preserving the final snapshot.",
                "在第 6 号断点为同一订单再扣一次，保留末次快照。",
                """@.modify 6 fun f =>
  let extra := (f.observed.charges.take 1).map (fun c => { c with tx := 3 })
  { f with observed := { f.observed with charges := extra ++ f.observed.charges } }""",
                extra="theorem sameFinal : changed.getLast? = SettlementReplay.sample.getLast? := by decide +kernel"),
        "intro h\n  exact absurd (h.every changed[6] (List.getElem_mem _)).once (by decide +kernel)",
        distinct=by_field("length"),
        deny="exact FactoryFault.SettlementReplay.uncovered"),
    "custody": Pair(
        "lean-erc-vaults", "python3 -S scripts/verify_custody.py",
        *ex("custody.evm", "custody-late-fill.evm", "custody-double-refund.evm"), "refund transfer mismatch",
        link("ConcreteVault.Custody", "result", "sample", "checked", "Vault.Custody.every_prefix"),
        dict(CUSTODY, filled="51", refunds="64", shares="102"),
        dict(CUSTODY, filled="59", refunds="56", shares="118"),
        dict(valid=False, mismatch=7, part="refund transfer mismatch",
             actual=dict(logs=3, receiverAssets="40"), expected=dict(logs=2, receiverAssets="20")),
        "node tests/custody/capture.mjs {out}/custody.evm.json {out}/custody-late-fill.evm.json "
        "{out}/custody-double-refund.evm.json",
        "Reconcile all 22 prefixes of a Centrifuge deposit and cancellation with token transfers. "
        "A test escrow duplicates a refund while the token supply still balances.",
        "在 Centrifuge 存入和取消流程的 22 个前缀上逐一对账。测试托管合约重复退款时，代币总量仍守恒。",
        Control("Pay the first 20-asset refund twice, preserving token supply.",
                "首笔 20 单位的退款重复转账，代币总量仍守恒。",
                """{ @ with steps := @.steps.modify 7 fun f =>
  { f with call := { f.call with logs := f.call.logs.take 1 ++ f.call.logs },
           after := { f.after with escrowAssets := 60, receiverAssets := 40 } } }""",
                extra="""theorem sameFinal : changed.steps.getLast? = ConcreteVault.Custody.sample.steps.getLast? :=
  by decide +kernel

theorem stillConservesAssets :
    let b := (Vault.Custody.journal changed 8).last
    b.ownerAssets + b.escrowAssets + b.receiverAssets = b.assetSupply := by decide +kernel"""),
        "intro h\n  exact absurd (h 8).1 (by decide +kernel)", create_directory=True,
        deny="exact FactoryFault.ConcreteVault.Custody.violation"),
    "overlap": Pair(
        "lean-collectives", "python3 -S scripts/overlap.py", *ex("overlap", "overlap-alt", "overlap-cycle"),
        "wait_cycle", link("OverlapReplay", "result", "sample", "checked", "Collectives.Overlap.sound"),
        dict(OVERLAP, accepted=True, error=None, waitAttempts=6, timeouts=0, retries=0,
             order=OVERLAP_FIRST, drain=OVERLAP_FIRST, blocked=[]),
        dict(OVERLAP, accepted=True, error=None, waitAttempts=6, timeouts=0, retries=0,
             order=OVERLAP_SECOND, drain=OVERLAP_SECOND, blocked=[]),
        dict(OVERLAP, accepted=False, error="wait_cycle", waitAttempts=7, timeouts=1, retries=1,
             order=OVERLAP_FIRST[:3], drain=OVERLAP_FIRST,
             blocked=[[[0, 1], 1, [1, 1]], [[1, 1], 2, [2, 1]], [[2, 1], 0, [0, 1]]]),
        "{python} scripts/capture_overlap.py --out {out}",
        "Check progress across three overlapping Gloo groups under blocking waits. Rank 0 hits a 150 ms "
        "timeout, submits the missing call and retries. All six group observations match the good run.",
        "检查三个重叠 Gloo 子组在阻塞等待模型下能否推进。rank 0 等待 150 毫秒超时，补交缺失调用后重试，六次组内通信的观测与正例完全一致。",
        Control("Move one wait before rank 0's second asynchronous submission.",
                "将一次等待移到 rank 0 的第二次异步提交之前。",
                """{ @ with streams := @.streams.modify 0 fun p => p.take 3 ++ ((p.drop 3).take 2).reverse ++ p.drop 5 }""",
                extra="""theorem sameGroups : changed.groups = OverlapReplay.sample.groups := rfl

theorem sameCounts : Collectives.Overlap.statistics changed =
    Collectives.Overlap.statistics OverlapReplay.sample := by decide +kernel

theorem allLocalChecks : Collectives.Overlap.localOK changed = true := by decide +kernel"""),
        """intro h
  exact Collectives.Overlap.blocked (m := Collectives.Overlap.requested changed)
    [(0, 0), (1, 0), (2, 0)] (by decide +kernel) h.strict.feasible""",
        distinct=by_field("streams"),
        deny="exact fun h => FactoryFault.OverlapReplay.recovery.2.1 h.strict.feasible"),
    "kv-decode": Pair(
        "lean-seq-packing", "python3 -S scripts/kv.py", *ex("kv/swap", "kv/compact", "kv/stale"),
        "cache_history", link("KVReplay", "result", "sample", "checked", "Packing.KV.decode_equivalence"),
        dict(valid=True, layers=2, requests=2, frames=3, queries=10, cache_words=352, logits=80,
             logit_changes=0, greedy_changes=0),
        dict(valid=True, layers=2, requests=2, frames=3, queries=8, cache_words=400, logits=64,
             logit_changes=0, greedy_changes=0),
        dict(valid=False, layers=2, requests=2, frames=3, queries=10, cache_words=352, logits=80,
             logit_changes=40, greedy_changes=0, error="cache_history", divergent_request=1,
             first=dict(actual=-288, channel=0, expected=-863, field="key", frame=1, layer=1,
                        request=1, row=0, slot=1)),
        "{python} scripts/capture_kv.py --out {out}",
        "Follow Llama DynamicCache through left padding, a row swap, chunked decoding and compaction. "
        "Skipping the last layer's swap changes 40 of 80 logits but preserves all ten greedy choices.",
        "跟踪 Llama DynamicCache 的左填充、行交换、分块解码与缩批。漏掉最后一层的行交换，"
        "80 个 logit 中有 40 个改变，10 次贪心选择却全部相同。",
        Control("Let layer 1 read the next token instead of the current token. Keep all cached values and logits.",
                "把第 1 层读到的当前词元换成下一个词元，保留所有缓存值和 logit。",
                """{ @ with frames := @.frames.modify 1 fun f =>
  { f with rows := f.rows.modify 0 fun r =>
    { r with queries := r.queries.modify 0 fun q =>
      { q with reads := q.reads.modify 1 (fun _ => [1, 2, 4]) } } } }""",
                extra="""theorem sameLogits :
    (Packing.KV.stream changed 1).map Packing.KV.Event.logits =
    (Packing.KV.stream KVReplay.sample 1).map Packing.KV.Event.logits := by decide +kernel
theorem sameCache :
    changed.frames.map (fun f => f.rows.map Packing.KV.Row.cache) =
    KVReplay.sample.frames.map (fun f => f.rows.map Packing.KV.Row.cache) := by decide +kernel"""),
        "intro h\n  exact absurd (h 1 changed.requests[1] rfl) (by decide +kernel)",
        captures=ex("kv/hole", "kv/positions", "kv/equal", "kv/skipped", "kv/wrong"),
        deny="exact fun h => FactoryFault.KVReplay.discrepancy (h 1 _ rfl)"),
    "window": Pair(
        "lean-stablehlo", "python3 -S tools/check_window.py",
        *ex("window/wrapped", "window/saturated", "window/omitted"), "negative_start",
        link("WindowReplay", "result", "sample", "checked", "StableHLO.Window.sound"),
        dict(accepted=True, words=26, word_mismatches=0, origin_mismatches=0, start_tuples=4320,
             source_offsets=[1, 2, 1, 3], target_offsets=[1, 2, 1, 3], wrap=[True]*4),
        dict(accepted=True, words=17, word_mismatches=0, origin_mismatches=0, start_tuples=3240,
             source_offsets=[0, 1, 0, 1], target_offsets=[0, 1, 0, 1], wrap=[False]*4),
        dict(accepted=False, words=26, word_mismatches=0, origin_mismatches=18, start_tuples=4320,
             source_offsets=[1, 2, 1, 3], target_offsets=[0, 2, 1, 3], wrap=[False, True, True, True],
             error="negative_start", detail=dict(actual=20, axis="write_row", expected=2, index=[0, 2],
                 port="cache", source_offsets=[1, 2, 1, 3], starts=[-1, 7, 1, -1],
                 target_offsets=[0, 2, 1, 3])),
        "{python} tools/capture_window.py --out {out}",
        "Check a transposed JAX dynamic write and read across four signed index ranges. Dropping the "
        "write-row correction keeps all 26 output words but changes 18 source addresses on XLA CPU.",
        "核对 JAX 转置部署下动态写入和读取的四个有符号索引区间。去掉写行的负索引修正后，"
        "XLA CPU 实测 26 个输出值全部相同，18 个来源地址却改变。",
        Control("Drop the read-row sign correction. The recorded call still agrees, but row −1 is also admitted.",
                "去掉读行的负索引修正。实测调用仍然吻合，但配置还允许第 −1 行。",
                "{ @ with plan := { @.plan with readRow := { @.plan.readRow with wrap := false } } }",
                extra="""theorem sameSampledOutputs : changed.replay = true ∧
    changed.source = changed.target := by decide +kernel"""),
        """intro h
  have eq := h.uniform { changed.starts with readRow := -1 } (by decide +kernel)
    StableHLO.Window.Origin .original .patch .view ⟨0, 0⟩ (by decide +kernel)
  exact absurd eq (by decide +kernel)""",
        distinct=by_field("plan.size"),
        deny="exact fun h => FactoryFault.WindowReplay.mismatch h.uniform"),
    "nested": Pair(
        "lean-apache-arrow", "python3 -S scripts/nested.py", *ex("nested-safe", "nested-alt", "nested-local"),
        "child_owner", link("NestedReplay", "result", "sample", "checked", "Arrow.Nested.sound"),
        dict(verified=True, accepted=True, error=None, groups=7, rows=21, chunks=6, maskChunks=4, nullFlags=5,
             selected=[3, 9, 10, 16], nullLists=1, emptyLists=1, children=8, nullStructs=2, nullFields=2,
             parents=[3, 3, 3, 3, 16, 16, 16, 16], ownerErrors=[], payloadErrors=[]),
        dict(verified=True, accepted=True, error=None, groups=7, rows=21, selected=[12, 15], children=5,
             parents=[12, 12, 15, 15, 15], nullStructs=1, nullFields=1, ownerErrors=[], payloadErrors=[]),
        dict(verified=True, accepted=False, error="child_owner", groups=7, rows=21, selected=[3, 9, 10, 16],
             children=8, parents=[3, 3, 3, 3, 3, 3, 3, 3], maskErrors=[], selectedErrors=[], nestedErrors=[],
             ownerErrors=[4, 5, 6, 7], payloadErrors=[],
             firstOwner=dict(index=4, expected=[16, 5, 1, 0], actual=[3, 1, 1, 0])),
        "{python} scripts/capture_nested.py {out}",
        "Filter sliced nullable lists of structs and check each flattened IPC write by file row, group, "
        "row in group and child slot. Using chunk-local parent indices on the whole table redirects "
        "four children from row 16 to row 3 while all eight payloads agree.",
        "过滤切片后的可空结构体列表，逐项核对 IPC 写回的文件行号、行组、组内行号和子项位置。"
        "把块内父索引用于全表，会把第 16 行的四个子项写到第 3 行，八项载荷仍完全一致。",
        Control("Set one struct validity bit, exposing the hidden field 311 without changing any field bytes.",
                "置位一个结构体有效位，字段字节不变，原先隐藏的 311 变为可见。",
                """{ @ with flat := @.flat.modify 0 fun s =>
  { s with present := some ⟨#[223]⟩ } }""",
                extra="""theorem sameFields : changed.owners = NestedReplay.sample.owners ∧
    changed.flat.map (·.data) = NestedReplay.sample.flat.map (·.data) := ⟨rfl, rfl⟩

theorem exposed : changed.written[1]? = some (some (some 311)) ∧
    NestedReplay.sample.written[1]? = some none ∧ changed.report.payloadErrors = [1] :=
  by decide +kernel"""),
        "exact fun h => absurd h.flat (by decide +kernel)", distinct=by_field("query.atUs"),
        deny="exact FactoryFault.NestedReplay.result"),
    "wallet-delivery": Pair(
        "lean-wallet-calls", "python3 -S scripts/delivery.py",
        *ex("delivery/reincluded", "delivery/repriced", "delivery/redirected"), "replacement_input",
        link("DeliveryReplay", "result", "sample", "checked", "Wallet.Delivery.sound"),
        dict(valid=True, reason=None, slots=3, minimum=2, oldHead=6, newHead=7, oldDepths=[4, 3, 2],
             cachedDepths=[5, 4, 3], depths=[4, 3, 2], successful=3, originalsFound=3, mismatch=None,
             sdkReasons=[None, None, None], before="13", rollback="2", after="13"),
        dict(valid=True, reason=None, slots=3, minimum=3, oldHead=7, newHead=8, oldDepths=[5, 4, 3],
             cachedDepths=[6, 5, 4], depths=[5, 4, 3], successful=3, originalsFound=2, mismatch=None,
             sdkReasons=[None, "repriced", None], before="13", rollback="2", after="13"),
        dict(valid=False, reason="replacement_input", slots=3, minimum=3, oldHead=7, newHead=8,
             cachedDepths=[6, 5, 4], depths=[5, 4, 3], successful=3, originalsFound=2, mismatch=1,
             sdkReasons=[None, "replaced", None], before="13", rollback="2", after="13",
             expected=dict(item="9", units="3"), actual=dict(item="8", units="3")),
        "node integration/evm/delivery.mjs --windows {out}",
        "Follow three Viem waits across an Anvil rollback. All three receipts succeed and the counter "
        "returns to 13, yet a replacement using the same nonce credits item 8 with three units intended for item 9.",
        "跟踪 Anvil 回滚前后的三次 Viem 等待。三笔交易都成功，计数器也回到 13，但同 nonce 替换把 3 个单位记给了条目 8，原请求指定的是 9。",
        Control("Restore the first orphaned receipt position, keeping the same transaction hash.",
                "将首份回执位置换回旧分支，交易哈希保持不变。",
                """{ @ with waits := @.waits.modify 0 fun w =>
  { w with resolved := (Wallet.Delivery.rows @.removed)[0].location } }""",
                extra="""theorem sameHashes : changed.waits.map (·.resolved.txHash) =
    DeliveryReplay.sample.waits.map (·.resolved.txHash) := by decide +kernel"""),
        """intro h
  exact h.fresh changed.waits[0] (List.getElem_mem _)
    (Wallet.Delivery.rows changed.removed)[0] (List.getElem_mem _) rfl""",
        distinct=by_field("minimum"),
        captures=ex("windows/reincluded-removed", "windows/reincluded-adopted", "windows/repriced-removed",
                    "windows/repriced-adopted", "windows/redirected-removed", "windows/redirected-adopted"),
        deny="exact FactoryFault.DeliveryReplay.notRecovered"),
    "request-fork": Pair(
        "lean-eth-requests", "python3 -S scripts/fork.py", *ex("fork", "fork-withdrawal", "fork-stale"),
        "returnSource", link("ForkReplay", "result", "sample", "checked", "Prague.Electra.Fork.sound"),
        dict(valid=True, kind="consolidation", common=1, abandoned=2, replacement=4,
             admissions=10, emitted=9, waiting=1, rollback=[2, 3]),
        dict(valid=True, kind="withdrawal", common=2, abandoned=1, replacement=2,
             admissions=18, emitted=18, waiting=0, rollback=[16, 17]),
        dict(valid=False, kind="consolidation", common=1, abandoned=2, replacement=4,
             admissions=10, emitted=9, waiting=1, rollback=[2, 3], stage="replacement", index=0,
             error="returnSource", row=1, observed=[20, 0, 3], expected=[30, 0, 3]),
        "node tests/fork_capture.mjs {out}",
        "Revert and replay a Prague queue in EthereumJS. Reusing a cached source for slot 3 cites "
        "orphan block 20 instead of 30, even with identical EVM log, return and live storage bytes.",
        "在 EthereumJS 回退并重放 Prague 队列。复用槽位 3 的来源缓存，把区块 30 误记为废弃区块 20，"
        "全部 EVM 日志、返回值和存活队列字节仍相同。",
        Control("Swap the admission ordinals of two byte-identical requests, preserving slots.",
                "交换两笔字节相同的请求在块内的准入序号，保留槽位。",
                """{ @ with common := @.common.modify 0 fun f =>
  { f with sent := f.sent.map fun (r : Prague.Electra.Fork.Row) =>
    { r with request := { r.request with ordinal := 1 - r.request.ordinal } } } }""",
                extra="""open Prague.Electra.Fork

def evm (t : Trace) :=
  t.canonical.map fun f => (f.parent, f.events, f.sent.map (fun r => (r.body, r.slot)), f.after)

theorem sameBytesAndSlots : evm changed = evm ForkReplay.sample := by decide +kernel

theorem stillUnique : ((visible changed.kind changed.canonical).map Request.key).Nodup :=
  by decide +kernel"""),
        "exact fun h => absurd (h.canonical.fifo 1) (by decide +kernel)", distinct=by_field("kind"),
        deny="exact FactoryFault.ForkReplay.notRecovered"),
    "intent-batch": Pair(
        "lean-erc7683", "python3 -S scripts/check_batch.py",
        *BATCH[:3], "foreignDelivery",
        link("BatchReplay", "result", "sample", "checked", "Intents.Batch.sound"),
        dict(accepted=True, reason="accepted", orders=3, rows=8, individual=True, fills=3,
             payments=3, refunds=2, distinctClaims=3),
        dict(accepted=True, reason="accepted", orders=4, rows=11, individual=True, fills=4,
             payments=4, refunds=3, distinctClaims=4),
        dict(accepted=False, reason="foreignDelivery", eventIndex=5, orders=3, rows=8,
             individual=True, fills=3, payments=3, refunds=2, distinctClaims=2,
             conflict=dict(pay=dict(chainId="137", escrow="0x" + "1"*40, orderId="42"),
                           delivery=dict(chainId="1", escrow="0x" + "1"*40, orderId="42"),
                           claim=dict(chainId="10", call="6", logIndex="1"), earlierPayment=4)),
        "node scripts/capture_batch.mjs {out}/batch\nnode scripts/capture_batch.mjs --pools {out}/pools",
        "Match each payment to one earlier delivery in the same source domain. Two local pools admit "
        "order 42. A relay keyed only by ID reuses delivery 6 while all three isolated histories pass.",
        "按来源域核对每笔付款与在先交付。两个本地托管池都有 42 号订单，只按订单号索引的中继让两笔付款共用第 6 次调用的交付记录。三笔逐单检查仍通过。",
        Control("Cite order 42's receipt on the payment for order 7 in the same pool.",
                "把同一托管池中 7 号订单的付款依据改为 42 号订单的交付记录。",
                """{ @ with rows := @.rows.modify 2 fun r =>
  { r with action := match r.action with
      | .pay _ n => .pay @.rows[0].site n
      | other => other } }""",
                extra="""theorem stillLocal :
    Intents.Batch.individually changed = true ∧
    Intents.Batch.pools changed = Intents.Batch.pools BatchReplay.sample ∧
    changed.rows.map Intents.Batch.Row.transfer = BatchReplay.sample.rows.map Intents.Batch.Row.transfer :=
  by decide +kernel"""),
        "exact fun h => absurd h.once (by decide +kernel)",
        distinct=by_field("orders.length"),
        captures=BATCH[3:], relative=tuple(p.removeprefix("examples/") for p in BATCH),
        deny="exact FactoryFault.BatchReplay.violates"),
    "ties": Pair(
        "lean-safetensors", "python3 -S scripts/ties.py", *ex("ties/tied", "ties/view", "ties/split"),
        "parameter_identity", link("TiedReplay", "result", "sample", "checked", "SafeTensors.Ties.sound"),
        dict(accepted=True, observed=True, error=None, cells=8, head_cells=8, parameters=[1, 1],
             offsets=[0, 0], losses=["74", "74"], initial_differences=0, gradient_differences=0,
             update_differences=0, counter_differences=0),
        dict(accepted=True, observed=True, error=None, cells=8, head_cells=4, parameters=[2, 2],
             offsets=[2, 2], losses=["18", "18"], initial_differences=0, gradient_differences=0,
             update_differences=0, counter_differences=0),
        dict(accepted=False, observed=True, error="parameter_identity", cells=8, head_cells=8, parameters=[1, 2],
             offsets=[0, 0], losses=["74", "74"], initial_differences=0, gradient_differences=14,
             update_differences=8, counter_differences=8),
        "{python} scripts/capture_ties.py --out {out}",
        "Check a strict Safetensors reload against PyTorch parameter identity and view offsets. Two leaves "
        "share the same storage and preserve all 16 initial values and loss 74, yet SGD changes all 8 results.",
        "核对 Safetensors 严格加载前后的 PyTorch 参数身份与视图偏移。两个参数仍共享存储，"
        "16 个初始读数和损失 74 均相同，一步 SGD 后 8 个物理位置的结果全部不同。",
        Control("Give the head its own optimizer slot while keeping all recorded values and gradients.",
                "给输出头分配独立参数和优化器槽位，保留全部实测权重与梯度。",
                "{ @ with loaded := { @.loaded with parameters := 2, "
                "head := { @.loaded.head with parameter := 1, slot := 1 } } }",
                extra="""theorem sameMeasurements :
    changed.loaded.metadata changed.shape = true ∧
    changed.source.initial = changed.loaded.initial ∧
    changed.source.gradients = changed.loaded.gradients ∧
    changed.source.updated = changed.loaded.updated ∧
    changed.source.loss = changed.loaded.loss := by decide +kernel"""),
        """intro h
  have step := h.effect (fun _ _ w _ => w + 1) ([], []) 0 (by decide +kernel) 0
  exact absurd step (by decide +kernel)""",
        distinct=by_field("source.parameters"), captures=ex("ties/shifted", "ties/silent"),
        deny="exact fun h => FactoryFault.TiedReplay.incompatible h.effect"),
    "qdq-axis": Pair(
        "lean-quantization", "python3 -S scripts/qdq_axis.py", *ex("axis/nchw", "axis/nhwc", "axis/omitted"),
        "axis_mismatch", link("AxisReplay", "result", "sample", "checked", "Quantization.QAxis.Trace.sound"),
        dict(accepted=True, positions=18, source_axis=1, target_axis=3, expected_axis=3, misrouted=0,
             calibration_q_differences=0, calibration_dq_differences=0, probe_q_differences=0,
             probe_dq_differences=0, runtime_mismatches=0, error=None, kernel_replay=True),
        dict(accepted=True, positions=24, source_axis=3, target_axis=1, expected_axis=1, misrouted=0,
             calibration_q_differences=0, calibration_dq_differences=0, probe_q_differences=0,
             probe_dq_differences=0, runtime_mismatches=0, error=None, kernel_replay=True),
        dict(accepted=False, positions=18, source_axis=1, target_axis=1, expected_axis=3, misrouted=12,
             calibration_q_differences=12, calibration_dq_differences=0, probe_q_differences=12,
             probe_dq_differences=7, runtime_mismatches=0, error="axis_mismatch", kernel_replay=True,
             first_dq_difference=dict(run="probe", index=1, input_index=6, input=2, source_channel=1,
                                      target_channel=0, source=0, target=2)),
        "{python} scripts/capture_axis.py {out}",
        "Check ONNX per-axis INT8 QDQ across Transpose. Omitting the new axis changes 12 of 18 codes "
        "while every calibration output agrees. A second input exposes seven changed values in ORT CPU.",
        "检查 ONNX 逐轴 INT8 QDQ 跨转置改写。漏写新轴使 18 个量化编码中的 12 个变化，校准输出全部一致。"
        "换一个输入后 ORT CPU 出现七个输出差异。",
        Control("Swap the first two target scales while retaining the correct axis.",
                "交换目标前两个尺度，保持轴不变。",
                "{ @ with plan := { @.plan with target := { @.plan.target with steps := [4, 2, 8] } } }",
                extra="""theorem calibrationStillAgrees :
    (List.range 18).map (fun j => (changed.plan.before changed.calibration.read j).2) =
    (List.range 18).map (fun j => (changed.plan.after changed.calibration.read j).2) := by decide +kernel"""),
        "intro h\n  exact absurd (h.commute (fun _ => 2) 0 (by decide +kernel)) (by decide +kernel)",
        distinct=by_field("plan.layout.shape"),
        deny="exact FactoryFault.AxisReplay.different"),
    "vnni": Pair(
        "lean-quant-audit", "python3 -S scripts/vnni.py", *ex("vnni", "vnni-alt", "vnni-bad-count"),
        "cross-term count", link("VNNIReplay", "result", "sample", "checked", "DeploymentAudit.VNNI.sound"),
        dict(accepted=True, error=None, layout=True, replay=True, k=37, padded=48, blocks=3,
             crossK=48, raw=25879, output=37626, onnx=37626, delta=0),
        dict(accepted=True, error=None, layout=True, replay=True, k=64, padded=64, blocks=4,
             crossK=64, raw=40704, output=906176, onnx=906176, delta=0),
        dict(accepted=False, error="cross-term count", layout=True, replay=True, k=37, padded=48,
             blocks=3, crossK=37, raw=25879, output=58757, onnx=37626, delta=21131,
             detail=dict(field="crossK", observed=37, expected=48)),
        "{python} scripts/capture_vnni.py {out} --sweep",
        "Check both VNNI accumulators against a packed U8 × S8 projection and compare with ONNX Runtime CPU. "
        "Counting 37 logical bytes instead of 48 physical bytes in the cross term adds 21,131 to the result.",
        "核对 U8 × S8 投影的两个 VNNI 累加器并对照 ONNX Runtime CPU。零点交叉项把实际的 48 个字节按逻辑长度 37 计入，输出增加 21,131。",
        Control("Swap two packed weights. Every measured dword still agrees until input byte 0 changes.",
                "交换两个打包权重，所有实测寄存器值仍然相同。改动输入首字节即可区分。",
                "{ @ with packedW := (@.packedW.take 2).reverse ++ @.packedW.drop 2 }",
                extra="""theorem unchanged : changed.seen = VNNIReplay.sample.seen ∧ changed.replay = true :=
  by decide +kernel

theorem probe : (changed.deploy (changed.x.set 0 0)).output = 7791 ∧
    changed.ideal (changed.x.set 0 0) = 906 := by decide +kernel"""),
        """intro h
  have wrong := h.every (changed.x.set 0 0) (by decide +kernel) (by decide +kernel)
  exact absurd wrong (by decide +kernel)""",
        distinct=by_field("za"), captures=ex("vnni-swap", "vnni-probe"),
        deny="exact fun h => absurd h.captured (by decide +kernel)"),
    "batchnorm": Pair(
        "lean-ai-labs", "python3 -S scripts/batchnorm.py",
        *ex("batchnorm/direct", "batchnorm/cumulative", "batchnorm/checkpoint"), "num_batches_tracked",
        link("BatchReplay", "result", "sample", "checked", "MiniAutodiff.BatchNorm.sound"),
        dict(accepted=True, steps=4, chunks=9, training=14, evaluation=4, expected_batches=4,
             observed_batches=4, first=None, errors=dict(training=0, buffer=0, evaluation=0, freeze=0)),
        dict(accepted=True, steps=3, chunks=6, training=10, evaluation=4, expected_batches=4,
             observed_batches=4, first=None, errors=dict(training=0, buffer=0, evaluation=0, freeze=0)),
        dict(accepted=False, steps=4, chunks=9, training=14, evaluation=4, expected_batches=4,
             observed_batches=8, first=dict(step=1, field="num_batches_tracked", expected=1, observed=2),
             errors=dict(training=0, buffer=12, evaluation=4, freeze=0)),
        "{python} tests/capture_batchnorm.py {out}",
        "Rebuild PyTorch BatchNorm1d state from the initial buffers and ordered batches. Checkpointing the layer "
        "preserves all 14 training ticks but counts four logical batches twice and changes all four evaluation ticks.",
        "从初态和有序批次重建 PyTorch BatchNorm1d 各步状态。整层激活检查点重算使四个逻辑批次计数翻倍，"
        "14 个训练输出刻度仍相同，4 个评估刻度全部改变。",
        Control("Use population variance in the first running update. Keep the final buffers and outputs.",
                "首次运行方差更新误用总体方差，保留末态和全部输出。",
                """{ @ with steps := @.steps.modify 0 fun f =>
  { f with after := { f.after with variance := 327680 } } }""",
                extra="""theorem heldFixed :
    changed.frozen = BatchReplay.sample.frozen ∧
    changed.steps.map (·.training) = BatchReplay.sample.steps.map (·.training) ∧
    changed.evaluation = BatchReplay.sample.evaluation := by decide +kernel"""),
        "intro h\n  exact absurd (h.every 1).variance (by decide +kernel)", distinct=by_field("momentum"),
        deny="exact FactoryFault.BatchReplay.notResult"),
    "pixels": Pair(
        "lean-crypto-tactics", "python3 -S scripts/pixels.py", *ex("pixels/top", "pixels/bottom", "pixels/swapped"),
        "pack_origin_mismatch", link("PixelReplay", "result", "sample", "checked", "CryptoAutomation.Pixels.sound"),
        dict(PIXELS, bottom_up=False), dict(PIXELS, bottom_up=True),
        dict(PIXELS, accepted=False, bottom_up=False, pack_origin_errors=32, unpack_origin_errors=32,
             packed_errors=32, decoded_errors=32, error="pack_origin_mismatch", register=1, lane=0,
             expected=[1, 0, 0], actual=[2, 0, 0]),
        "python3 -S scripts/capture_pixels.py {out}",
        "Follow both Clang shuffle graphs for a 4×4 RGBA tile. Swapping two rows in both directions "
        "restores every image, yet 32 packed bytes and 32 independently decoded bytes differ in the recording.",
        "追踪 Clang 的两段 4×4 RGBA 重排程序。打包和解包同时互换中间两行，任意图像仍可往返还原，实测打包和独立解包却各错了 32 字节。",
        Control("Require bottom-up rows while retaining the top-down program and all CPU outputs.",
                "保留正序程序和全部 CPU 输出，把行序要求改为自底向上。",
                "{ @ with bottomUp := true }",
                extra="""theorem sameMeasurements :
    changed.packed = PixelReplay.sample.packed ∧ changed.decoded = PixelReplay.sample.decoded ∧
    changed.restored = PixelReplay.sample.restored := ⟨rfl, rfl, rfl⟩

open CryptoAutomation.Pixels in
theorem stillRestores (α : Type) (f : Cell → α) :
    pipeline changed.pack changed.unpack (paint f planes) = some (paint f planes) :=
  PixelReplay.result.roundTrip α f"""),
        "intro h\n  exact absurd (h.encode CryptoAutomation.Pixels.Cell id) (by decide +kernel)",
        distinct=by_field("bottomUp"),
        deny="exact FactoryFault.PixelReplay.violates"),
    "narrow": Pair(
        "lean-microscaling", "python3 -S scripts/narrow.py", *ex("narrow-above", "narrow-tie", "narrow-below"),
        "double_rounding", link("NarrowReplay", "result", "sample", "checked", "MX.Narrow.Record.sound"),
        dict(accepted=True, error=None, detail={}, blocks=3, lanes=96, accumulator="3f803000",
             output="3c02", comparison="3c02", direct="3c02", exact=dict(coefficient=33603585, exponent=-25),
             residual=dict(coefficient=1, exponent=-25)),
        dict(accepted=True, error=None, detail={}, blocks=2, lanes=64, accumulator="b87fe000",
             output="8400", comparison="8400", direct="8400", exact=dict(coefficient=-2047, exponent=-25),
             residual=dict(coefficient=0, exponent=0)),
        dict(accepted=False, error="double_rounding", detail=dict(lower=15361, magnitudeSteps=1),
             blocks=3, lanes=96, accumulator="3f803000", output="3c02", comparison="3c01", direct="3c01",
             exact=dict(coefficient=33603583, exponent=-25), residual=dict(coefficient=-1, exponent=-25)),
        "{python} scripts/capture_narrow.py {out}",
        "Check MXFP4 block dots, a binary32 sum and a binary16 cast on NumPy CPU. One lane sign changes "
        "the nearest half from 3c02 to 3c01 while both narrow stages still round correctly to the same words.",
        "复算 NumPy CPU 的 MXFP4 块点积、binary32 总和和 binary16 转换。只改一个通道的符号，"
        "精确点积最近的半精度字从 3c02 变成 3c01，两级舍入却仍各自正确并且读数不变。",
        Control("Replace −0 by −4 in the final block and update that block's word, keeping the final observations.",
                "末块的 −0 改成 −4，同步更新该块点积字，保留全部最终读数。",
                """{ @ with blocks := @.blocks.take 2 ++ [{
    @.blocks[2] with
    left := ⟨@.blocks[2].left.scale, @.blocks[2].left.codes.set 1 14, by decide +kernel⟩
    word := 0xb2800000 }] }""",
                extra="""theorem sameNarrowing :
    changed.accumulator = NarrowReplay.sample.accumulator ∧
    changed.output = NarrowReplay.sample.output ∧
    (∀ b ∈ changed.blocks, b.Exact) ∧
    MX.Narrow.single.passes (decide (changed.ideal < 0)) changed.ideal.natAbs changed.accumulator = true ∧
    MX.Narrow.half.passes (MX.Narrow.single.negative changed.accumulator)
      (MX.Narrow.single.magnitude changed.accumulator) changed.output = true := by decide +kernel"""),
        "intro h\n  exact absurd (h.nearest 0x3c01 (by decide)).1 (by decide +kernel)",
        deny="exact FactoryFault.NarrowReplay.incorrect"),
    "public-transfer": Pair(
        "lean-ml-dsa-codec", "python3 -S scripts/transfer.py",
        *ex("transfer/ordered", "transfer/alternate", "transfer/lexical"), "badOffset",
        link("TransferReplay", "result", "sample", "checked", "MlDsa.Transfer.sound"),
        dict(accepted=True, reason="ok", rows=3, groups=3, fragments=22, sourceBytes=10356,
             observedBytes=10356, bytesMatch=True),
        dict(accepted=True, reason="ok", rows=3, groups=3, fragments=12, sourceBytes=10356,
             observedBytes=10356, bytesMatch=True),
        dict(accepted=False, reason="badOffset", rows=3, groups=3, fragments=22, sourceBytes=10356,
             observedBytes=10356, bytesMatch=False, row=0, part=1, expected=512, actual=1024),
        "python3 -S scripts/capture_transfer.py {out}",
        "Reassemble three public records from CSV fragments read through SQLite. Sorting offsets as text "
        "places 1024 before 512. All 10,356 bytes are counted, yet their order changes.",
        "用 SQLite 读取 CSV 分片并拼回三条公开记录。将偏移按文本排序会让 1024 排在 512 前面。"
        "两次都读到 10,356 个字节，拼接内容却不同。",
        Control("Increment the test ID on every fragment of row 0, preserving all bytes and offsets.",
                "将第 0 行每个分片的用例号加一，保留所有字节和偏移。",
                """{ @ with
  stream := @.stream.modify 0 fun ps =>
    ps.map fun (p : MlDsa.Transfer.Part) => { p with label := { p.label with testId := p.label.testId + 1 } } }""",
                extra="""theorem countsUnchanged :
    MlDsa.Transfer.counts changed = MlDsa.Transfer.counts TransferReplay.sample := by decide +kernel

theorem bytesUnchanged :
    changed.stream.map MlDsa.Transfer.payload =
    TransferReplay.sample.stream.map MlDsa.Transfer.payload := by rfl"""),
        """intro h
  have ids := congrArg (fun rows : List (MlDsa.Transfer.Label × List MlDsa.Transfer.Octet) =>
    rows.map Prod.fst) h.1
  exact absurd ids (by decide +kernel)""",
        distinct=by_field("stream.flatten.length"),
        deny="exact FactoryFault.TransferReplay.refusal"),
    "mxfp4-shards": Pair(
        "lean-mxfp4-convert", "python3 -S scripts/check_shards.py",
        *ex("shards/split", "shards/alternate", "shards/misaligned"), "weight_mismatch",
        link("ShardReplay", "result", "sample", "checked", "ModelConversion.Deploy.sound"),
        dict(accepted=True, experts=1, rows=2, groups=3, ranks=3, widths=[21, 53, 22], words=192, lane=21,
             probes_match=True, word_mismatches=0, numeric_mismatches=0, ones_changes=0, basis_changes=0),
        dict(accepted=True, experts=1, rows=4, groups=2, ranks=3, widths=[33, 17, 14], words=256, lane=33,
             probes_match=True, word_mismatches=0, numeric_mismatches=0, ones_changes=0, basis_changes=0),
        dict(accepted=False, experts=1, rows=2, groups=3, ranks=3, widths=[21, 53, 22], words=192, lane=21,
             probes_match=True, word_mismatches=99, numeric_mismatches=98, ones_changes=0, basis_changes=2,
             error="weight_mismatch", rank=1, expert=0, row=0, global_k=21, local_k=0, actual_word=15616,
             expected_ticks="-510423550381407695195061911147652317184",
             actual_ticks="340282366920938463463374607431768211456"),
        "{envs}/lean-seq-packing/.venv/bin/python scripts/capture_shards.py --out {out}",
        "Load GPT-OSS MXFP4 across three uneven K slices with Transformers and Gloo. Rounding the high-nibble "
        "start down to a byte changes 99 of 192 BF16 words. Both all-ones outputs agree, both basis outputs differ.",
        "用 Transformers 与 Gloo 分三段载入 GPT-OSS MXFP4。高半字节起点向下对齐到字节，"
        "192 个 BF16 字中有 99 个改变。全 1 输入的两个输出均相同，基向量的两个输出均改变。",
        Control("Apply the bias on rank 1 as well as rank 0. Recompute both probes with the same weights.",
                "让 rank 1 与 rank 0 重复加偏置，保留全部权重并重算两组探针。",
                """let t := { @ with shards := @.shards.modify 1 fun p => { p with bias := @.source.bias } }
  { t with probes := ModelConversion.Deploy.replay t }""",
            extra="""theorem sameWeights :
    changed.shards.map (·.weights) = ShardReplay.sample.shards.map (·.weights) := by decide +kernel

theorem consistentProbes : changed.probes = ModelConversion.Deploy.replay changed := by decide +kernel"""),
        "intro h\n  exact absurd (h (⟨0, by decide +kernel⟩, ⟨0, by decide +kernel⟩) 1 (fun _ => 0)) (by decide +kernel)",
        distinct=by_field("lane"),
        deny="exact FactoryFault.ShardReplay.discrepancy"),
    "vectored": Pair(
        "lean-ml-kem-ntt", "python3 -S scripts/vectored.py",
        *ex("vectored/body", "vectored/header", "vectored/retry"), "write_bytes",
        link("VectoredReplay", "result", "sample", "checked", "MlKem.Vectored.sound"),
        dict(accepted=True, reason="ok", payloadBytes=800, fileBytes=802, fileDifferences=0,
             writeCounts=[743, 59], readCounts=[1, 410, 391, 0], unusedReadBytes=24),
        dict(accepted=True, reason="ok", payloadBytes=1184, fileBytes=1186, fileDifferences=0,
             writeCounts=[1, 1185], readCounts=[1, 410, 410, 365, 0], unusedReadBytes=50),
        dict(accepted=False, reason="write_bytes", call=1, payloadBytes=800, fileBytes=802,
             fileDifferences=27, firstFileDifference=743, expectedByte=174, actualByte=129,
             writeCounts=[743, 59], readCounts=[1, 410, 391, 0], unusedReadBytes=24),
        "python3 -S scripts/capture_vectored.py {out}",
        "Reassemble public bytes after a short Linux pwritev and scattered preadv reads. "
        "A retry view starting one byte early preserves every count but changes 27 bytes from offset 743.",
        "用 Linux pwritev 短写后重试，再通过 preadv 分散读取，重组公开字节。"
        "重试时将缓冲区视图提前一字节，读写计数均相同，从偏移 743 开始有 27 个字节不同。",
        Control("Move the first read offset from 0 to 1, preserving all returned bytes.",
                "首个读取偏移从 0 改为 1，保留全部返回字节。",
                "{ @ with reads := @.reads.modify 0 fun c => { c with offset := 1 } }",
                extra="""theorem sameReadback :
    MlKem.Vectored.gather changed.reads = MlKem.Vectored.gather VectoredReplay.sample.reads := rfl"""),
        """intro h
  have first := h.received.steps [] changed.reads.head! changed.reads.tail rfl
  exact absurd first.start (by decide +kernel)""",
        distinct=by_field("payload.length"),
        deny="exact FactoryFault.VectoredReplay.refusal"),
}

for name, study in STUDIES.items():
    label = name.removeprefix("lean-")
    PAIRS[label] = Pair(
        name, VERIFY, *ex("good", "alternate", "bad"), REJECT, ANCHORS[name],
        *OBSERVED[label], study.capture,
        " ".join((study.task[0], study.finding[0])), study.task[1] + study.finding[1],
        CONTROLS[name], study.deny, captures=ex(*study.supplemental),
        deny="exact FactoryFault.Replay.refuted")
