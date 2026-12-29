"""Generate the bilingual project directory and its command reference from verified pins."""
from __future__ import annotations

import argparse
from dataclasses import asdict
import json

from .gallery import gallery
from .contrasts import contrasts
from .derivations.review import pages as premise_pages
from .guide import COUNTERS, ENTRIES, INTEGRATIONS, ROUTES, TOPICS, validate_entries
from .joint_views import joint_views
from .projects import HERE, OWNER, TOOLCHAIN, Failure, read_lock, read_json
from .settlement import observations
from .recordings import recordings
from .scorecard import certificates
from .tour import record

GROUPS = {"new": ("New", "新建"), "extended": ("Extended", "扩展"), "existing": ("Existing", "已有")}


def chinese_readme(name: str) -> str:
    if name in ("lean-crypto-tactics", "lean-ml-dsa-codec", "lean-ml-kem-ntt"):
        return "docs/zh.md"
    return "README.zh-CN.md"


def cards() -> dict:
    projects = read_lock()
    validate_entries(projects)
    checked = certificates()
    reports = []
    for filename in ("coverage.json", "examples.json"):
        report = read_json(HERE / "evidence" / filename)
        if (report["toolchain"] != TOOLCHAIN or report["working_tree"] is not False
                or report["errors"] != {} or
                [(r["name"], r["revision"]) for r in report["projects"]] !=
                [(p.name, p.revision) for p in projects]):
            raise Failure(f"expected complete, clean, pinned results in {filename}")
        reports.append(report["projects"])
    result = {}
    for p, audit, demo in zip(projects, *reports, strict=True):
        entry = ENTRIES[p.name]
        if audit["dirty"] is not False or any(type(audit[k]) is not int or audit[k] <= 0
                                              for k in ("modules", "theorems")):
            raise Failure(f"bad audit for {p.name}")
        if demo != record(p, entry, demo["line"], demo.get("integration", {}).get("line")):
            raise Failure(f"stale example for {p.name}")
        blob = f"{p.url}/blob/{p.revision}"
        result[p.name] = dict(**asdict(p), **asdict(entry),
                              url=f"{p.url}/tree/{p.revision}",
                              zhUrl=f"{blob}/{chinese_readme(p.name)}",
                              proofUrl=f"{blob}/{entry.proof}#L{demo['line']}",
                              exampleUrl=f"{blob}/{entry.example}",
                              modules=audit["modules"], theorems=audit["theorems"],
                              certificate=checked[p.name])
        if p.name in COUNTERS:
            case = COUNTERS[p.name]
            result[p.name]["counter"] = dict(**asdict(case), url=f"{blob}/{case.example}")
        if p.name in INTEGRATIONS:
            extra, bad = INTEGRATIONS[p.name]
            line = demo["integration"]["line"]
            result[p.name]["integration"] = dict(
                **asdict(extra), proofUrl=f"{blob}/{extra.proof}#L{line}",
                exampleUrl=f"{blob}/{extra.example}", counter=dict(**asdict(bad), url=f"{blob}/{bad.example}"))
    return {name: result[name] for name in ENTRIES}


def run_lines(item: dict) -> list[str]:
    expectation = f"Exit {item['status']} · 退出码 {item['status']}"
    if item["signal"]:
        expectation += f" · `{item['signal']}`"
    if item["status"]:
        expectation += " · Expected rejection / 预期拒绝"
    lines = [f"[`{item['theorem']}`]({item['proofUrl']}) · [`{item['example']}`]({item['exampleUrl']})", "",
             "```sh", item["command"], "```", "", expectation, ""]
    if case := item.get("counter"):
        lines.extend([f"[Counterexample · 反例]({case['url']}) · {case['en']}<br>{case['zh']}", "",
                      "```sh", case["command"], "```", "",
                      f"Expected exit {case['status']} · 预期退出码 {case['status']} · `{case['signal']}`", ""])
    return lines


