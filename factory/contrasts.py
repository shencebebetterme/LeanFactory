"""Generate the measured cases in the offline reader."""
from .pair_cases import PAIRS
from .projects import HERE, Failure


def contrasts(rows):
    cases = {e["label"]: (name, e) for name, row in rows.items()
             for e in row["certificate"]["profiles"] if e.get("pair")}
    if cases.keys() != PAIRS.keys():
        raise Failure("paired profile set differs from the directory")
    lines = []
    for key, (name, r) in cases.items():
        a, b, f = (i["url"] for i in r["inputs"])
        lines.append(f"| [{name}](../PROJECTS.md#{name})<br>`{key}` | [A]({a}) · [B]({b}) · "
                     f"[Fault · 反例]({f})<br>[`{r['rule']}`]({r['proofUrl']}) | {r['en']}<br>{r['zh']} |")
    n = len(cases)
    stats = f"**{n} paths · {3*n} recordings · {6*n} rejected proof swaps**"
    text = (HERE / "factory/contrasts.md.in").read_text()
    return text.replace("@@STATS@@", stats).replace("@@TABLE@@", "\n".join(lines))
