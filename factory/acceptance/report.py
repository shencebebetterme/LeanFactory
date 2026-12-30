"""Offline HTML and JUnit views of the exact same review."""
from __future__ import annotations

from collections import Counter
from html import escape
import json
from pathlib import Path
from xml.etree import ElementTree as ET

from . import BASE
from .trees import read_document


TITLES = {
    "rollout": "Model release / 权重与缓存",
    "iceberg": "Engine upgrade / 引擎升级",
    "credit": "Bridge credit / 跨链到账",
}
STATUS = {"accepted": "Accepted · 通过", "pending": "Pending · 待补证据", "refuted": "Refuted · 拒绝"}
ISSUES = {
    "rollout": "Different projections for the same model, layer and version · 同一版本权重不同",
    "iceberg": "Different row multisets for the same table, snapshot and query · 相同查询结果不一致",
    "nonce": "CCTP nonce consumed twice · 重复使用跨链消息",
    "transfer": "Transfer credited twice · 重复入账",
}


def junit(report):
    suite = ET.Element("testsuite", name="LeanFactory", tests=str(len(report["cases"]) + 1),
                       errors="0", skipped="0")
    for row in report["cases"]:
        test = ET.SubElement(suite, "testcase", name=row["id"], classname="LeanFactory." + row["direction"])
        if row["status"] != "accepted":
            ET.SubElement(test, "failure", type=row["status"], message=row["summary"]).text = (
                f'cases/{row["id"]}/result.json')
    gate = ET.SubElement(suite, "testcase", name="joint decision", classname="LeanFactory.gate")
    if report["status"] != "accepted":
        why = [f'{c["kind"]} {c["first"]["id"]} / {c["again"]["id"]}' for c in report["conflicts"]]
        ET.SubElement(gate, "failure", type=report["status"], message="Review not cleared").text = (
            "\n".join(why) or "See the individual results")
    suite.set("failures", str(len(suite.findall("testcase/failure"))))
    ET.indent(suite)
    return ET.tostring(suite, encoding="utf-8", xml_declaration=True) + b"\n"


def conflict(issue):
    a, b = issue["first"], issue["again"]
    name = lambda row: f'<a href="#case-{row["id"]}">{row["id"]}</a> [#{row["index"]}]'
    fields = " / ".join(map(str, issue["key"]))
    return f"""<li><b>{ISSUES[issue['kind']]}</b>
<div>{name(a)} &amp; {name(b)}</div><code>{escape(fields)}</code></li>"""


def issue_counts(conflicts):
    return {kind: len({tuple(r["key"]) for r in conflicts if r["kind"] == kind}) for kind in ISSUES}


def table(columns, rows):
    if not rows:
        return ""
    head = "".join(f"<th scope=\"col\">{escape(col)}</th>" for col in columns)
    def line(cells):
        return "<tr>" + "".join(f"<td>{escape(str(x) if x is not None else '—')}</td>" for x in cells) + "</tr>"
    content = "".join(line(cells) for cells in rows)
    return f'<div class="grid" tabindex="0"><table><thead><tr>{head}</tr></thead><tbody>{content}</tbody></table></div>'


def value(v, limit=320):
    raw = v if isinstance(v, str) else json.dumps(v, ensure_ascii=False, sort_keys=True)
    return raw if len(raw) <= limit else raw[:limit] + "…"


def finding(title, lines):
    if not lines:
        return ""
    items = "".join(f'<div><dt>{escape(str(k))}</dt><dd>{escape(value(v))}</dd></div>' for k, v in lines)
    return f'<aside><b>{escape(title)}</b><dl>{items}</dl></aside>'


