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
from .industrial_views import industrial_views
from .pair_cases import PAIRS
from .projects import HERE, OWNER, TOOLCHAIN, Failure, read_lock, read_json
from .settlement import observations
from .recordings import recordings
from .scorecard import certificates
from .tour import record

GROUPS = {"new": ("New", "新建"), "extended": ("Extended", "扩展"), "existing": ("Existing", "已有")}

PUBLICATIONS = (
    ("2612.12386v1", "Exact Scale Selection for MXINT8 with lean-microscaling",
     ("lean-microscaling",)),
    ("2612.12388v1", "Optimal Repairs for Saturating Byte Dot Products with lean-quantization and lean-quant-audit",
     ("lean-quantization", "lean-quant-audit")),
    ("2612.12390v1", "Exact Robust Capacity for Top-k Expert Routing with lean-moe-routing",
     ("lean-moe-routing",)),
    ("2612.12391v1", "Reusing RustCrypto ML-KEM Proofs Across Compiler Builds with lean-ml-kem-ntt",
     ("lean-ml-kem-ntt",)),
    ("2612.12392v1", "Exact Timestamp Pruning and Nested Row Provenance with lean-parquet and lean-apache-arrow",
     ("lean-parquet", "lean-apache-arrow")),
    ("2612.12393v1", "A Complete Binary Test for Window Rewrites in lean-stablehlo",
     ("lean-stablehlo",)),
)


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
        "Run each **Featured replay** from the LeanFactory root. The two commands fetch the pinned project "
        "and check the comparison on its home page. Exit 0 means the expected results, including the rejection, "
        "were reproduced. For **Library demo** and the commands that follow, change to the project root "
        "and run `lake build` first. A Lean file may pass silently.", "",
        "每个项目的**首页案例**都从 LeanFactory 根目录执行。两条命令分别下载锁定版本、复验对照记录。"
        "退出码 0 表示复现了预期结果，包括反例被拒绝。要运行**库内演示**及后续命令，"
        "请进入对应的项目目录，先运行 `lake build`。Lean 文件通过时可以没有输出。", "",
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
                  "| Route · 路线 | Run order · 顺序 |", "|---|---|"])
    for key, route in ROUTES.items():
        order = " → ".join(f"[{n.removeprefix('lean-')}](#{n})" for n in route.projects)
        lines.append(f"| `{key}`<br>{route.en}<br>{route.zh} | {order} |")
    lines.append("")
    for topic, (en, zh) in TOPICS.items():
        lines.extend([f"## {en} · {zh}", ""])
        for name, item in rows.items():
            if item["topic"] != topic:
                continue
            status = " · ".join(GROUPS[item["group"]])
            case = case_for(item)
            label = case["label"]
            lines.extend([f"### {name}", "",
                          f"[`{item['revision'][:9]}`]({item['url']}) · [中文]({item['zhUrl']}) · "
                          f"{status} · {item['modules']} modules · {item['theorems']:,} declarations", "",
                          f"**Featured replay · 首页案例** `{label}` · "
                          f"[Rejected input · 反例]({case['inputs'][2]['url']}) · "
                          f"[Scope](evidence/PREMISES.md#{label}) · [前提](evidence/PREMISES.zh-CN.md#{label})", "",
                          *replay_block(name, label), "", "**Library scope · 项目用途**", "",
                          item["en"] + "<br>", item["zh"], "", "**Library demo · 库内演示**", "",
                          *run_lines(item)])
            if extra := item.get("integration"):
                lines.extend(["**Implementation replay · 实现重放**", "", extra["en"] + "<br>", extra["zh"],
                              "", *run_lines(extra)])
            lines.extend(certificate_lines(item["certificate"]))
    return "\n".join(lines)


BEGIN = "<!-- begin generated directory -->"
END = "<!-- end generated directory -->"


def case_for(item: dict) -> dict:
    """Each project features one checked comparison and its actual rejected input."""
    cases = [p for p in item["certificate"]["profiles"] if "pair" in p]
    if len(cases) != 1:
        raise Failure(f"expected one featured comparison in {item['name']}")
    case = cases[0]
    spec = PAIRS[case["label"]]
    if spec.project != item["name"] or [i["path"] for i in case["inputs"]] != [
        spec.first, spec.second, spec.bad
    ]:
        raise Failure(f"unexpected comparison inputs in {item['name']}")
    return case


def replay_block(name: str, label: str) -> list[str]:
    cmd = "python3 factory.py --root ../one-checkout \\"
    return ["```sh", cmd, f"  clone {name} --https", cmd, f"  certify {name} --profile {label}", "```"]


