"""Check exact two-version coverage across vLLM CPU and one or more tensor-parallel serving runs."""
from __future__ import annotations

import argparse
from pathlib import Path
import subprocess
import sys

from factory.acceptance import CODES
from factory.acceptance.plan import Bundle, Input
from factory.acceptance.protocol import digest, encoded, require, sha
from factory.acceptance.runner import execute
from factory.acceptance.trees import inventory, publication, read_document
from factory.projects import Failure, HERE
from .policy import MAX_PROFILES, missing_key, order, pins
from .proof import prove

LIMIT = MAX_PROFILES * (1 << 30) + (1 << 20)


def selection(folder, files, spec):
    """Seal each subtree before dispatch. Nested replica or partial profiles are forbidden."""
    allowed = {"replicas.json", "runs/"} | {"runs/" + name + "/" for name in spec["profiles"]}
    require(all(k in allowed or any(k.startswith(f"runs/{name}/") for name in spec["profiles"]) for k in files),
            "unexpected files outside the ordered profiles")
    cases = []
    for name in spec["profiles"]:
        base = f"runs/{name}/"
        items = {k[len(base):]: v for k, v in files.items() if k != base and k.startswith(base)}
        require(pins(name, items) == spec["orders"][name], "unapproved owner files for " + name)
        cases.append(Input(name, "rollout", folder / "runs" / name, sha(encoded(items))))
    return Bundle(cases, folder / "runs")


def evaluate(root, folder, stage, expected):
    files = inventory(folder, limit=LIMIT)
    pin = files["replicas.json"]["sha256"]
    require(expected is None or digest(expected) == pin, "replica order digest mismatch")
    spec = order(read_document(folder / "replicas.json", 1 << 20))
    batch = selection(folder, files, spec)
    fresh = stage / "backends"
    report = execute(root, batch, fresh, None, 1, None)
    issue = missing_key(spec, report)
    state = "refuted" if issue else report["status"]
    audit = prove(fresh, report, spec, pin, issue, stage / "proofs")
    profiles = []
    for case in report["cases"]:
        local = read_document(fresh / "cases" / case["id"] / "result.json")["details"]
        profiles.append(dict(id=case["id"], status=case["status"], claims=case["facts"],
                             words=local.get("delivery", {}).get("comparedWords"), scope=local.get("scope"),
                             first=local.get("first"), evidenceSHA256=case["evidenceSHA256"]))
    details = dict(model=spec["model"], versions=spec["versions"], layers=spec["layers"],
                   replicas=profiles, scope="vLLM CPU and TP · release coverage", first=issue,
                   orderSHA256=pin, kernel=audit, jointStatus=report["status"],
                   conflicts=report["conflicts"], backendPlanSHA256=report["planSHA256"])
    proofs = ["proofs/" + f for f in audit["sha256"] if f != "Audit.lean"]
    result = dict(schema=1, direction="rollout", status=state, details=details, proofs=proofs)
    if state == "accepted":
        rows = report["cases"][0]["identities"]
        require(all(r["identities"] == rows for r in report["cases"]), "release identity mismatch")
        result["releases"] = rows
        result["summary"] = f"{len(profiles)} verified backends share all {len(rows)} layer and version identities."
    elif issue:
        result["summary"] = f'{issue["profile"]} differs from approved coverage at position {issue["index"]}.'
    elif report["conflicts"]:
        result["summary"] = "Backends disagree about the same model layer and version."
    else:
        result["summary"] = "Uncleared backends: " + ", ".join(
            c["id"] for c in profiles if c["status"] != "accepted")
    require(inventory(folder, limit=LIMIT) == files, "inputs changed during replica review")
    return result


def main():
    cli = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    cli.add_argument("--input", type=Path, required=True)
    cli.add_argument("--root", type=Path, default=HERE.parent)
    cli.add_argument("--out", type=Path, required=True)
    cli.add_argument("--expect-order", help="approved replicas.json SHA-256")
    args = cli.parse_args()
    try:
        require(not args.out.resolve().is_relative_to(args.input.resolve()), "keep outputs outside the inputs")
        with publication(args.out, None, marker="result.json") as (_, stage):
            result = evaluate(args.root.resolve(), args.input, stage, args.expect_order)
            data = encoded(result)
            (stage / "result.json").write_bytes(data)
        sys.stdout.buffer.write(data)
        return CODES[result["status"]]
    except (Failure, OSError, TypeError, ValueError, ArithmeticError, LookupError, AttributeError, RuntimeError,
            subprocess.SubprocessError) as exc:
        cli.error(str(exc))


if __name__ == "__main__":
    sys.exit(main())