def engine_checks(details):
    checks = details.get("checks", [])
    def observed(item, role):
        obs = item.get(role) or {}
        return obs.get("observedRows", obs.get("reason"))
    def label(item):
        return " ".join(str(item.get(k) or "") for k in ("engine", "version")).strip()
    rows, findings = [], []
    audit = details.get("batchAudit")
    if audit:
        findings.append(finding("Reader coverage / 指定读取器覆盖情况", [
            ("Reader decision / 读数判定", STATUS[details["readerStatus"]]),
            ("Complete pairs / 两端读数齐全", sum(c["candidate"]["accepted"] is not None for c in checks)),
            ("Missing readers / 待补读取器", [c["id"] for c in checks if c["candidate"]["accepted"] is None]),
            ("Audited theorems / 审计定理", audit["theorems"])]))
    layout = details.get("evolution")
    if layout:
        reuse = layout["nameReuse"]
        if reuse:
            findings.append(finding("Reused column name / 旧列名被复用", [
                ("File / 文件", f'{reuse["path"]} [#{reuse["offset"]}]'),
                ("Renamed / 保留原 ID", f'{reuse["originalName"]} → {reuse["keptName"]} (#{reuse["keptID"]})'),
                ("New field / 新列", f'{reuse["originalName"]} (#{reuse["newID"]})'),
                ("By field ID / 按 ID", reuse["byID"]), ("By name / 按列名", reuse["byName"])]))
        findings.append(table(["File / 文件", "Schema ID", "Physical rows / 物理行", "Field IDs / 变化列"],
                              [[f["path"], f["schemaId"], f["records"],
                                ", ".join(str(c["id"]) for c in f["changes"]) or "—"] for f in layout["files"]]))
    for check in checks:
        rows.append([check["id"], check["binding"]["snapshotId"], check["expectedRows"],
                     observed(check, "baseline"), observed(check, "candidate"), check["decision"]])
        before, after = (check.get(k) or {} for k in ("baseline", "candidate"))
        engines = escape(label(before)) + " → " + escape(label(after))
        findings.append(f'<p class="engines"><b>{escape(check["id"])}</b> · {engines}</p>')
        for side, item in (("Baseline / 基线", before), ("Candidate / 候选", after)):
            w = item.get("witness")
            if not w:
                continue
            lines = [("Row / 行", w["row"]), ("Reference / 期望份数", w["expected"]),
                     ("Observed / 实际份数", w["observed"])]
            for key, title in (("survivingLocations", "Visible / 可见位置"),
                               ("maskedLocations", "Deleted / 已删位置")):
                for loc in w.get(key, []):
                    lines.append((title, f'{loc["path"]} [#{loc["position"]}]'))
            findings.append(finding(side + " · " + label(item), lines))
    return table(["Query / 查询", "Snapshot / 快照", "Reference / 参考", "Baseline / 基线", "Candidate / 候选",
                  "Decision / 结果"], rows) + "".join(findings)


def payment_faults(details):
    local = details.get("local") or {}
    faults = [[name, STATUS[item["status"]], item.get("reason") or ", ".join(item.get("failed", ())) or "—"]
              for name, item in local.items() if item["status"] != "accepted"]
    text = table(["Check / 检查", "Result / 结论", "Reason / 原因"], faults)
    gap = local.get("merchant", {}).get("journal")
    if gap:
        for k, title in (("extra", "Excess posting / 多记流水"), ("missing", "Missing posting / 漏记流水")):
            item = gap[k]
            if not item:
                continue
            text += finding(title, [
                ("View / 观察序号", gap["frame"]), ("Order / 订单", item["orderId"]),
                ("Delta / 最小单位", item["delta"]), ("Chain / 链", item["chainId"]), ("Token / 代币", item["token"]),
                ("Block / 区块", item["blockHash"]), ("Tx / 交易", item["txHash"]), ("Log / 日志序号", item["logIndex"])])
    return text


def payments(details):
    rows = details.get("entries", [])
    info = table(["Order / 订单", "Gross / 销毁", "Fee / 费用", "Net / 铸币", "Posted¹ / 入账",
                  "Block / 区块", "Depth / 确认数", "Eligible / 可入账"],
                 [[c.get(k) for k in ("orderId", "gross", "fee", "net", "netOnOrderAndKey", "blockNumber",
                                       "depth", "eligible")] for c in rows])
    if rows:
        info += '<small>¹ Net for the order and transfer in base units · 同单同日志的净入账，按最小单位计</small>'
    info += payment_faults(details)
    for row in rows:
        if row.get("orderId") in details.get("unmatchedOrders", []):
            info += finding(f'Unmatched order / 未匹配订单 {row["orderId"]}', [
                ("Registered / 登记地址", row.get("registeredBeneficiary")),
                ("Recipient / 实际收款", row.get("beneficiary")),
                ("Tx / 目标交易", row.get("transactionHash")), ("Log / 日志序号", row.get("logIndex"))])
    if details.get("observers") and "checks" in details:
        info += table(["Observer / 观察方", "Local review / 单项核验"],
                      [[details["observers"][role], STATUS[details["checks"][role]["status"]]]
                       for role in ("primary", "peer")])
        for role in details.get("failedObservers", []):
            report = details["checks"][role]
            info += finding(details["observers"][role], [("Result / 结论", report["summary"])])
            info += payment_faults(report["details"])
        issue = details.get("first")
        if issue:
            header = issue.get("header") or {}
            lines = [("Field / 字段", issue["kind"]), ("Same credits / 同一组入账", details["claimListsEqual"])]
            for role in ("primary", "peer"):
                block = header.get(role)
                if block:
                    lines.append((details["observers"][role], f'#{block["height"]} · {block["hash"]}'))
            info += finding("Providers disagree / 节点观测不一致", lines)
    return info


