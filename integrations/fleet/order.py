"""Turn independent request JSONL into an approved launch order without reading cache observations."""
from __future__ import annotations

import argparse
from pathlib import Path
import sys

from factory.acceptance.protocol import digest, encoded, require, sha
from factory.acceptance.trees import read_bytes
from factory.projects import Failure, parse_json
from .policy import plan


def make(model, manifest, text):
    rows = []
    for i, line in enumerate(text.splitlines(), 1):
        require(i <= 64 and line.strip(), "expected up to 64 nonempty JSONL records")
        item = parse_json(line, f"planned launch {i}")
        require(type(item) is dict and item.keys() == {"request", "version", "adapter", "past", "tokens"}
                and type(item["tokens"]) is list, f"unexpected fields in planned launch {i}")
        rows.append({**item, "total": len(item["tokens"])})
    return plan(dict(schema="rollout-fleet-v2", model=model, manifestSHA256=digest(manifest), requests=rows))


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--model", required=True, help="stable model identifier shared by all replicas")
    parser.add_argument("--manifest-sha256", required=True, help="independently approved release.json digest")
    parser.add_argument("--requests", type=Path, required=True, help="one JSON object per launch in issue order")
    parser.add_argument("--out", type=Path, required=True, help="new fleet.json")
    args = parser.parse_args()
    try:
        data = read_bytes(args.requests, 1 << 20)
        order = make(args.model, args.manifest_sha256, data.decode("utf-8"))
        raw = encoded(order)
        with args.out.open("xb") as out:
            out.write(raw)
        sys.stdout.buffer.write(encoded(dict(orderSHA256=sha(raw), launches=len(order["requests"]),
                                            freshTokens=sum(r["total"] - r["past"] for r in order["requests"]))))
        return 0
    except (OSError, Failure, ValueError, TypeError, ArithmeticError, RuntimeError) as exc:
        print(f"invalid deployment order: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
