"""Generate the measured cases in the offline reader."""
from .pair_cases import PAIRS
from .observations import OBSERVATIONS
from .related import signed_cases
from .projects import HERE, OWNER, Failure


# Point readers to the actual boundary tests at the same revision as the proof.
BOUNDARIES = {
    "continuation": (
        "tests/test_continuation.py", "Reshard/UpdateConsistency.lean",
        "Edit the same first moment on both branches. A repeated update with equal inputs must be consistent.",
        "同时改错两支的一阶矩。相同输入的重复更新必须一致，这只是确定性运算的必要条件。"),
    "kv-decode": (
        "tests/framework_kv.py", "tests/kv_controls.lean.in",
        "Equal prompts hide a skipped or incorrect gather in all 96 cache words and 32 logits. "
        "The captured K/V indices still differ.",
        "同样的提示词使漏调、错取与正确执行的 96 个缓存值和 32 个 logit 全部相同。实际 K/V 下标仍能区分。"),
    "intent-batch": (
        "tests/test_batch.py", "tests/PoolControls.lean.in",
        "Transfer 64 into a second registered pool. The local policy rejects that payment even if it "
        "arrives after the last debit. The same address on another chain is admissible.",
        "给另一登记池转入 64，即使最后一次转出后才到账也要拒绝。另一条链的相同地址允许使用。"),
    "lifetime": (
        "tests/test_lifetime.py", "tests/Lifetime.lean",
        "Release before destruction. The checker and the independent history predicate agree on "
        "all 19 rejection classes.",
        "销毁前提前释放。独立历史谓词与检查器等价，19 类拒绝均能反证安全条件。"),
    "groups": (
        "scripts/test_groups_live.py", "scripts/test_groups.py",
        "A timestamp at the lower int64 bound can abort capture. The CLI returns 2 and issues no proof.",
        "最小 int64 时间戳可使采集引擎异常。命令返回 2，不签发拒绝证明。"),
    "mxfp4-shards": (
        "tests/safetensors_sdk.py", "tests/test_shards.py",
        "Reject signed zero in shapes or offsets, and unpaired Unicode surrogates, as the pinned SDK does.",
        "与锁定的 SDK 对照，拒绝维度或偏移量中的负零及未配对 Unicode 代理码。"),
    "vnni": (
        "tests/test_vnni.py", "tests/VNNI.lean.in",
        "A weight packing fault already fails the CLI. The capture and joint proof also detect a second "
        "register change from 0 to 42.",
        "权重打包错误已经使检查失败。在此基础上把寄存器从 0 改到 42，采集和联合证明仍能发现第二处错误。"),
    "overlap": (
        "tests/overlap_checks.py", "README.md",
        "Equivalent JSON escapes preserve the embedded operation. The proof still binds the outer file bytes.",
        "等价的 JSON 转义保留内嵌操作的含义。证书仍需匹配外层文件的完整字节。"),
}


def contrasts(rows):
    cases = {e["label"]: (name, e) for name, row in rows.items()
             for e in row["certificate"]["profiles"] if e.get("pair")}
    if cases.keys() != PAIRS.keys():
        raise Failure("paired profile set differs from the directory")
    lines, boundaries, extra, related = [], [], [], []
    count = 0
    for key, (name, r) in cases.items():
        a, b, f = (i["url"] for i in r["inputs"])
        limits = r["pair"]["limits"]
        blob = f"https://github.com/{OWNER}/{name}/blob/{rows[name]['revision']}"
        if key in BOUNDARIES:
            test, detail, en, zh = BOUNDARIES[key]
            boundaries.append(f"| [`{key}`]({blob}/{test}) · [Details · 细节]({blob}/{detail}) | {en}<br>{zh} |")
        for ns, path, item, holds in signed_cases(key, PAIRS[key]):
            actual = ("Holds · 成立" if item.status == 0 else
                      "Stream equality holds, routing fails · 事件流等价，路由条件失效" if holds else
                      "Refuted · 不成立")
            use = " · " + ns.removeprefix("Related")
            file = path.removeprefix("examples/")
            related.append(f"| `{key}`{use}<br>[`{file}`]({blob}/{path}) | {item.status} | {actual} | "
                           f"{item.en}<br>{item.zh} |")
        files = PAIRS[key].captures
        if files:
            links = " · ".join(f"[`{p.removeprefix('examples/')}`]({blob}/{p})" for p in files)
            extra.append(f"| `{key}` | {links} |")
            count += len(files)
        lines.append(f"| [{name}](../PROJECTS.md#{name})<br>`{key}` | [A]({a}) · [B]({b}) · "
                     f"[Fault · 反例]({f})<br>[`{r['rule']}`]({r['proofUrl']}) | {r['en']}<br>{r['zh']} | "
                     f"{limits['en']}<br>{limits['zh']} |")
    n = len(cases)
    if len(related) != len(OBSERVATIONS):
        raise Failure("missing companion observation")
    stats = f"**{n} paths · {3*n+len(related)} recordings · {2*n} JSON variants**"
    text = (HERE / "factory/contrasts.md.in").read_text()
    if not BOUNDARIES.keys() <= cases.keys():
        raise Failure("boundary tests reference an unknown profile")
    # Each command has two 3×3 replay tables. A command with k extra cases
    # also has a (k + 1)×(k + 1) table including the original certification.
    sizes = [1 + len(list(signed_cases(k, PAIRS[k]))) for k in cases]
    other = [size for size in sizes if size > 1]
    values = dict(FORMATS=3*n, SOURCES=n + len(other), CHECKS=18*n + sum(x*x for x in other),
                  TRIOS=n, SWAPS=6*n, REJECTED=12*n + sum(x*(x-1) for x in other))
    for tag, value in values.items():
        text = text.replace(f"@@{tag}@@", str(value))
    return (text.replace("@@STATS@@", stats).replace("@@TABLE@@", "\n".join(lines))
            .replace("@@BOUNDARIES@@", "\n".join(boundaries)).replace("@@EXTRA@@", "\n".join(extra))
            .replace("@@COUNT@@", str(count)).replace("@@RELATED@@", "\n".join(related)))