def pool(trace):
    return table(["Calls / 请求", "Fresh / 新算", "Reused / 复用", "Blocks hit / 命中块",
                  "Allocated / 分配", "Evicted / 驱逐", "Resets / 清空"],
                 [[trace[k] for k in ("calls", "freshTokens", "reusedTokens", "hits",
                                     "allocations", "evictions", "resets")]])


def serving(details):
    info = ""
    if details.get("replicas"):
        info += table(["Model / 模型", "Versions / 版本", "Required layers / 应有层数"],
                      [[details["model"], details["versions"], details["layers"]]])
        info += table(["Backend / 后端", "Profile / 路径", "Words / 元素", "Identities / 逐层标识",
                       "Local review / 单项", "Issue / 差异"],
                      [[c["id"], c["scope"], c["words"], c["claims"], STATUS[c["status"]],
                        (c["first"] or {}).get("kind")] for c in details["replicas"]])
        info += table(["Version / 版本", "Layer / 层", "Backend / 后端", "SHA-256", "Backend / 后端", "SHA-256"],
                      [[c["key"][2], c["key"][1], c["first"]["id"], c["first"]["value"][:16] + "…",
                        c["again"]["id"], c["again"]["value"][:16] + "…"] for c in details["conflicts"]])
    if "delivery" in details and "monitor" in details:
        delivery, trace = details["delivery"], details["monitor"]
        if "freshTokens" in trace:
            info += pool(trace)
        else:
            stats = trace["stats"]
            info += table(["Ranks / 进程", "Layers / 层", "Words / 元素", "Page hits / 命中页",
                           "Rows read / 读行", "Rows written / 写行"],
                          [[delivery["world"], len(delivery["layers"]), delivery["comparedWords"],
                            stats["prefixPages"], stats["physicalReads"], stats["physicalWrites"]]])
    if details.get("comparisons"):
        info += table(["Request / 请求", "Version / 版本", "Hit / 复用", "Scheduled / 调度", "Blocks / 块",
                       "Output / 输出", "Cold / 冷启动", "KV Δ / 差异层", "Logit Δ / 预填、解码"],
                      [[c["request"], c["version"], c["cached"], c["scheduled"], c["table"],
                        c["output"], c["reference"], c["changedLayers"] or "—", c["changedLogits"]]
                       for c in details["comparisons"]])
    if details.get("scheduler"):
        info += pool(details["scheduler"])
        info += table(["Version / 版本", "Writer / 写请求", "Reader / 读请求", "Prefix / 前缀长度",
                       "V1 block / 调度块", "KV page / 物理页", "Generation / 代次"],
                      [[c[k] for k in ("version", "writer", "request", "prefixTokens", "schedulerBlock",
                                       "deviceBlock", "generation")] for c in details["matchedHits"]])
        if details["physicalAccepted"] and details["schedulerAccepted"] and details.get("first"):
            info += '<p>Both local checks passed. · 两侧单独核验均通过。</p>'
    if details.get("canary"):
        hit = details["canary"]
        info += table(["Version / 版本", "Block / 块", "Generation / 代次", "Writer / 写请求", "Reader / 读请求",
                       "Reused tokens / 复用数"], [[hit.get(k) for k in
                                                ("version", "block", "born", "writer", "reader", "tokens")]])
    issue = details.get("first") or details.get("finding")
    if isinstance(issue, dict):
        point = issue.get("position") if issue.get("kind") == "handoff" else issue
        if not isinstance(point, dict):
            point = issue
        info += finding("First discrepancy / 首个差异 · " + str(issue.get("kind", "")),
                        [(k, v) for k, v in point.items() if k != "kind"])
    return info


def highlights(kind, details):
    if kind == "credit":
        return payments(details)
    if kind == "iceberg":
        return engine_checks(details)
    return serving(details)