def certificate_lines(c: dict) -> list[str]:
    links = " · ".join(f"[`{i['path']}`]({i['url']})" for i in c["inputs"])
    more = " · [Source check · 来源核对](evidence/SOURCES.md)"
    lines = ["**L5 scope · L5 适用范围**" + more, "", c["en"] + "<br>", c["zh"], "",
            f"[`{c['rule']}`]({c['proofUrl']}) · {c['theorems']} certificate declarations · 证书定理声明", "",
            links, "", "```sh", c["commands"], "```", "", "Exit 0 · 退出码 0", "",
            f"**Kernel control · 内核反例** {c['fault']['en']}<br>{c['fault']['zh']}", "",
            "<details><summary>Compiled statements and edit · 编译后的命题与改动</summary>", "",
            "```lean", f"{c['rule']} : {c['ruleType']}", "",
            f"{c['witness']} : {c['witnessType']}", "", f"{c['result']} : {c['resultType']}",
            "```", "", "This edit refutes both the checked fact and the named result. 内核证明同一改动使已验事实和结论都不成立。", "",
            "```lean", "def changed := " + c["fault"]["edit"], "```", "", "</details>", ""]
    for entry in c["profiles"]:
        inputs = " · ".join(f"[`{i['path']}`]({i['url']})" for i in entry["inputs"])
        lines.extend([
            f"<details><summary>{entry['label']} · {entry['rule']}</summary>", "",
            entry["en"] + "<br>", entry["zh"], "",
            f"[`{entry['rule']}`]({entry['proofUrl']}) · [Audit · 核验](evidence/profiles.json)", "",
            inputs, "", "```sh", entry["commands"], "```", "",
            f"Issue · 发证 {entry['issued']} · Verify · 核验 {entry['verified']}", "",
            f"**Kernel control · 内核反例** {entry['fault']['en']}<br>{entry['fault']['zh']}", "",
            "```lean", f"{entry['rule']} : {entry['ruleType']}", "",
            f"{entry['witness']} : {entry['witnessType']}", "",
            f"{entry['result']} : {entry['resultType']}", "```", "",
        ])
        if pair := entry.get("pair"):
            lines.extend([
                "**Assumptions and limits · 前提与边界**", "", pair["limits"]["en"] + "<br>", pair["limits"]["zh"], "",
                "**Second observation · 第二份独立记录**", "", "```sh", pair["peer"], "```", "",
                f"**Recorded failure · 实测反例** Exit 1 · 退出码 1 · `{pair['diagnostic']}`", "",
                "```sh", pair["fault"], "```", "",
                "Lean proves the accepted records differ. Adding a newline, compacting JSON or reversing object keys recursively "
                "preserves the first typed value. The recorded fault refutes both the original check and the named conclusion.<br>",
                "Lean 证明两份通过记录的取值不同。末尾加换行、压紧 JSON 或递归倒序排列对象键，都保持第一份记录的类型化取值。"
                "实测反例使原验收条件和原结论同时失效。", "",
            ])
        lines.extend(["</details>", ""])
    return lines


def catalog(rows: dict | None = None) -> str:
    rows = rows if rows is not None else cards()
    modules, thms = (sum(r[k] for r in rows.values()) for k in ("modules", "theorems"))
    lines = [
        "# Project reference · 项目运行手册", "",
        "[Validation](README.md) · [复现说明](README.zh-CN.md) · "
        "[Examples](evidence/examples.json) · [Library audit](evidence/coverage.json)", "",
        f"**{len(rows)} repositories · {modules:,} modules · {thms:,} theorem declarations**", "",
        "Run `lake build` in the linked revision before each command. A Lean file may pass silently. "
        "The examples below were checked locally. You can also run "
        "`python3 factory.py demo start` from the hub after cloning that route.", "",
        "在对应版本的项目根目录先执行 `lake build`，再运行示例。Lean 文件通过时可以没有输出。"
        "克隆入门路线后，也可在总仓库执行 `python3 factory.py demo start`。", "",
        "Each **L5** entry identifies one tested path, its assumptions, original files and the theorem used. "
        "See the [audit](evidence/README.md) for the grading criteria, "
        "[input substitution tests](evidence/certificates.json) and [live replays](evidence/SOURCES.md).", "",
        "每个 **L5** 条目限定一条已复验的路径，列出假设、原始文件和所用定理。"
        "可查[评级依据](evidence/README.md)、[输入替换试验](evidence/certificates.json)和"
        "[重新采集方法](evidence/SOURCES.md)。", "",
        "Counts cover all audited library modules, including generated and private lemmas. "
        "The hub’s [joint proof](examples/README.md) is separate. "
        "计数含自动生成和私有引理，[联合证明](examples/README.zh-CN.md)单列。声明数量无法衡量标准覆盖率。", ""]
    lines.extend(["## Selected runs · 按路线复现", "",
                  "| Selector | Example group · 组合 | Run order · 顺序 |", "|---|---|---|"])
    for key, route in ROUTES.items():
        order = " → ".join(f"[{n.removeprefix('lean-')}](#{n})" for n in route.projects)
        lines.append(f"| `{key}` | {route.en}<br>{route.zh} | {order} |")
    lines.append("")
    for topic, (en, zh) in TOPICS.items():
        lines.extend([f"## {en} · {zh}", ""])
        for name, item in rows.items():
            if item["topic"] != topic:
                continue
            status = " · ".join(GROUPS[item["group"]])
            lines.extend([f"### {name}", "",
                          f"[`{item['revision'][:9]}`]({item['url']}) · [中文]({item['zhUrl']}) · "
                          f"{status} · {item['modules']} modules · {item['theorems']:,} declarations", "",
                          item["en"] + "<br>", item["zh"], "",
                          *run_lines(item)])
            if extra := item.get("integration"):
                lines.extend(["**Implementation replay · 实现重放**", "", extra["en"] + "<br>", extra["zh"],
                              "", *run_lines(extra)])
            lines.extend(certificate_lines(item["certificate"]))
    return "\n".join(lines)


BEGIN = "<!-- begin generated directory -->"
END = "<!-- end generated directory -->"


