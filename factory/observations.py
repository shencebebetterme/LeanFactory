"""Expected CLI observations for the additional recordings of each paired case."""
from dataclasses import dataclass


@dataclass(frozen=True)
class Observation:
    status: int
    fields: dict
    en: str
    zh: str


_RESUME = dict(valid=False, optimizer_valid=True, steps=3, cells=17)
_RECEIPTS = dict(valid=False, fromBlock=4, toBlock=7, receiptLogs=9, matched=4)
_SAME_PROMPT = dict(requests=2, layers=2, cache_words=96, logits=32, logit_changes=0, greedy_changes=0)
_POOL_A = "0x" + "1" * 40
_POOL_B = "0x" + "e" * 40
_VIEW = dict(accepted=False, observed=True, error="view_offset", offsets=[2, 4], cells=8,
             initial_differences=0, gradient_differences=0, counter_differences=4)
_SWAP = dict(accepted=False, error="weight packing", layout=False, k=37, padded=48,
             detail=dict(field="packedW[0]", expected=127, observed=100))


def _credit(index: int, refunds: int = 0) -> dict:
    return dict(accepted=False, reason="poolCredit", eventIndex=index, individual=True,
                orders=2, payments=2, refunds=refunds,
                conflict=dict(source=dict(chainId="1", escrow=_POOL_A, orderId="7"),
                              chainId="1", escrow=_POOL_B, amount="64"))


