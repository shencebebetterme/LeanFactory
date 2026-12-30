"""Run the unmodified reconciliation and review CLIs and check the generated evidence."""

from contextlib import ExitStack
import os
from pathlib import Path
import shutil
import subprocess
import sys

from factory.acceptance.protocol import sha
from factory.acceptance.trees import inventory, read_document
from factory.projects import HERE as HUB, parse_json
from integrations.rpc.reconcile import BOOKS

from .install import require
from .reader import serving

FIXTURE = Path(__file__).resolve().parent / "fixture"
SAMPLE = FIXTURE / "credit"
STATUSES = ("accepted", "refuted", "invalid", "pending")


def restore(inputs):
    """Restore only recorded data. The recorded deployment links are derived afresh."""
    inputs.mkdir()
    for label in ("books", "amount-only"):
        for name in BOOKS:
            src = SAMPLE / name
            if label == "amount-only" and name == "merchant/journal.csv":
                src = FIXTURE / "amount-only.csv"
            target = inputs / label / name
            target.parent.mkdir(exist_ok=True, parents=True)
            shutil.copyfile(src, target)
    inventory(SAMPLE / "iris", inputs / "iris")
    shutil.copyfile(FIXTURE / "transactions.json", inputs / "transactions.json")


def invoke(root, inputs, out, code, readers=None):
    env = {k: os.environ[k] for k in ("PATH", "HOME", "ELAN_HOME") if k in os.environ}
    env.update(LEAN_NUM_THREADS="4", GIT_CONFIG_NOSYSTEM="1")
    books = inputs / ("amount-only" if code == 1 else "books")
    cmd = [sys.executable, "-EBS", "-m", "integrations.rpc.reconcile",
           "--root", root, "--books", books, "--iris", inputs / "iris",
           "--transactions", inputs / "transactions.json", "--out", out, "--bulk", "--canonical"]
    with ExitStack() as stack:
        if readers is None:
            cmd.extend(["--recorded", SAMPLE])
        else:
            cmd.append("--live")
            env["LF_SOURCE_RPC"], env["LF_DESTINATION_RPC"] = (
                stack.enter_context(serving(r)) for r in readers)
        child = subprocess.run(cmd, env=env, cwd=HUB, capture_output=True, stdin=subprocess.DEVNULL,
                               timeout=1200)
    if child.returncode != code:
        message = (child.stdout or child.stderr).decode("utf-8", "replace")[-1200:]
        raise ValueError(f"reconcile {out.name} returned {child.returncode}, expected {code}\n{message}")
    summary = parse_json(child.stdout, "collection")
    require(summary["status"] == STATUSES[code] and summary["exit"] == code, "inconsistent exit")
    if code > 1:
        require(not out.exists() and "credits" not in summary, "incomplete capture published a case")
        return summary
    require(summary == read_document(out / "collection.json") and summary["stage"] == "review"
            and summary["transport"] == ("live" if readers else "recorded")
            and summary["bulk"] is True and summary["tokenReads"] == "hash", "unexpected capture mode")
    return summary


def checked(out, summary):
    report = read_document(out / "review/report.json")
    case = out / "review/cases/credit"
    doc = read_document(case / "result.json")
    details = doc["details"]
    local = details["local"]
    [entry] = report["cases"]
    require(sha((out / "review/report.json").read_bytes()) == summary["reportSHA256"] and
            entry["status"] == report["status"] == doc["status"] == summary["status"] and
            report["gate"]["leanchecker"] and details["kernel"]["leanchecker"] and
            (case / "CreditRelease.lean").is_file() and (out / "iris-proof/Proof.lean").is_file(),
            "missing or inconsistent checked evidence")
    require(local["bridge"]["status"] == local["iris"]["status"] == "accepted"
            and local["iris"]["sameRegistration"] and local["iris"]["origin"] == "synthetic-local",
            "expected independently verified plain CCTP burns")
    coverage = local["merchant"]["coverage"]
    require(coverage == dict(allReceipts=True, receipts=5, kernelReceipts=5, logs=13, kernelLogs=13),
            "the complete merchant window must reach the kernel")
    if summary["exit"] == 1:
        require(details["failed"] == ["merchant"] and local["merchant"]["reason"] == "journal"
                and not entry["identities"] and "credits" not in doc, "expected merchant journal refutation")
        return dict(status=doc["status"], reason="merchant journal", credited=0)
    window = details["window"]
    amounts = {k: window[k] for k in ("burned", "fees", "minted", "merchantNet")}
    require(amounts == dict(burned=2_000_027, fees=27, minted=2_000_000, merchantNet=2_000_000)
            and all(details["checks"].values()), "joint acceptance differs from the intended transfer")
    positions = [[e["orderId"], e["blockNumber"], e["transactionIndex"], e["logIndex"], e["fee"]]
                 for e in details["entries"]]
    require(positions == [[4102, 21, 1, 2, 0], [4101, 21, 3, 7, 27]] and
            [r["bridgeLogs"] for r in details["sharedReceipts"] if r["sameReceipt"]] == [4, 6]
            and doc["credits"] == entry["identities"] and [c["logIndex"] for c in doc["credits"]] == [2, 7],
            "wrong credited occurrence")
    return dict(status=doc["status"], credited=len(doc["credits"]), amounts=amounts,
                orderBlockTxLogFee=positions, coverage=coverage)


def pair(root, inputs, stage, reader_pair=None):
    """The same selection, owner intent and observations must support opposite Lean decisions."""
    outcomes, files = {}, []
    requests = None
    for code, name in enumerate(("accepted", "amount-only")):
        out = stage / name
        readers = reader_pair() if reader_pair else None
        summary = invoke(root, inputs, out, code, readers)
        outcomes[name] = checked(out, summary)
        current = summary["selectionSHA256"], summary["intentSHA256"]
        if not code:
            digests = current
            require(inventory(out / "inputs/credit") == inventory(SAMPLE),
                    "fresh native input differs from the pinned recording")
        else:
            require(current == digests, "fault changed payment selection or owner intent")
        files.append(inventory(out / "inputs/credit"))
        if readers:
            seen = dict(source=readers[0].readings(), destination=readers[1].readings())
            require(not requests or seen == requests, "RPC behavior changed between journal variants")
            requests = seen
    require(files[0].keys() == files[1].keys() and [k for k in files[0] if files[0][k] != files[1][k]] ==
            ["merchant/journal.csv"], "more than the SQLite journal changed")
    require((stage / "amount-only/inputs/credit/merchant/journal.csv").read_bytes() ==
            (FIXTURE / "amount-only.csv").read_bytes() and
            (inputs / "transactions.json").read_bytes() == (FIXTURE / "transactions.json").read_bytes(),
            "selection or fault differs from the pinned recording")
    if requests:
        src, dst = requests["source"], requests["destination"]
        require(not src["errors"] and not dst["errors"] and src["bulk"] == []
                and list(src["canonicalBlocks"].values()) == [1]
                and list(dst["canonicalBlocks"].values()) == [3, 2, 2, 2]
                and dst["bulk"] == [dict(height=21, receipts=4, logs=12), dict(height=22, receipts=1, logs=1)],
                "unexpected collector behavior")
    return dict(schema=1, selectionSHA256=digests[0], intentSHA256=digests[1], decisions=outcomes,
                transport="live" if requests else "recorded", requestsPerReview=requests)
