"""Verify one set of merchant books against the same cut observed by two providers."""
from __future__ import annotations

import argparse
from itertools import zip_longest
from pathlib import Path
import subprocess
import sys

from factory.acceptance import CODES
from factory.acceptance.protocol import encoded, label, require
from factory.acceptance.trees import inventory, publication, read_document
from factory.projects import HERE, Failure
from integrations.credit.receipts import number, result
from integrations.credit.run import decide
from integrations.credit.runtime import decode, projects, snapshot
from .proof import verify

VARIABLE = {"bridge/source.json", "bridge/destination.json", "merchant/views.json"}


def order(policy):
    require(type(policy) is dict and policy.keys() == {"schema", "primary", "peer"}
            and policy["schema"] == "credit-observers-v1", "expected credit-observers-v1")
    require(label(policy["primary"]).casefold() != label(policy["peer"]).casefold(),
            "use distinct observer labels")
    return policy


def accounts(files):
    return {k: v for k, v in files.items() if k not in VARIABLE}


def cases(folder):
    contents = {p.name for p in folder.iterdir()}
    require({"nodes.json", "primary"} <= contents <= {"nodes.json", "primary", "peer"},
            "expected nodes.json, primary/ and optional peer/")
    policy = order(read_document(folder / "nodes.json", 4096))
    first = snapshot(folder / "primary")
    if "peer" not in contents:
        return policy, first, None
    second = snapshot(folder / "peer")
    require(accounts(first) == accounts(second),
            "use identical approved routes, books and Iris archives for both providers")
    return policy, first, second


def header(data, side):
    # The two RPC importers have already checked these records and the child proofs
    # are still required. This projection proposes a location for the kernel proof.
    for row in decode(data["bridge/" + side + ".json"])["blocks"]:
        item = result(row)
        yield (number(item["number"]), number(item["hash"]), number(item["parentHash"]),
               [number(tx) for tx in item["transactions"]])


def first_header(name, first, second):
    if name not in ("bridge.source", "bridge.destination"):
        return None
    side = name.split(".")[1]

    def summary(row):
        if row is None:
            return None
        return dict(height=row[0], hash=f"0x{row[1]:064x}", parent=f"0x{row[2]:064x}", transactions=len(row[3]))

    for i, (a, b) in enumerate(zip_longest(header(first, side), header(second, side))):
        if a != b:
            return dict(index=i, primary=summary(a), peer=summary(b))
    return None


def evaluate(folder, root, private, stage):
    frozen = private / "frozen"
    files = inventory(folder, frozen, limit=256 << 20)
    policy, first, second = cases(frozen)
    info = dict(observers=policy, observersSHA256=files["nodes.json"]["sha256"])
    if second is None:
        return dict(status="pending", details={**info, "missing": ["peer/"]},
                    summary="Awaiting the second provider's observations.", proofs=[])
    repos = projects(root)
    checks, proofs = {}, {}
    for key, data in (("primary", first), ("peer", second)):
        tmp = private / key
        tmp.mkdir()
        status, details, message, proof, credits = decide(tmp, repos, data)
        checks[key] = dict(status=status, summary=message, details=details)
        if proof:
            proofs[key] = proof
        if key == "primary":
            wanted = credits
        else:
            observed = credits
    require(inventory(folder, limit=256 << 20) == files, "provider inputs changed during review")
    info["checks"] = checks
    states = [x["status"] for x in checks.values()]
    if states != ["accepted", "accepted"]:
        paths = []
        for key, proof in proofs.items():
            name = key.title() + ".lean"
            (stage / name).write_bytes(proof)
            paths.append(name)
        state = "refuted" if "refuted" in states else "pending"
        info["failedObservers"] = [k for k, row in checks.items() if row["status"] != "accepted"]
        return dict(status=state, details=info, proofs=paths,
                    summary=f"Primary credit review {states[0]}. Peer credit review {states[1]}.")
    name, location, audit, source = verify(private, repos, proofs["primary"], proofs["peer"],
                                          info["observersSHA256"], lambda n: first_header(n, first, second),
                                          equal_claims=wanted == observed)
    info.update(kernel=audit, claimListsEqual=wanted == observed)
    (stage / "CreditRelease.lean").write_bytes(source)
    paths = ["CreditRelease.lean"]
    if name:
        info["first"] = dict(kind=name, header=location)
        return dict(status="refuted", details=info, proofs=paths,
                    summary=f"Both local reviews passed. Provider observations differ in {name}.")
    require(wanted and wanted == observed, "unexpected credit projection")
    info.update(entries=checks["primary"]["details"]["entries"], first=None)
    return dict(status="accepted", details=info, proofs=paths, credits=wanted,
                summary=f"Two provider observations agree. {len(wanted)} verified credits counted once.")


def main():
    cli = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    cli.add_argument("--input", type=Path, required=True)
    cli.add_argument("--root", type=Path, default=HERE.parent)
    cli.add_argument("--out", type=Path, required=True)
    args = cli.parse_args()
    try:
        require(not args.input.is_symlink() and not args.out.resolve().is_relative_to(args.input.resolve()),
                "use separate input and report directories")
        with publication(args.out, None, marker="result.json") as (private, stage):
            report = evaluate(args.input, args.root.resolve(), private, stage)
            raw = encoded(dict(schema=1, direction="credit", **report))
            (stage / "result.json").write_bytes(raw)
        sys.stdout.buffer.write(raw)
        return CODES[report["status"]]
    except (Failure, OSError, TypeError, ValueError, LookupError, AttributeError, ArithmeticError,
            RuntimeError, subprocess.TimeoutExpired) as exc:
        cli.error(str(exc))


if __name__ == "__main__":
    sys.exit(main())
