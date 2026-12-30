"""Package fresh exercises with the five locked libraries and this hub as offline Git bundles."""
from __future__ import annotations

import argparse
import hashlib
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZIP_DEFLATED, ZIP_STORED, ZipFile, ZipInfo

from ..projects import HERE, TOOLCHAIN, Failure, check_revision
from . import BASE, PROJECTS
from .protocol import encoded, require, sha
from .runner import projects
from .trees import inventory, read_document

ASSETS = BASE / "portable"
EXAMPLES = {
    "runtime": ("运行时复核", "Full vLLM generation, field IDs and two RPC providers", "accepted"),
    "divergence": ("隐蔽差异", "Stale KV, reused column name and competing blocks", "refuted"),
    "cutover": ("切换前验收", "Native and TP weight parity, Flink scans and Anvil receipts", "accepted"),
    "mismatch": ("错误切换", "Conflicting weights, two reader regressions and crossed orders", "refuted"),
    "physical": ("联合验收", "Serving, mixed deletes, Iris and merchant books", "accepted"),
    "reject": ("三处反例", "One discrepancy in each direction", "refuted"),
    "waiting": ("待补证据", "Four Spark passes, missing Flink result and incomplete observations", "pending"),
    "sample": ("基础样例", "Starter cases", "accepted"),
    "alternate": ("另一批记录", "Second batch in isolation", "accepted"),
    "overlap": ("跨批重叠", "Six local passes, six conflicts", "refuted"),
}
HEADINGS = {"accepted": "通过 · Accepted", "pending": "待补 · Pending", "refuted": "拒绝 · Refuted"}


def git(repo, *args):
    try:
        proc = subprocess.run(["git", "-c", "pack.threads=1", "-C", repo, *args], capture_output=True,
                              stdin=subprocess.DEVNULL, timeout=180, check=True)
    except subprocess.CalledProcessError as exc:
        raise Failure(f"Git {args[0]} failed in {repo.name}. Use a complete local checkout.") from exc
    return proc.stdout.decode("utf-8").strip()


def clean(repo):
    require(not repo.is_symlink() and (repo / ".git").exists(), f"expected a real Git checkout in {repo}")
    require(not git(repo, "status", "--porcelain"), f"{repo.name} has uncommitted files")
    require(git(repo, "rev-parse", "--is-shallow-repository") == "false", "need full history for offline restore")
    rev = git(repo, "rev-parse", "--verify", "HEAD")
    require(re.fullmatch("[0-9a-f]{40}", rev), "invalid Git revision")
    return rev


def revisions(root):
    chosen = {"LeanFactory": (HERE, clean(HERE))}
    for item in projects(PROJECTS):
        repo = root / item.name
        check_revision(repo, item)
        require(clean(repo) == item.revision, "project pin changed")
        chosen[item.name] = (repo, item.revision)
    require(len(chosen) == 6, "expected hub and five locked libraries")
    return chosen


def collect_sources(dest, chosen):
    folder = dest / "bundles"
    folder.mkdir()
    for name, (repo, rev) in chosen.items():
        file = folder / (name + ".bundle")
        git(repo, "bundle", "create", "--version=2", file, "HEAD")
        require(git(repo, "bundle", "list-heads", file) == rev + " HEAD", "bundle head changed")
    (dest / "commits.txt").write_text("".join(f"{name} {rev}\n" for name, (_, rev) in chosen.items()))


def index(summary, rev):
    sections = []
    require(summary["scenarios"].keys() == EXAMPLES.keys(), "exercise list changed")
    for key, (title, caption, status) in EXAMPLES.items():
        require(summary["scenarios"][key]["status"] == status, "unexpected result for " + key)
        link = f"examples/{key}/review"
        sections.append(f"""<section><div><a href="{link}/report.html">{title} · {key}</a>
<small>{caption}</small></div><b class="{status}">{HEADINGS[status]}</b>
<nav><a href="{link}/report.json">JSON</a><a href="{link}/junit.xml">JUnit</a>
<a href="{link}/gate/Decision.lean">Lean</a></nav></section>""")
    html = (ASSETS / "index.html.in").read_text()
    return html.replace("@@REV@@", rev[:12]).replace("@@SCENARIOS@@", "\n".join(sections))