def homepage(rows: dict, zh: bool) -> str:
    def link(name: str, short: bool = False) -> str:
        title = name.removeprefix("lean-") if short else name
        uri = rows[name]["zhUrl" if zh else "url"]
        return f"[{title}]({uri})"

    count = len(rows)
    paths = sum(1 + len(row["certificate"]["profiles"]) for row in rows.values())
    archive = f"https://github.com/{OWNER}/LeanFactory/archive/refs/heads/main.zip"
    if zh:
        intro = [
            f"LeanFactory 汇集了 **{count} 个开源 Lean 4 验证库**，涵盖 AI 基础设施、数据系统、以太坊和密码学实现。",
            "",
            f"本仓库锁定各库的版本，提供统一命令，支持在本地[复验 {paths} 组证明](evidence/README.md)。"
            "每个项目都能对照两份正例和一份反例。八条命令还有 24 份配套记录，"
            "其中两次 KV 重排未通过检查，但 Lean 证明逐请求事件流依然相同。",
            "",
            "[运行手册](PROJECTS.md) · [正反例对照](evidence/COMPARISONS.md) · [从框架重新采集](evidence/SOURCES.md) · "
            f"[下载离线黄页]({archive})，解压后打开 [directory.html](directory.html)",
        ]
    else:
        intro = [
            f"LeanFactory brings together **{count} open-source Lean 4 verification libraries** for AI infrastructure, "
            "data systems, Ethereum and cryptographic implementations.",
            "",
            f"This repository pins each library version and provides a single CLI to [replay {paths} proofs locally](evidence/README.md). "
            "Each library has two successful recordings and a failure. Eight commands include 24 more recordings. "
            "Two KV cache runs fail the routing check while provably preserving per-request event streams.",
            "",
            "[Run guide](PROJECTS.md) · [Compare recordings](evidence/COMPARISONS.md) · [Recapture framework data](evidence/SOURCES.md) · "
            f"[Download the offline guide]({archive}) and open [directory.html](directory.html)",
        ]
    lines = [BEGIN, "", *intro, "", "<details>",
             "<summary>推荐阅读路线</summary>" if zh else "<summary>Reading routes</summary>", ""]
    for key, route in ROUTES.items():
        path = " → ".join(link(n, short=True) for n in route.projects)
        lines.append(f"- **{route.zh if zh else route.en}** · `{key}`<br>{path}")
    lines.extend(["", "</details>", "", "## 按主题找项目" if zh else "## Browse by topic", ""])
    for topic, labels in TOPICS.items():
        lines.extend(["### " + labels[int(zh)], "",
                      "| 项目 | 可以检查什么 | 证明与演示 |" if zh else
                      "| Project | What you can check | Proof & example |", "|---|---|---|"])
        for name, item in rows.items():
            if item["topic"] != topic:
                continue
            marker = "" if item["group"] == "existing" else " · " + GROUPS[item["group"]][int(zh)]
            purpose = item["zh" if zh else "en"]
            shown = item.get("integration", item)
            lines.append(f"| {link(name)}{marker} | {purpose} | "
                         f"[`{shown['theorem']}`]({shown['proofUrl']}) · "
                         f"[{'运行' if zh else 'Run'}](PROJECTS.md#{name}) |")
        lines.append("")
    return "\n".join([*lines, END])


def directory(rows: dict) -> str:
    """A self-contained reader view. Only explicit links navigate away from the file."""
    template = (HERE / "directory/page.html").read_text()
    data = dict(projects=list(rows.values()), topics=TOPICS, groups=GROUPS, tables=gallery(),
                settlement=observations(), recordings=recordings(), joins=joint_views(),
                version=TOOLCHAIN.split(":v")[-1],
                routes={k: asdict(v) for k, v in ROUTES.items()},
                base=f"https://github.com/{OWNER}/LeanFactory")
    parts = {
        "STYLE": (HERE / "directory/style.css").read_text(),
        "DATA": json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("<", r"\u003c"),
        "JS": (HERE / "directory/directory.js").read_text(),
    }
    for key, value in parts.items():
        token = "@@" + key + "@@"
        if template.count(token) != 1 or "</script" in value.lower() or "</style" in value.lower():
            raise Failure(f"cannot embed {key}")
        template = template.replace(token, value)
    return template


def outputs() -> dict[str, str]:
    rows = cards()
    result = {"PROJECTS.md": catalog(rows), "directory.html": directory(rows),
              "evidence/COMPARISONS.md": contrasts(rows)}
    result.update(premise_pages(rows))
    for zh, target in ((False, "README.md"), (True, "README.zh-CN.md")):
        original = (HERE / target).read_text()
        if original.count(BEGIN) != 1 or original.count(END) != 1 or original.index(BEGIN) > original.index(END):
            raise Failure(f"missing or duplicate directory markers in {target}")
        result[target] = original.split(BEGIN)[0] + homepage(rows, zh) + original.split(END)[1]
    return result


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--check", action="store_true", help="fail if any generated document is stale")
    check = cli.parse_args().check
    for filename, text in outputs().items():
        path = HERE / filename
        if check:
            if not path.is_file() or path.read_text() != text:
                cli.error(f"stale {filename}, run python3 -m factory.catalog")
        else:
            path.write_text(text)
