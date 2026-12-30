"""Expand one of the fixed offline controls from the bundled demonstration."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from .policy import decode, require
from .run import HERE, snapshot

RECORDED = ("good", "misroute", "stale", "alias", "aba", "pending")
CASES = (*RECORDED, "missing", "invalid", "request", "reissue")


def control(case):
    """The live regression checks every RECORDED expansion byte for byte."""
    require(case in CASES, "unknown control")
    raw = snapshot(HERE / "sample")
    docs = {name: decode(data) for name, data in raw.items()}
    cache = docs["cache.json"]
    steps = docs["audit.json"]["steps"]
    if case in ("misroute", "stale", "reissue"):
        old = cache["releases"][0]["up"][17]
        if case != "stale":
            cache["releases"][1]["up"][17] = old
        for i in (7, 8):
            cache["events"][i]["up"][4][1] = old
        if case == "reissue":
            # Synthetic alternate rollout. The order and the entire TP side
            # agree with this consumer but conflict with sample/ at v8.
            docs["release.json"]["approved"][1]["up"][17] = old
            producer = docs["weights.json"]["frames"][1]
            producer["up"][4][1] = old
            rank = producer["workers"][1]
            rank["fused"][4][1] = rank["holdout"][4] = old
    elif case == "pending":
        # End after freeing request 12. The final pool matches a full drain.
        cache["events"] = cache["events"][:8] + [cache["events"][9]]
        steps[9]["snapshot"] = steps[10]["snapshot"]
        docs["audit.json"]["steps"] = steps[:8] + [steps[9]]
    elif case == "alias":
        steps[2]["lanes"][3]["reads"][4] = 108
    elif case == "aba":
        steps[8]["ticket"][0][1] = 1
    elif case == "missing":
        del docs["audit.json"]
    elif case == "request":
        docs["release.json"]["requests"][-1]["request"] = 14
    elif case == "invalid":
        docs["release.json"]["world"] = True
    return {name: (json.dumps(value, indent=2, allow_nan=False) + "\n").encode()
            for name, value in docs.items()}


def materialize(data, folder):
    folder.mkdir(mode=0o700)
    for key, raw in data.items():
        with (folder / key).open("xb") as handle:
            handle.write(raw)


def main():
    cli = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    cli.add_argument("--case", choices=CASES, required=True)
    cli.add_argument("--out", type=Path, required=True)
    args = cli.parse_args()
    try:
        materialize(control(args.case), args.out)
    except (OSError, ValueError) as exc:
        cli.error(str(exc))


if __name__ == "__main__":
    main()