def first_replay(case: dict, zh: bool) -> list[str]:
    """Use the observed rows of the two equivalent WHERE queries, not the alternate filter."""
    good, _, bad = case["pair"]["observations"]
    if (case["label"] != "groups" or good["scanRows"] != bad["scanRows"]
            or good["full"] != bad["full"] or not good["accepted"] or bad["accepted"]
            or good["lost"] or bad["lost"] != [3] or bad["unjustified"] != [1]):
        raise Failure("review the midnight example after changing the DataFusion comparison")
    scanned = good["scanRows"]
    if zh:
        lines = [
            f"> **两条 DataFusion 查询都扫描了 {scanned} 行。其中一条漏掉了行号 3。**",
            "",
            "在同一份 Parquet 文件中，筛选 1970 年 1 月 3 日前（`R`）、日内时间为 01:00（`T`）的记录。"
            "移动 `IS TRUE` 不应改变通过 `WHERE` 的行。",
            "",
            "| 过滤条件 | 保留组 | 扫描行数 | 返回行号 |",
        ]
    else:
        lines = [
            f"> **Both DataFusion queries scanned {scanned} rows. One missed row ID 3.**",
            "",
            "Select rows before 1970-01-03 (`R`) at 01:00 (`T`) in the same Parquet file. "
            "Moving `IS TRUE` between conditions should preserve every `WHERE` match.",
            "",
            "| Filter | Groups | Scan | Row IDs |",
        ]
    lines.append("|---|---|---:|---|")
    for i, sql, row in [(0, "R AND (T IS TRUE)", good), (2, "(R IS TRUE) AND T", bad)]:
        groups = ", ".join(map(str, row["kept"]))
        hits = ", ".join(map(str, row["hits"]))
        lines.append(f"| [`{sql}`]({case['inputs'][i]['url']}) | {groups} | {row['scanRows']} | {hits} |")
    lines.extend([
        "",
        "第 1 组从 23:00 跨到次日 02:00。只看两个端点的时刻，会漏掉中间的 01:00。"
        "保留组号来自单独执行的扫描节点，返回行号来自完整查询。" if zh else
        "Group 1 spans 23:00 to 02:00 the next day. Checking only the endpoints misses 01:00. "
        "The scan node and the full query ran separately, yielding the group IDs and row IDs respectively.",
        "",
        "在总仓库根目录运行。需要 Git、Bash、Python 3.11+、C 编译器和 [Lean 4.35.0](lean-toolchain)，"
        "无需安装 DataFusion。" if zh else
        "Run from the hub root with Git, Bash, Python 3.11+, a C compiler and [Lean 4.35.0](lean-toolchain). "
        "No DataFusion installation is needed.",
        "",
        *replay_block("lean-parquet", case["label"]),
        "",
        "`groups` 复验三份记录。总仓命令退出 0 表示两份正例通过，表中第二条查询"
        "（`groups-unsafe.json`）按预期被拒绝。" if zh else
        "`groups` checks three recordings. Exit 0 means both positive cases passed and the second query "
        "in the table (`groups-unsafe.json`) was rejected as expected.",
        "",
        "[查看证明和假设](evidence/PREMISES.zh-CN.md#groups) · "
        "[继续追踪 Arrow 写回](examples/scan.zh-CN.md)" if zh else
        "[Inspect the proof and assumptions](evidence/PREMISES.md#groups) · "
        "[Follow the rows into Arrow](examples/scan.md)",
    ])
    return lines


