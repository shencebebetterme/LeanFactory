"""Check the published proof, example and reading links against exact local commits."""
import argparse
import os
from pathlib import Path
import re
from urllib.parse import unquote, urlsplit

from .catalog import cards, chinese_readme
from .gallery import GQA, HALF, gallery
from .guide import ENTRIES, INTEGRATIONS
from .projects import HERE, OWNER, Failure, check_revision, command, read_lock, read_json
from .scorecard import validate_sources
from .tour import proof_line


def local_link(document: Path, href: str) -> None:
    """Check files and the plain-text headings used here. GitHub drops the ampersand in topic headings."""
    url = urlsplit(href)
    target = (document.parent / unquote(url.path)).resolve() if url.path else document.resolve()
    if url.netloc or url.scheme or not target.is_relative_to(HERE) or not target.is_file():
        raise Failure(f"{document.name}: missing or unsafe link {href}")
    if url.fragment:
        headings = re.findall(r"^#+ (.+)$", target.read_text(), re.M)
        slugs = {h.lower().replace("&", "").replace(" ", "-") for h in headings}
        if unquote(url.fragment) not in slugs:
            raise Failure(f"{document.name}: missing heading {href}")


def pinned_link(root: Path, projects: dict, href: str) -> None:
    """Check the commit, object type, path and optional source line in a GitHub URL."""
    parts = urlsplit(href)
    pieces = parts.path.removeprefix(f"/{OWNER}/").split("/", 3)
    if len(pieces) < 3 or pieces[0] not in projects:
        raise Failure(f"unknown project link {href}")
    name, kind, sha = pieces[:3]
    p = projects[name]
    if kind not in ("blob", "tree") or sha != p.revision or not href.startswith(p.url + "/"):
        raise Failure(f"unexpected project revision or link {href}")
    if len(pieces) == 3:
        if kind != "tree" or parts.fragment:
            raise Failure(f"missing file in {href}")
        return
    relative = unquote(pieces[3])
    folder = root / name
    if command(folder, "git", "cat-file", "-t", f"{sha}:{relative}").strip() != kind:
        raise Failure(f"wrong object type {href}")
    if parts.fragment:
        match = re.fullmatch(r"L([1-9]\d*)", parts.fragment)
        if kind != "blob" or not match or int(match[1]) > len((folder / relative).read_text().splitlines()):
            raise Failure(f"bad source line {href}")


def check_docs(root: Path, pins: dict) -> None:
    prefix = f"https://github.com/{OWNER}/"
    archive = prefix + "LeanFactory/archive/refs/heads/main.zip"
    links = {gallery()["roundingUrl"], gallery()["attentionUrl"]}
    for folder in (HERE, HERE / "examples", HERE / "evidence", HERE / "integrations"):
        for document in folder.glob("*.md"):
            for href in set(re.findall(r"\]\(([^)]+)\)", document.read_text())):
                if href.startswith(prefix) and href != archive:
                    links.add(href)
                elif not href.startswith(("http://", "https://")):
                    local_link(document, href)
    for href in sorted(links):
        pinned_link(root, pins, href)
    if not gallery()["roundingUrl"].endswith(f"#L{proof_line(root / 'lean-quantization', HALF)}"):
        raise Failure("wrong source line for the rounding example")
    if not gallery()["attentionUrl"].endswith(f"#L{proof_line(root / 'lean-stablehlo', GQA)}"):
        raise Failure("wrong source line for the attention example")
    print(f"Validated local reading links and {len(links)} distinct pinned GitHub URLs")


def manual_workflows(folders, yaml_module) -> None:
    count = 0
    for folder in folders:
        for path in (folder / ".github/workflows").glob("*"):
            if path.suffix not in (".yml", ".yaml"):
                continue
            data = yaml_module.load(path.read_text(), Loader=yaml_module.BaseLoader)
            events = data.get("on") if isinstance(data, dict) else None
            if not isinstance(events, dict) or list(events) != ["workflow_dispatch"]:
                raise Failure(f"{path} must be manual only")
            count += 1
    print(f"Validated {count} manual workflows across {len(folders)} repositories")


def check(root: Path, yaml_module):
    projects = read_lock()
    rows = cards()
    examples = read_json(HERE / "evidence/examples.json")["projects"]
    for project, example in zip(projects, examples, strict=True):
        folder = root / project.name
        check_revision(folder, project)
        entry = ENTRIES[project.name]
        if proof_line(folder, entry) != example["line"]:
            raise Failure(f"wrong source line in {rows[project.name]['proofUrl']}")
        if project.name in INTEGRATIONS:
            extra, bad = INTEGRATIONS[project.name]
            if proof_line(folder, extra) != example["integration"]["line"]:
                raise Failure(f"wrong integration proof line in {project.name}")
            command(folder, "git", "ls-files", "--error-unmatch", "--", bad.example)
        for target in ["README.md", chinese_readme(project.name), "scripts/check.sh", "LICENSE"]:
            command(folder, "git", "ls-files", "--error-unmatch", "--", target)
            if not (folder / target).is_file():
                raise Failure(f"missing {project.name}/{target}")
        for doc in ("README.md", chinese_readme(project.name)):
            if f"https://github.com/{OWNER}/LeanFactory" not in (folder / doc).read_text():
                raise Failure(f"missing portfolio backlink in {folder / doc}")
        if (folder / "LICENSE").read_bytes() != (HERE / "LICENSE").read_bytes():
            raise Failure(f"unexpected license text in {folder}")
        if not os.access(folder / "scripts/check.sh", os.X_OK):
            raise Failure(f"non-executable local suite in {folder}")
    validate_sources(root)
    check_docs(root, {p.name: p for p in projects})
    if yaml_module:
        manual_workflows([HERE] + [root / p.name for p in projects], yaml_module)
    print(f"Validated proof lines, examples, README files, licenses and suites in {len(rows)} repositories")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("root", type=Path)
    cli.add_argument("--yaml", action="store_true", help="also check workflow YAML using PyYAML")
    opts = cli.parse_args()
    if opts.yaml:
        import yaml
    else:
        yaml = None
    check(opts.root, yaml)