OBSERVATIONS: dict[tuple[str, str], Observation] = {
    ("continuation", "examples/continuation/cursor.json"): Observation(
        1, dict(_RESUME, detail="sampler cursor mismatch", first_weight_mismatch=1),
        "The sampler cursor resets from 3 to 0. AdamW checks pass, yet 11 of 17 weights differ at step 1.",
        "采样游标从 3 重置到 0，AdamW 核验通过。第 1 步的 17 个权重中有 11 个不同。"),
    ("continuation", "examples/continuation/order.json"): Observation(
        1, dict(_RESUME, detail="sampler order mismatch", first_weight_mismatch=1),
        "Swapping sample IDs 5 and 4 changes weights at step 1 despite a matching AdamW checkpoint.",
        "AdamW 检查点一致，交换样本 5 和 4 的顺序后，第 1 步权重就出现差异。"),
    ("continuation", "examples/continuation/scheduler.json"): Observation(
        1, dict(_RESUME, detail="StepLR state mismatch", first_weight_mismatch=2),
        "A fresh StepLR delays the rate cut by one step. All 17 weights first diverge at step 2.",
        "重新初始化 StepLR 让学习率晚一步降低。首步权重相同，第 2 步全部 17 个权重出现差异。"),
    ("mixed", "examples/mixed-partial.json"): Observation(
        1, dict(accepted=False, active=2, route_mismatches=0, outputs=60, output_mismatches=12,
                first=dict(at="merge_order", error="merge order mismatch",
                           expected="['amber', 'blue']", actual="['blue']")),
        "Both adapters are active. Merging only blue changes all 12 merged outputs with no routing errors.",
        "两个适配器都已启用，只合并 blue 使合并后的 12 个输出全部改变，路由没有出错。"),
    ("receipt-window", "examples/receipt-stale.json"): Observation(
        1, dict(_RECEIPTS, reason="foreign_log", observed=4, firstDifference=0),
        "Both lists have 4 logs. The first transaction hash matches across old block 4 and receipt block 5.",
        "两边都有 4 条日志。首笔交易哈希相同，旧分支把它记在第 4 块，收据则在第 5 块。"),
    ("receipt-window", "examples/receipt-omission.json"): Observation(
        1, dict(_RECEIPTS, reason="missing_log", observed=2, firstDifference=2, actual=None),
        "The query returns 2 of 4 matching logs. The first omission is at index 2 in block 7.",
        "查询只返回 4 条匹配日志中的 2 条，索引 2 处首次漏掉第 7 块的日志。"),
    ("workers", "examples/workers-output-bad.json"): Observation(
        1, dict(accepted=False, error="worker_output", ranks=2, jobs=8, combined=[4, 97, 2, 180],
                detail=dict(rank=1, localExpert=0, slot=1, component=0, job=5, offset=1,
                            expected=-11, observed=-10)),
        "Rank 1 returns −10 for job 5, one above the expected −11. Token 2's weighted sum rises from −1 to 2.",
        "进程 1 对任务 5 返回 −10，比预期的 −11 多 1。词元 2 的加权和从 −1 变成 2。"),
    ("workers", "examples/extended/redistributed.json"): Observation(
        0, dict(accepted=True, error=None, ranks=4, experts=4, tokens=4, jobs=8, topK=2,
                combined=[4, 97, -1, 180]),
        "Moving 4 experts from 2 ranks to 4 preserves all 8 job results and all 4 combined outputs.",
        "将 4 个专家从 2 个进程重分配到 4 个进程，8 个任务结果和 4 个合并输出都保持不变。"),
    ("kv-decode", "examples/kv/hole.json"): Observation(
        1, dict(valid=False, error="attention_support", logits=80, logit_changes=22, greedy_changes=0,
                first=dict(frame=1, layer=0, request=0, row=1, query=3,
                           expected=[0, 1, 2, 3], actual=[0, 2, 3])),
        "Layer 0 skips attention slot 1. This changes 22 of 80 logits while every greedy choice stays the same.",
        "第 0 层注意力漏读槽位 1，80 个 logit 中有 22 个改变，贪心选择全部相同。"),
    ("kv-decode", "examples/kv/positions.json"): Observation(
        1, dict(valid=False, error="position", logits=80, logit_changes=0, greedy_changes=0,
                first=dict(frame=0, request=1, row=1, query=0, expected=0, actual=1)),
        "Left-padded request 1 starts at rotary position 1 despite a zero-based contract. All 80 logits agree.",
        "左填充的请求 1 从旋转位置 1 开始，违反从 0 起算的约定，80 个 logit 仍全部相同。"),
    ("kv-decode", "examples/kv/equal.json"): Observation(
        0, dict(_SAME_PROMPT, valid=True, frames=2, queries=4),
        "Two requests share a prompt. Both layers swap their key and value rows correctly. All 32 logits agree.",
        "两条请求的提示词相同、身份不同。两层都正确交换键和值的行，32 个 logit 全部相同。"),
    ("kv-decode", "examples/kv/skipped.json"): Observation(
        1, dict(_SAME_PROMPT, valid=False, error="layer_gather",
                first=dict(field="key", frame=1, layer=1, expected=[[1, 0]], actual=[])),
        "Layer 1 skips the row swap. All 96 cache words and 32 logits still match the correct run.",
        "第 1 层漏掉行交换，96 个缓存字和 32 个 logit 仍与正确运行一致。"),
    ("kv-decode", "examples/kv/wrong.json"): Observation(
        1, dict(_SAME_PROMPT, valid=False, error="layer_gather",
                first=dict(field="key", frame=1, layer=1, expected=[[1, 0]], actual=[[0, 1]])),
        "Layer 1 gathers rows in order 0, 1 when the caller requests 1, 0. All 96 cache words and 32 logits agree.",
        "第 1 层按 0、1 取行，调用方要求的顺序为 1、0。96 个缓存字和 32 个 logit 都相同。"),
    ("intent-batch", "examples/batch/swapped.json"): Observation(
        1, dict(accepted=False, reason="foreignDelivery", eventIndex=4, individual=True, distinctClaims=3,
                conflict=dict(pay=dict(chainId="1", escrow=_POOL_A, orderId="42"),
                              delivery=dict(chainId="137", escrow=_POOL_A, orderId="42"),
                              claim=dict(chainId="10", call="8", logIndex="1"), earlierPayment=None)),
        "All 3 receipts are distinct, but the two orders numbered 42 swap receipts across chains 1 and 137.",
        "3 份凭据各不相同，链 1 和链 137 上的两笔 42 号订单却互换了凭据。"),
    ("intent-batch", "examples/batch/stale.json"): Observation(
        1, dict(accepted=False, reason="poolBalance", eventIndex=4, individual=True,
                conflict=dict(chainId="1", escrow=_POOL_A, observed="110", expected="9")),
        "All 3 orders pass separately. At row 4 the cached balance on chain 1 is 110 while the orders require 9.",
        "3 笔订单逐笔检查都通过。第 4 行链 1 的缓存余额为 110，订单所需余额仅为 9。"),
    ("intent-batch", "examples/pools/stale-credit.json"): Observation(
        1, _credit(2),
        "Row 2 pays 64 into another registered pool on chain 1. A later cached zero hides the remaining 64.",
        "第 2 行向链 1 的另一登记池支付 64，随后缓存中的零掩盖了该池剩余的 64。"),
    ("intent-batch", "examples/pools/actual-credit.json"): Observation(
        1, _credit(2),
        "The pool accurately reports 64. The payment at row 2 still violates same-chain isolation.",
        "收款池如实报告余额 64，第 2 行的付款仍违反同链登记池隔离规则。"),
    ("intent-batch", "examples/pools/late-credit.json"): Observation(
        1, _credit(3),
        "A pool pays out all 101 and correctly reports zero. Row 3 then sends it 64 after its last balance read.",
        "托管池付清 101 后如实报告余额为零。最后一次读取余额后，第 3 行又向该池支付 64。"),
    ("intent-batch", "examples/pools/refund-credit.json"): Observation(
        1, _credit(4, refunds=1),
        "Order 7 refunds 64 to its maker at row 4. That address is another registered pool on chain 1.",
        "第 4 行给 7 号订单的发起人退款 64，收款地址是链 1 的另一登记池。"),
    ("intent-batch", "examples/pools/other-chain.json"): Observation(
        0, dict(accepted=True, reason="accepted", individual=True, orders=2, payments=2,
                pools=[dict(chainId="1", escrow=_POOL_A, funded="64", paid="64", refunded="0"),
                       dict(chainId="137", escrow=_POOL_B, funded="101", paid="101", refunded="0")]),
        "The payment of 64 on chain 1 passes. The same address is registered as a pool only on chain 137.",
        "链 1 上的 64 单位付款通过核验。相同地址只在链 137 登记为托管池。"),
    ("ties", "examples/ties/shifted.json"): Observation(
        1, dict(_VIEW, losses=["18", "18"], update_differences=6),
        "The head offset moves from 2 to 4. Loss and gradients agree, yet 6 of 8 cells differ after SGD.",
        "输出头偏移从 2 移到 4。两边损失均为 18，梯度一致，SGD 更新后 8 个存储位置中有 6 个不同。"),
    ("ties", "examples/ties/silent.json"): Observation(
        1, dict(_VIEW, losses=["-383", "-383"], update_differences=0),
        "Weight decay masks the shift in SGD. Adding one to each parameter would expose 4 differing cells out of 8.",
        "实测 SGD 步中权重衰减掩盖了偏移变化。若给每个参数加一，8 个存储位置中会有 4 个不同。"),
    ("vnni", "examples/vnni-swap.json"): Observation(
        1, dict(_SWAP, replay=True, output=37626, onnx=37626, delta=0),
        "Two input lanes hold 255. Swapping weights 127 and 100 still yields 37,626 in both C and ONNX.",
        "打包权重 127 与 100 互换，布局出错。两个输入通道都为 255，C 与 ONNX 仍都输出 37,626。"),
    ("vnni", "examples/vnni-probe.json"): Observation(
        1, dict(_SWAP, replay=False, output=7791, onnx=906, delta=6885),
        "Setting input byte 0 to zero exposes the swap. C returns 7,791 and ONNX returns 906, a gap of 6,885.",
        "将第 0 个输入字节从 255 改为 0 后，同一权重交换使 C 输出 7,791，ONNX 输出 906，相差 6,885。"),
    ("kv-cache", "examples/drift.json"): Observation(
        1, dict(accepted=False, reason="version_reuse", firstBad=6, logitChanges=12),
        "Changing the first token exposes the stale prefix. All twelve final logits differ.",
        "改变首个 token 后，旧前缀导致末轮全部 12 个 logit 不同。"),
    ("kv-cache", "examples/stale.json"): Observation(
        1, dict(accepted=False, reason="projection_words", firstBad=7, logitChanges=0),
        "After reset one forward reads up[4,1] from version 7. All 36 logits still agree.",
        "清空缓存后一次前向仍读到版本 7 的 up[4,1]，36 个 logit 全部吻合。"),
    ("ai-metering", "examples/pending.json"): Observation(
        1, dict(accepted=False, status="pending", pending=[11], providerObservedNanoUSD=2240000,
                retailPostedNanoUSD=3360000, shifted=[]),
        "Attempt 11 is missing from the provider statement. The customer debits match but the cost cannot close.",
        "服务商明细缺失第 11 次尝试。客户扣款正确，成本仍待核实。"),
    ("nccl-trace", "examples/masked.json"): Observation(
        1, dict(accepted=False, reason="parameter_order", namedMean=True, layoutMatch=False,
                wrongNamedWords=0, totals=[16, 16, 24, 24]),
        "Equal derivatives hide the parameter swap. Every observed gradient agrees while slot names differ.",
        "相等的导数掩盖了参数次序互换。每个梯度值都相符，槽位名称仍错配。"),
    ("paid-inference", "examples/pending.json"): Observation(
        0, dict(accepted=True, pendingIds=[7075], doneIds=[], charges=1, runs=1, collected=29000),
        "One authorized, paid job is still waiting for delivery. Accounting for pending work is valid.",
        "一个已授权且已收费的任务仍待交付。记录正确保留了这笔待办。"),
    ("paid-inference", "examples/duplicate.json"): Observation(
        1, dict(accepted=False, charges=2, runs=1, collected=58000, chargeCountMismatch=[7075]),
        "A valid new nonce pays for job 7075 a second time. Only one execution was stored.",
        "任务 7075 使用另一个有效 nonce 再次付款，实际只保存了一次执行。"),
    ("rosbag", "examples/drift.json"): Observation(
        1, dict(accepted=False, valuesMatch=False, consumerMatches=True, transport=True, timely=True,
                conflicts=[dict(point=6, applied=1, expected=5, sourceXYZ=[11, 3, 1], replayXYZ=[13, 3, 1])]),
        "Moving the input point by one exposes the earlier transform. Expected x is 11 and replay returns 13.",
        "输入坐标移动一个单位后，旧变换导致 x 的实测值为 13，预期值为 11。"),
}