def homepage(rows: dict, zh: bool) -> str:
    def link(name: str, short: bool = False) -> str:
        title = name.removeprefix("lean-") if short else name
        uri = rows[name]["zhUrl" if zh else "url"]
        return f"[{title}]({uri})"

    lang = "zh" if zh else "en"
    count = len(rows)
    paths = sum(1 + len(row["certificate"]["profiles"]) for row in rows.values())
    cases = {name: case_for(row) for name, row in rows.items()}
    archive = f"https://github.com/{OWNER}/LeanFactory/archive/refs/heads/main.zip"
    if zh:
        intro = (
            f"用 **{count} 个 Lean 4 验证库** 检查模型训练、数据处理、以太坊交易和密码学实现。"
            f"[本地复验 {paths} 项检查](evidence/README.md)。"
        )
    else:
        intro = (
            f"**{count} Lean 4 libraries** for AI infrastructure, data pipelines, Ethereum and cryptographic "
            f"implementations. [Replay {paths} checks locally](evidence/README.md)."
        )
    lines = [BEGIN, "", intro, "", *first_replay(cases["lean-parquet"], zh), "",
             "## 按主题找项目" if zh else "## Browse by topic", ""]
    topics = [pair[int(zh)] for pair in TOPICS.values()]
    lines.extend([
        " · ".join(f"[{t}](#{t.lower().replace('&', '').replace(' ', '-')})" for t in topics),
        "",
        "每个项目都选取了[两份正例和一份反例](evidence/COMPARISONS.md)。"
        "点击项目名看分步复现，点击“反例”看输入，点击“前提”看证明范围和仍需信任的部分。" if zh else
        "Each project compares [two accepted inputs and one rejection](evidence/COMPARISONS.md). "
        "Open a project for a walkthrough, **Input** for the rejected record or **Scope** for the assumptions.",
        "",
    ])
    scope = "evidence/PREMISES.zh-CN.md" if zh else "evidence/PREMISES.md"
    for topic, labels in TOPICS.items():
        lines.extend(["### " + labels[int(zh)], "",
                      "| 项目 | 能检查什么，实测发现了什么 |" if zh else
                      "| Project | What to check and what the recording revealed |", "|---|---|"])
        for name, item in rows.items():
            if item["topic"] != topic:
                continue
            case = cases[name]
            replay = f"[{'运行' if zh else 'Run'}](PROJECTS.md#{name})"
            record = f"[{'反例' if zh else 'Input'}]({case['inputs'][2]['url']})"
            assumptions = f"[{'前提' if zh else 'Scope'}]({scope}#{case['label']})"
            action, sep, finding = case[lang].partition("。" if zh else ". ")
            if not sep or not finding or "|" in case[lang]:
                raise Failure(f"expected a task and a finding in {name} ({lang})")
            lines.append(f"| **{link(name)}**<br>{replay} · {record} · {assumptions} | "
                         f"**{action}{sep.rstrip()}**<br>{finding} |")
        lines.append("")
    lines.extend(["<details>", "<summary>推荐阅读路线</summary>" if zh else
                  "<summary>Reading routes</summary>", ""])
    for key, route in ROUTES.items():
        path = " → ".join(link(n, short=True) for n in route.projects)
        lines.append(f"- **{route.zh if zh else route.en}** · `{key}`<br>{path}")
    lines.extend(["", "</details>", "", "<details>",
                  "<summary>项目用途与代表性定理</summary>" if zh else
                  "<summary>Library capabilities and selected theorems</summary>", "",
                  "每个项目选列一条定理。`demo` 实际执行的示例见[运行手册](PROJECTS.md)，"
                  "上方实测案例的证明见各行的“前提”。" if zh else
                  "Each project links to one theorem. The [run guide](PROJECTS.md) lists the commands that `demo` runs. "
                  "For the featured comparisons above, follow **Scope** in each row.",
                  ""])
    for name, item in rows.items():
        shown = item.get("integration", item)
        lines.append(f"- **{link(name, short=True)}** · "
                     f"[`{shown['theorem']}`]({shown['proofUrl']})<br>{item[lang]}")
    lines.extend(["", "</details>", "",
                  f"[从框架重新采集](evidence/SOURCES.md) · [下载离线黄页]({archive})，解压后打开 "
                  "[directory.html](directory.html)" if zh else
                  f"[Recapture framework data](evidence/SOURCES.md) · [Download the offline guide]({archive}) "
                  "and open [directory.html](directory.html)", ""])
    lines.extend([
        "## 论文" if zh else "## Publications", "",
        "以下预印本由 Ce Shen 发布在 Hexagon，均附有 Lean 证明和示例。仓库链接指向 [projects.json](projects.json) 锁定的版本。"
        if zh else
        "These Hexagon preprints by Ce Shen include Lean proofs and examples. "
        "The repository links use the revisions in [projects.json](projects.json).",
        "",
        "| 预印本（2026） | 相关仓库 |" if zh else "| Preprint (2026) | Repositories |",
        "|---|---|",
    ])
    for identifier, title, projects in PUBLICATIONS:
        repos = "<br>".join(link(name) for name in projects)
        lines.append(f"| [{title}](https://hexagonmath.org/{identifier}) | {repos} |")
    return "\n".join([*lines, "", END])


def directory(rows: dict) -> str:
    """A self-contained reader view. Only explicit links navigate away from the file."""
    template = (HERE / "directory/page.html").read_text()
    data = dict(projects=list(rows.values()), topics=TOPICS, groups=GROUPS, tables=gallery(),
                settlement=observations(), recordings=recordings(), joins=joint_views(),
                industrial=industrial_views(),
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