def collect_exercises(dest, root, chosen):
    # Only publish the freshly generated public examples. Never package a caller's existing case directory.
    out = dest / "examples"
    run = subprocess.run([sys.executable, "-EBS", "scripts/reproduce_acceptance.py", out, "--root", root],
                         cwd=HERE, stdin=subprocess.DEVNULL, stdout=sys.stderr, timeout=14400)
    require(run.returncode == 0, "example reproduction did not complete")
    summary = read_document(out / "summary.json")
    pins = {k: v for k, (_, v) in chosen.items() if k != "LeanFactory"}
    for name, d in summary["scenarios"].items():
        require(name in EXAMPLES, "unknown exercise")
        report = out / name / "review/report.json"
        info = read_document(report)
        require(sha(report.read_bytes()) == d["reviewSHA256"] and info["pins"] == pins
                and info["toolchain"] == TOOLCHAIN, f"unmatched review for {name}")
    # The evidence receipts suffice. Each team should initialise its own empty registry.
    (out / "history.sqlite").unlink()
    require(set(p.name for p in out.iterdir()) == EXAMPLES.keys() | {"first", "retry", "conflict", "summary.json"},
            "unexpected material in exercise directory")
    (dest / "index.html").write_text(index(summary, chosen["LeanFactory"][1]), encoding="utf-8")
    for f in ("restore.sh", "replay.sh"):
        shutil.copyfile(ASSETS / f, dest / f)


def compress(folder, output):
    files = inventory(folder)
    require("SHA256SUMS" not in files, "unexpected pre-existing checksums")
    checksums = "".join(row["sha256"] + "  " + name + "\n" for name, row in files.items() if "sha256" in row)
    (folder / "SHA256SUMS").write_text(checksums, encoding="ascii")
    expected = {k: v["sha256"] for k, v in files.items() if "sha256" in v}
    expected["SHA256SUMS"] = sha(checksums.encode())
    # Empty evidence directories are observable during byte-for-byte review.
    directories = {name for name in files if name.endswith("/")}
    with ZipFile(output, mode="x") as archive:
        for name in sorted(directories):
            entry = ZipInfo("LeanFactory-acceptance/" + name)
            entry.create_system = 3
            entry.external_attr = (0o40755 << 16) | 0x10
            archive.writestr(entry, b"")
        for name, digest in sorted(expected.items()):
            data = (folder / name).read_bytes()
            require(sha(data) == digest, f"archive input changed at {name}")
            entry = ZipInfo("LeanFactory-acceptance/" + name)
            entry.create_system = 3
            entry.external_attr = (0o100755 if name in ("restore.sh", "replay.sh") else 0o100644) << 16
            archive.writestr(entry, data, compress_type=ZIP_STORED if name.endswith(".bundle") else ZIP_DEFLATED)
    with ZipFile(output) as check:
        require(len(check.namelist()) == len(expected) + len(directories), "incomplete archive")
        require({f.filename for f in check.infolist() if f.is_dir()} ==
                {"LeanFactory-acceptance/" + n for n in directories}, "missing evidence directory")
        for name, digest in expected.items():
            require(sha(check.read("LeanFactory-acceptance/" + name)) == digest, "ZIP read-back differs")
    with output.open("rb") as raw:
        return hashlib.file_digest(raw, "sha256").hexdigest()


def build(root, out):
    require(not os.path.lexists(out) and out.suffix == ".zip", "choose a new ZIP path")
    chosen = revisions(root)
    with TemporaryDirectory(prefix=".acceptance-kit-", dir=out.parent.resolve(strict=True)) as tmp:
        folder = Path(tmp).resolve() / "kit"
        folder.mkdir()
        collect_exercises(folder, root, chosen)
        collect_sources(folder, chosen)
        archive = folder.parent / "kit.zip"
        checksum = compress(folder, archive)
        require(revisions(root) == chosen, "a checkout changed during packaging")
        os.link(archive, out)
    return dict(archive=str(out), sha256=checksum, revision=chosen["LeanFactory"][1], examples=len(EXAMPLES))


def main():
    cli = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    cli.add_argument("--root", type=Path, default=HERE.parent, help="five complete Git checkouts")
    cli.add_argument("--out", type=Path, required=True, help="new ZIP outside tracked paths")
    args = cli.parse_args()
    try:
        sys.stdout.buffer.write(encoded(build(args.root.resolve(), args.out)))
    except (Failure, ValueError, OSError, KeyError, subprocess.SubprocessError) as exc:
        cli.error(str(exc))


if __name__ == "__main__":
    main()
