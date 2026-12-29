"""Assemble the bilingual offline example from its checked source and recorded inputs."""
from __future__ import annotations

import argparse
import json

from .projects import HERE


def render() -> str:
    report = json.loads((HERE / "evidence/handoff.json").read_text())
    data = dict(rows=[dict(input=r["input"]) for r in report["rows"]],
                responses=report["experts"]["responses_x32"])
    template = (HERE / "lab/page.html").read_text()
    content = {
        "STYLE": (HERE / "lab/lab.css").read_text(),
        "JS": (HERE / "lab/lab.js").read_text(),
        "DATA": json.dumps(data, separators=(",", ":")),
        "PROOF": (HERE / "examples/Handoff.lean").read_text(),
    }
    for key, value in content.items():
        token = "@@" + key + "@@"
        if template.count(token) != 1 or "</script" in value.lower() or "</style" in value.lower():
            raise ValueError(f"Cannot embed {key}")
        template = template.replace(token, value)
    return template


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--check", action="store_true", help="verify the checked-in offline HTML")
    opts = cli.parse_args()
    path = HERE / "index.html"
    html = render()
    if opts.check:
        if html != path.read_text():
            cli.error("stale index.html, run python3 -m factory.render")
    else:
        path.write_text(html)


if __name__ == "__main__":
    main()