def profile(kind, details):
    if kind == "rollout":
        return details.get("scope") or ("Transformers · TP" if "delivery" in details else "WeightSync · KVCache")
    if kind == "credit":
        return "CCTP V2 · ERC-20" + (" · Two providers" if "observers" in details else "")
    return "Iceberg v2" + (" · Field IDs" if details.get("evolution") else "")


def case(dest: Path, row):
    label, state = row["id"], row["status"]
    rel = f"cases/{label}/"
    proofs = "".join(f'<a href="{rel}{escape(p)}">{escape(p)}</a>' for p in row["proofs"])
    data = read_document(dest / rel / "result.json")
    if "proofs/batch/Decision.lean" in row["artifacts"]:
        proofs = (f'<a href="{rel}proofs/batch/Batch.lean">Reader policy · 读取器判据</a>' + proofs)
    if "backends/report.html" in row["artifacts"]:
        proofs = f'<a href="{rel}backends/report.html">Backend reviews · 各后端报告</a>' + proofs
    proofs += "".join(f'<a href="{rel}{escape(p)}">{escape(p)}</a>'
                      for p in row["artifacts"] if p.startswith("diffs/") and p.endswith(".json"))
    preview = json.dumps(data["details"], sort_keys=True, ensure_ascii=False, indent=2)
    if len(preview) > 12000:
        preview = preview[:12000] + "\n… Open result.json for the full record."
    return f"""<article id="case-{label}">
<header><div><small>{TITLES[row['direction']]}</small><h3>{label}</h3></div>
<strong class="{state}">{STATUS[state]}</strong></header>
<span class="profile">{escape(profile(row["direction"], data["details"]))}</span>
<p>{escape(row['summary'])}</p>
{highlights(row['direction'], data['details'])}
<div class="links"><a href="{rel}result.json">result.json</a>{proofs}</div>
<details><summary>Details · 检查明细</summary>
<pre>{escape(preview)}</pre></details>
</article>"""


def page(dest, report):
    rows, issues, state = report["cases"], report["conflicts"], report["status"]
    counts = Counter(r["status"] for r in rows)
    summary = "".join(f"<div><b>{counts[s]}</b>Cases · 单项<br>{STATUS[s]}</div>" for s in STATUS)
    alerts = ""
    if issues:
        counts = issue_counts(issues)
        text = ("Conflicting releases / 冲突版本", "Queries / 冲突查询", "Repeated nonces / 重复消息",
                "Repeated transfers / 重复转账")
        kinds = " &nbsp; · &nbsp; ".join(f"{label} <b>{n}</b>"
                                        for label, n in zip(text, counts.values(), strict=True) if n)
        alerts = (f'<h2>Conflicts between records · 记录冲突</h2><p>{kinds}</p><ol>' +
                  "".join(conflict(item) for item in issues) + "</ol>")
    cards = "".join(case(dest, row) for row in rows)
    css = (BASE / "report.css").read_text(encoding="utf-8")
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'">
<title>LeanFactory · {STATUS[state]}</title><style>{css}</style></head>
<body><main><header><b>LeanFactory</b><small>{report['toolchain']}</small></header>
<div class="decision">Joint decision · 联合结论</div><h1 class="{state}">{STATUS[state]}</h1>
<div class="totals">{summary}<div><b>{len(issues)}</b>Rule hits · 规则命中<br>Conflicts · 冲突</div></div>
<nav class="links"><a href="intent.json">Owner intent</a><a href="plan.json">Plan</a><a href="report.json">Full report</a>
<a href="junit.xml">JUnit</a><a href="gate/Gate.lean">Policy</a>
<a href="gate/Decision.lean">Lean decision</a></nav>
{alerts}<h2>Local checks · 单项验收</h2>{cards}
<footer>Plan SHA-256 <code>{report["planSHA256"]}</code>
<p>Owner intent SHA-256 <code>{report["intentSHA256"]}</code></p>
<p>Each decision covers this input set and its declared scope.
Keep the source recordings for independent replay.</p>
<p lang="zh">结论限本次输入和各项声明的范围。请保留原始记录和审核过的计划，用于独立复核。</p></footer>
</main></body></html>
"""


def render(dest, report):
    (dest / "junit.xml").write_bytes(junit(report))
    (dest / "report.html").write_bytes(page(dest, report).encode())
