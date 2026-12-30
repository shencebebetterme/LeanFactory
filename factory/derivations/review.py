"""Link each bilingual source review to the exact certificate and revision it covers."""

from collections import Counter
from pathlib import Path
import re

from ..projects import Failure, HERE, read_json


def entries(cards: dict, notes: dict, evidence: dict) -> dict:
    groups = {}
    seen = set()
    for name, card in cards.items():
        cert = card["certificate"]
        group = {}
        for case in [cert, *cert["profiles"]]:
            key = case.get("label", name)
            index = key + "/R1" if case.get("pair") else key
            proof = evidence.get(index)
            note = notes.get(key)
            if (key in seen or not isinstance(note, dict) or not isinstance(proof, dict)
                    or not card["revision"] == proof["revision"] == note.get("revision")
                    or proof["project"] != name or proof["proofSHA256"] != note.get("proofSHA256")
                    or any(proof[field] != case[field] for field in ("rule", "result", "record", "witness"))):
                raise Failure(f"missing, duplicate or stale source review for {key}")
            seen.add(key)
            path, line = note.get("source"), note.get("line")
            if (type(path) is not str or not re.fullmatch(r"(?:\w+/)*\w+\.lean", path)
                    or type(line) is not int or line <= 0):
                raise Failure(f"invalid supporting reference at {key}")
            for lang in ("zh", "en"):
                detail = note.get(lang)
                if (not isinstance(detail, dict) or set(detail) != {"premise", "argument", "limit"}
                        or any(type(s) is not str or not s.strip() or "\n" in s or "](" in s
                               for s in detail.values())):
                    raise Failure(f"incomplete {lang} review for {key}")
            # The directory also lists refusals and companion inputs. Only link
            # the ordered inputs of this particular starting certificate.
            inputs = case["inputs"][:len(proof["inputs"])]
            if not inputs or [i["path"] for i in inputs] != [i["location"] for i in proof["inputs"]]:
                raise Failure(f"wrong input references at {key}")
            base = case["proofUrl"].split("/blob/")[0] + "/blob/" + card["revision"] + "/"
            group[key] = dict(note=note, case=case, helper=f"{base}{path}#L{line}", inputs=inputs)
        groups[name] = group
    if seen != notes.keys():
        raise Failure("unmatched source reviews")
    return groups


def pages(cards: dict) -> dict[str, str]:
    evidence = read_json(HERE / "evidence/derivations.json")
    groups = entries(cards, read_json(HERE / "factory/derivations/reviews.json"), evidence)
    cases = [row for group in groups.values() for row in group.values()]
    rules = Counter(item["case"]["rule"] for item in cases)
    files = [i["url"] for row in cases for i in row["inputs"]]
    counts = len(cases), len(rules), len(files), len(set(files)), len(evidence)
    # Keep an independent check on the published counts for this release.
    if counts != (90, 74, 105, 104, 163):
        raise Failure("review the scope of the premise guide")
    return {"evidence/PREMISES.md": render(groups, False, counts),
            "evidence/PREMISES.zh-CN.md": render(groups, True, counts)}


def link(label: str, url: str) -> str:
    return f"[{label}]({url})"


def render(groups: dict, zh: bool, counts: tuple[int, ...]) -> str:
    paths, rules, refs, files, proofs = counts

    def choose(en, cn):
        return cn if zh else en

    guide = choose("DERIVATIONS.md", "DERIVATIONS.zh-CN.md")
    out = [
        choose("# What does the certificate prove?", "# 证书究竟证明了什么？"), "",
        " · ".join([link(choose("中文", "English"), choose("PREMISES.zh-CN.md", "PREMISES.md")),
                    link(choose("Proof paths", "证明路径"), guide),
                    link(choose("Primary cases", "主案例"), "certificates.json"),
                    link(choose("Additional cases", "补充案例"), "profiles.json"),
                    link(choose("Validation record", "验证记录"), "README.md")]), "",
        choose("Start with a project or command. Each entry separates the facts checked on the input, "
               "the inference made by the theorem and the assumptions that remain. Source links point "
               "to the exact commits and lines.",
               "可按项目或命令查阅。每一项分别说明对输入直接核对的事实、应用库定理得到的推论，以及仍需信任的条件。"
               "链接指向锁定提交和审阅前提时所用的源码行。"), "",
        choose(f"**{paths} paths use {rules} distinct library theorems.** The two Qwen cases use one "
               "counting rule. Each industrial study checks its baseline and two further successful "
               f"runs under the same rule. The starting cases have {refs} references to {files} distinct "
               f"input files. The [{proofs} compiled proofs](derivations.json) also cover additional "
               "recordings and generated variations.",
               f"**{paths} 条路径用到了 {rules} 个不同的库定理。** 两个 Qwen 案例共用计数定理。新增工业案例中，每个项目"
               f"都对基准样本和另外两份成功记录使用同一条规则。各起始案例按参数顺序共有 {refs} 次输入引用，涉及 {files} 份"
               f"不同的文件。[{proofs} 份编译后的证明记录](derivations.json)还包含其他实测记录与派生输入。"), "",
        choose("A direct comparison can establish an equality on a run. A projection may only select one fact "
               "from a larger checked statement. To assess a stronger claim, read the linked definition and "
               "theorem together. The kernel checks the formal statement. The mapping from a runtime event "
               "to a recorded value still needs evidence.",
               "直接比对可以确立一次运行的等式。投影有时只取出已验证命题中的一项。若要判断是否支持更强的说法，应把对应定义"
               "和最终定理放在一起读。内核检查形式命题，运行时事件与记录值之间的对应仍需实测证据。"), "",
        choose("| Primary case | Other paths in the same project |", "| 主案例 | 同项目的其他路径 |"),
        "| --- | --- |",
    ]
    for project, group in groups.items():
        others = " · ".join(link(k, "#" + k.lower()) for k in group if k != project)
        out.append(f"| [{project}](#{project}) | {others} |")
    out += ["", choose("## Reproduce a result", "## 复验一个结果"), "",
            choose("Run from the trusted hub. The following commands reissue the primary certificate for "
                   "training recovery and the certificates for the continuation experiment. The "
                   "[replay guide](DERIVATIONS.md) explains the output and how to select other projects.",
                   "在可信的总仓内执行。下列命令重新签发训练恢复主案例的证书和连续训练实验的各份证书。"
                   "[复验说明](DERIVATIONS.zh-CN.md)介绍输出字段以及如何选择其他项目。"), "",
            "```sh", "python3 factory.py --root .. clone lean-resharding --https",
            "python3 -S -m factory.derivations --root .. --check lean-resharding", "```", ""]
    for project, group in groups.items():
        for key, item in group.items():
            part = item["note"]["zh" if zh else "en"]
            dep = item["case"]
            rule = link("`" + dep["rule"] + "`", dep["proofUrl"])
            aux = link(choose("Check or supporting lemma", "检查定义或辅助引理"), item["helper"])
            inputs = [link("`" + Path(i["path"]).name + "`", i["url"]) for i in item["inputs"]]
            out += [
                ("## " if key == project else "### ") + key, "", " · ".join([rule, aux, *inputs]), "",
                "- **" + choose("Checked premise", "已核前提") + "** (`" + dep["witness"] + "`) " + part["premise"],
                "- **" + choose("Result", "推论") + "** (`" + dep["result"] + "`) " + part["argument"],
                "- **" + choose("Scope", "边界") + "** " + part["limit"], "",
            ]
    return "\n".join(out)
