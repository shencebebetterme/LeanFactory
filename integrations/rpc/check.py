"""Reconcile recorded windows and optionally exercise both Ganache HTTP branches."""
from __future__ import annotations

import argparse
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

from factory.acceptance.protocol import encoded, require, sha
from factory.acceptance.trees import read_document
from factory.projects import HERE, Failure, parse_json
from .reconcile import BOOKS


def fixture(source, work):
    books = work / "books"
    for name in BOOKS:
        target = books / name
        target.parent.mkdir(exist_ok=True, parents=True)
        shutil.copyfile(source / name, target)
    dest = work / "selection"
    result = subprocess.run([sys.executable, "-EBS", "-m", "integrations.rpc", "selection",
                             source, "--out", dest], cwd=HERE, capture_output=True, timeout=60, check=True)
    summary = parse_json(result.stdout, "selection")
    tx = dest / "transactions.json"
    require(summary["selectionOnly"] and summary["iris"] == (source / "iris").is_dir()
            and summary["selectionSHA256"] == sha(tx.read_bytes()), "wrong transaction selection")
    return ["--books", books, "--transactions", tx, "--expect-selection", sha(tx.read_bytes())]


def reconcile(work, root, label, code, *args):
    out = work / label
    p = subprocess.run([sys.executable, "-EBS", "-m", "integrations.rpc.reconcile", "--root", root,
                        "--out", out, *args], cwd=HERE, timeout=600, capture_output=True)
    require(p.returncode == code, f"{label} returned {p.returncode}: {(p.stderr or p.stdout)[-1024:]!r}")
    row = parse_json(p.stdout, "summary")
    require(row["exit"] == code, "wrong receipt exit")
    if code in (2, 3):
        require(not out.exists(), "incomplete acquisition published a case")
    else:
        require(read_document(out / "collection.json") == row, "missing collection report")
        if row["stage"] == "iris":
            require((out / row["proof"]).is_file() and not (out / "review").exists()
                    and not (out / "unmatched/bridge/deployment.json").exists(), "published unverified links")
        else:
            review = read_document(out / "review/report.json")
            require(review["exit"] == code and review["gate"]["leanchecker"]
                    and review["intentSHA256"] == row["intentSHA256"], "inconsistent credit outcome")
            require((review["cases"][0]["facts"] == 2) == (code == 0), "unexpected credits")
            subprocess.run([sys.executable, "-EBS", "-m", "factory.acceptance", "batch", out / "plan.json",
                            "--expect-plan", row["planSHA256"], "--expect-intent", row["intentSHA256"],
                            "--verify", out / "review", "--root", root], cwd=HERE, timeout=600, check=True,
                           stdout=subprocess.DEVNULL)
    print(label, row["status"], flush=True)
    return row


def main():
    p = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    p.add_argument("--root", type=Path, default=HERE.parent)
    p.add_argument("--live", action="store_true", help="use local Circle contracts over loopback HTTP")
    args = p.parse_args()
    root = args.root.resolve()
    with TemporaryDirectory() as tmp:
        base = Path(tmp).resolve()
        for plain in (False, True):
            label = "plain" if plain else "hook"
            work = base / label
            sample = HERE / "integrations/credit" / ("sample-iris" if plain else "sample")
            books = fixture(sample, work)
            common = [*books, "--recorded", sample, "--canonical", "--bulk"]
            route = ["--iris", sample / "iris"] if plain else ["--deployment", sample / "bridge/deployment.json"]
            good = reconcile(work, root, label, 0, *common, *route)
            reconcile(work, root, "wrong-approval", 2, *common, *route, "--expect-intent", "0"*64)
            if plain:
                bad = shutil.copytree(sample / "iris", work / "swapped")
                shutil.copyfile(root / "lean-cctp/examples/iris/orders-swapped.json", bad / "orders.json")
                row = reconcile(work, root, "orders", 1, *common, "--iris", bad)
                require(row["stage"] == "iris" and good["stage"] == "review", "wrong Iris decision")
            else:
                missing = work / "missing"
                (missing / "bridge").mkdir(parents=True)
                shutil.copyfile(sample / "bridge/source.json", missing / "bridge/source.json")
                b = read_document(sample / "bridge/destination.json")
                b["receipts"].pop()
                (missing / "bridge/destination.json").write_bytes(encoded(b))
                reconcile(work, root, "missing-receipt", 3, *books, "--recorded", missing, *route)
            if args.live:
                subprocess.run(["node", "integrations/rpc/live.mjs", "--review", "--root", root,
                                *(["--plain"] if plain else []), "--out", work / "local"], cwd=HERE, check=True,
                               timeout=600)


if __name__ == "__main__":
    try:
        main()
    except (Failure, OSError, subprocess.SubprocessError) as exc:
        sys.exit(str(exc))
