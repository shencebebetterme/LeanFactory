"""Check a CCTP destination mint and the merchant journal for the same occurrence."""
from __future__ import annotations

import argparse
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

from . import proof
from .receipts import full_receipts
from .report import describe, journal_gap
from .runtime import (BRIDGE, CODES, IRIS, command, decode, digest, kernel, locations,
                      materialize, projects, publish, require, snapshot)

# Classify only the importers' fixed error categories. Avoid including raw
# provider errors, file names or other arbitrary customer text in a report.
MISSING = {
    "source requires more descendant blocks": "sourceConfirmations",
    "destination requires more descendant blocks": "destinationConfirmations",
    "source transaction or receipt not available": "sourceTransactionOrReceipt",
    "destination transaction or receipt not available": "destinationTransactionOrReceipt",
    "missing block number or hash": "blockReference",
    "missing or pending last GET for a merchant burn": "irisPending",
}


def child(project, args):
    raw = command(project, [sys.executable, "-BS", *args], codes=tuple(CODES.values()))
    doc = decode(raw.stdout)
    code = raw.returncode
    require(type(doc) is dict and type(doc.get("verified")) is bool, "missing local decision")
    require(doc.get("accepted") is (code == 0), "inconsistent local status")
    require(code == 3 or doc["verified"], "unproved local verdict")
    label = {0: "accepted", 1: "refuted", 3: "pending"}[code]
    info = dict(status=label, verified=doc["verified"])
    if "checks" in doc:
        info["failed"] = sorted(k for k, v in doc["checks"].items() if not v)
    if doc.get("reason") in {"confirmations", "unseenOrder", "missingEvidence", "orphaned", "policy",
                             "headers", "route", "limit", "wallet", "notice", "journal", "posted"}:
        info["reason"] = doc["reason"]
    if not doc["verified"]:
        info["reason"] = MISSING.get(doc.get("reason"), "missingEvidence")
        detail = doc.get("detail", "")
        if type(detail) is str:
            for field, label in (("receipt", "merchantReceipt"), ("transaction", "merchantTransaction"),
                                 ("balanceOf", "merchantWallet")):
                if detail.startswith("missing " + field + " "):
                    info["reason"] = label
    elif doc.get("kind") == "mint":
        counts = {k: doc[k] for k in ("receipts", "logs", "kernelReceipts", "kernelLogs")}
        require(all(type(n) is int and n >= 0 for n in counts.values()), "invalid receipt counts")
        full = counts["receipts"] == counts["kernelReceipts"] and counts["logs"] == counts["kernelLogs"]
        require(doc["allReceipts"] is full, "inconsistent receipt coverage")
        info["coverage"] = dict(allReceipts=full, **counts)
        if code == 1 and info.get("reason") == "journal":
            info["journal"] = journal_gap(doc["ledger"])
    elif doc.get("format") == "cctp-iris-v1":
        info.update(origin=doc["origin"], completedResponses=doc["completedResponses"],
                    destinationTransactions=doc["destinationTransactions"], matched=doc["matched"])
    return info


def registration(raw):
    """Ignore JSON layout and address casing, keeping ordered links and every policy field."""
    config = decode(raw)
    config.setdefault("destinationMinter", "0x" + "00"*20)

    def normalized(value):
        if type(value) is dict:
            return {k: normalized(v) for k, v in value.items()}
        if type(value) is list:
            return list(map(normalized, value))
        return value.lower() if type(value) is str and value.startswith("0x") else value

    return normalized(config)


def iris_check(work, repo, data):
    iris = child(repo, ["scripts/iris.py", *(work / "iris" / name for name in IRIS),
                        *(work / "bridge" / name for name in BRIDGE[1:]), work / "iris/responses",
                        "--write", work / "iris-out"])
    if iris["verified"]:
        # Verify that exactly these saved observations and three RPC inputs were used.
        report = decode((work / "iris-out/report.json").read_bytes())
        for file, raw in data.items():
            if file == "bridge/deployment.json" or file.startswith("merchant/"):
                continue
            name = file.split("/")[-1]
            if file.startswith("iris/responses/"):
                meta = report["inputs"]["responses"][name]
            else:
                meta = report["inputs"][name.removesuffix(".json")]
            require(meta == dict(bytes=len(raw), sha256=digest(raw)), "Iris archive binding mismatch")
        if iris["status"] == "accepted":
            fresh = (work / "iris-out/deployment.json").read_bytes()
            require(report["outputs"]["deployment.json"] == digest(fresh), "invalid Iris deployment")
            iris.update(deploymentSHA256=digest(fresh),
                        sameRegistration=registration(fresh) == registration(data["bridge/deployment.json"]))
    return iris


def decide(work, repos, data):
    materialize(work, data)
    hashes = {name: digest(raw) for name, raw in sorted(data.items())}
    for repo in repos:
        command(repo, ["lake", "build"])
    bridge = child(repos[0], ["scripts/rpc.py", *(work / "bridge" / name for name in BRIDGE),
                              "--write", work / "bridge-out"])
    merchant = child(repos[1], ["scripts/from_rpc.py", work / "merchant", work / "merchant-out"])
    children = dict(bridge=bridge, merchant=merchant)
    if "iris/registration.json" in data:
        children["iris"] = iris_check(work, repos[0], data)
    iris = children.get("iris", {})
    details = dict(inputs=hashes, sharedDestination="merchant/views.json" not in data,
                   local=children)
    prefix = proof.base(work, hashes, bridge["verified"], merchant["verified"], iris.get("verified", False))
    credits = None
    failures = [name for name, child_report in children.items() if child_report["status"] == "refuted"]
    if iris.get("sameRegistration") is False:
        require(bridge["verified"], "Iris deployment differs from supplied unverified bridge policy")
        failures.append("registration")
    if failures:
        status = "refuted"
        details["failed"] = failures
        message = "A proof rules out joint release for the supplied " + " and ".join(failures) + " evidence."
        gap = merchant.get("journal")
        if gap and gap["sameTransferDifferentOrder"]:
            message = (f'The same transfer was posted to order {gap["extra"]["orderId"]} '
                       f'instead of order {gap["missing"]["orderId"]}.')
        source = proof.rejection(prefix, failures, gap)
    elif not all(item["verified"] for item in children.values()):
        status = "pending"
        message = "The supplied evidence is incomplete or lacks CCTP confirmations. No release was proved."
        source = None
    else:
        prefix += full_receipts(work)
        observations = proof.measure(work, repos, prefix)
        status, message, facts, credits = describe(observations)
        require(facts["merchantClosed"] == (merchant["status"] == "accepted"),
                "inconsistent merchant confirmation state")
        source = proof.joint(prefix, status, observations, credits, bool(iris))
        details.update(facts)
    if source:
        details["kernel"] = kernel(work, repos, source)
    return status, details, message, source, credits


def run(folder, out, root):
    source, target = locations(folder, out)
    data = snapshot(source)
    repos = projects(root)
    with TemporaryDirectory(prefix="joint-credit-") as tmp:
        result = decide(Path(tmp).resolve(), repos, data)
    code, payload = publish(target, *result)
    sys.stdout.buffer.write(payload)
    return code


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--input", type=Path, required=True, help="directory of bridge and merchant exports")
    parser.add_argument("--out", type=Path, required=True, help="new output directory")
    parser.add_argument("--root", type=Path, required=True, help="trusted workspace containing the Lean projects")
    args = parser.parse_args()
    try:
        return run(args.input, args.out, args.root)
    except (OSError, ValueError, TypeError, KeyError, IndexError, ArithmeticError, RecursionError,
            subprocess.TimeoutExpired) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    sys.exit(main())
