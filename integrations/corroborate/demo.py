"""Prepare a local two-provider credit review, including a real fork after the burns."""
from __future__ import annotations

import argparse
from pathlib import Path
import shutil

from factory.acceptance.protocol import encoded
from factory.acceptance.trees import publication, read_document

BASE = Path(__file__).resolve().parent
CASES = ("agree", "fork", "iris", "missing", "pending", "mismatched-books", "bad-credit")


def stage(path, case):
    sample = BASE.parent / "credit" / ("sample-iris" if case == "iris" else "sample")
    shutil.copyfile(BASE / "nodes.json", path / "nodes.json")
    shutil.copytree(sample, path / "primary")
    if case == "missing":
        return
    shutil.copytree(sample, path / "peer")
    if case in ("fork", "agree"):
        fork = read_document(BASE / "fork.json")
        for key in ("primary", "peer"):
            folder = path / key / "bridge"
            spec = read_document(folder / "deployment.json")
            spec["sourceDepth"] = 3
            (folder / "deployment.json").write_bytes(encoded(spec))
            source = read_document(folder / "source.json")
            source["blocks"].append(fork[key if case == "fork" else "primary"])
            (folder / "source.json").write_bytes(encoded(source))
    if case in ("agree", "iris"):
        # Reformat the JSON and change non-accounting RPC metadata on the second copy.
        dst = path / "peer/bridge/destination.json"
        current = read_document(dst)
        current["receipts"][0].pop("cumulativeGasUsed", None)
        dst.write_bytes(encoded(current))
    if case == "pending":
        dst = path / "peer/bridge/destination.json"
        current = read_document(dst)
        current["receipts"].pop()
        dst.write_bytes(encoded(current))
    if case == "mismatched-books":
        books = path / "peer/merchant/journal.csv"
        books.write_bytes(books.read_bytes() + b"\n")
    if case == "bad-credit":
        for key in ("primary", "peer"):
            sheet = path / key / "merchant/balances.csv"
            sheet.write_bytes(sheet.read_bytes().replace(b"1.000000", b"2.000000", 1))


def main():
    cli = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    cli.add_argument("--case", choices=CASES, default="agree")
    cli.add_argument("--out", type=Path, required=True)
    args = cli.parse_args()
    with publication(args.out, None, marker="nodes.json") as (_, path):
        stage(path, args.case)


if __name__ == "__main__":
    main()
