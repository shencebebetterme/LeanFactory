"""Prepare one rollout approval for the native engine and one or more TP deployments."""
from __future__ import annotations

import argparse
from pathlib import Path
import sys

from factory.acceptance.protocol import digest, encoded, require, sha
from factory.acceptance.trees import inventory, publication
from factory.projects import Failure

from .policy import SCHEMA, check_names, order, pins


def pack(out, native, others, model, versions, layers, expected=None):
    sources = [("native", native)] + [(name, Path(path)) for name, path in others]
    profiles = [k for k, _ in sources]
    check_names(profiles)
    locations = [p.resolve(strict=True) for _, p in sources]
    require(len(set(locations)) == len(profiles) and all(not out.resolve().is_relative_to(p) for p in locations),
            "require separate input directories and a disjoint output")
    with publication(out, None, marker="replicas.json") as (_, stage):
        runs = stage / "runs"
        runs.mkdir()
        inputs, orders = {}, {}
        for name, src in sources:
            files = inventory(src, runs / name)
            orders[name] = pins(name, files)
            inputs[name] = sha(encoded(files))
        contract = order(dict(schema=SCHEMA, profiles=profiles, model=model, layers=layers, versions=versions,
                              orders=orders))
        body = encoded(contract)
        require(expected is None or digest(expected) == sha(body), "owner approval mismatch")
        (stage / "replicas.json").write_bytes(body)
        for name, src in sources:
            require(sha(encoded(inventory(src))) == inputs[name], f"capture changed for {name}")
    return dict(orderSHA256=sha(body), inputs=inputs)


def main():
    cli = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    cli.add_argument("--native", type=Path, required=True)
    cli.add_argument("--serving", action="append", nargs=2, metavar=("LABEL", "DIR"), required=True)
    cli.add_argument("--model", required=True)
    cli.add_argument("--versions", nargs=2, type=int, required=True)
    cli.add_argument("--layers", type=int, required=True)
    cli.add_argument("--expect-order", help="trusted replicas.json SHA-256")
    cli.add_argument("--out", type=Path, required=True)
    args = cli.parse_args()
    try:
        result = pack(args.out, args.native, args.serving, args.model, args.versions, args.layers, args.expect_order)
        sys.stdout.buffer.write(encoded(result))
    except (Failure, OSError, TypeError, LookupError, ValueError, RuntimeError) as exc:
        cli.error(str(exc))


if __name__ == "__main__":
    main()
