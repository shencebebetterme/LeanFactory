"""Build, audit and replay deployment decisions with public commands. No live services needed."""
from __future__ import annotations

import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
from xml.etree import ElementTree as ET

HUB = Path(__file__).resolve().parents[1]
CLI = "factory.acceptance"
REG = CLI + ".registry"
VERDICTS = {0: "accepted", 1: "refuted", 2: "invalid", 3: "pending"}
DIRECTIONS = ("rollout", "iceberg", "credit")
ISSUES = Counter(rollout=1, iceberg=1, nonce=2, transfer=2)


def need(ok, message):
    if not ok:
        raise ValueError(message)


def run(module, *args, code=0):
    p = subprocess.run([sys.executable, "-EBS", "-m", module, *args], cwd=HUB, stdin=subprocess.DEVNULL,
                       capture_output=True, timeout=1800)
    need(p.returncode == code,
         f"{module} {args[0]} returned {p.returncode}, expected {code}\n{(p.stderr or p.stdout)[-1600:]!r}")
    if module in (CLI, REG):
        data = json.loads(p.stderr if code == 2 else p.stdout)
        if "exit" in data or code:
            need((data["exit"], data["status"]) == (code, VERDICTS[code]), "wrong decision")
        return data


def read(path):
    return json.loads(path.read_bytes())


def save(path, data):
    with path.open("x", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False)
        f.write("\n")


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def checks(folder, code, local, summary):
    d = read(folder / "report.json")
    need(d["status"] == VERDICTS[code] and d["exit"] == code, "wrong combined verdict")
    need(d["gate"]["leanchecker"] and d["gate"]["theorems"] >= 15, "missing proof")
    need(len(d["pins"]) == 5, "unexpected checkout selection")
    for name in ("plan", "intent"):
        need(digest(folder / f"{name}.json") == d[f"{name}SHA256"] == summary[f"{name}SHA256"],
             "changed plan or intent")
    for n, h in d["gate"]["sha256"].items():
        need(digest(folder / "gate" / n) == h, "changed joint proof")
    need({r["direction"] for r in d["cases"]} == set(DIRECTIONS), "missing a direction")
    for row in d["cases"]:
        case = folder / "cases" / row["id"]
        raw = read(case / "result.json")
        need(raw["status"] == row["status"] == local, "wrong local verdict")
        need(bool(row["facts"]) == (local == "accepted"), "unexpected reusable facts")
        if row["direction"] == "iceberg":
            details = raw["details"]
            law = (case / details["batchProof"]).read_text()
            theorem = {"accepted": "everyReader", "pending": "missingReader", "refuted": "mismatch"}
            need(details["batchAudit"]["leanchecker"] and
                 f'theorem {theorem[details["readerStatus"]]} ' in law and
                 f'-- batch-sha256 {details["manifestSHA256"]}' in law, "missing required reader proof")
        for name in row["proofs"]:
            need(digest(case / name) == row["artifacts"][name]["sha256"], "changed child proof")
    suite = ET.parse(folder / "junit.xml").getroot()
    n = int(code != 0) + (len(d["cases"]) if local != "accepted" else 0)
    need(int(suite.get("failures")) == len(suite.findall("testcase/failure")) == n, "wrong JUnit failures")
    expected = ISSUES if code == 1 and local == "accepted" else Counter()
    need(Counter(x["kind"] for x in d["conflicts"]) == expected, "wrong duplicated resources")
    need(Counter(d["distinctConflicts"]) == expected, "wrong distinct count")
    return dict(status=d["status"], cases=len(d["cases"]), conflicts=len(d["conflicts"]),
                planSHA256=d["planSHA256"], intentSHA256=d["intentSHA256"], reviewSHA256=digest(folder / "report.json"))


def runtime(folder, refuted):
    """Ensure the decision still exercises the actual false positives we intend to catch."""
    model, table, credit = [read(folder / "cases" / name / "result.json")["details"] for name in DIRECTIONS]
    third, fourth = model["comparisons"][2:]
    need(model["delivery"]["accepted"] and table["evolution"]["nameReuse"]["keptID"] == 2
         and table["evolution"]["nameReuse"]["newID"] == 4 and credit["claimListsEqual"]
         and all(row["status"] == "accepted" for row in credit["checks"].values()), "incomplete observations")
    if refuted:
        w = table["checks"][-1]
        need(model["first"]["kind"] == "staleHit" and third["output"] == [18, 25]
             and third["reference"] == [18, 89] and fourth["output"] == fourth["reference"]
             and fourth["changedLogits"] == [126, 127], "missing generation discrepancy")
        need(w["id"] == "by-name" and w["baseline"]["observedRows"] == w["candidate"]["observedRows"] == 9
             and w["changes"]["removed"] == w["changes"]["added"] == 3, "missing equal-count discrepancy")
        where = credit["first"]["header"]
        a, b = where["primary"], where["peer"]
        need(a["parent"] == b["parent"] and a["height"] == b["height"] == 15 and a["hash"] != b["hash"],
             "missing conflicting confirmation")
    else:
        need(all(not c["changedLayers"] and c["changedLogits"] == [0, 0] for c in model["comparisons"])
             and table["fieldReaders"] == ["pyiceberg", "duckdb", "spark"]
             and len(credit["entries"]) == 2, "incomplete runtime control")


def cutover(folder, refuted):
    model, table, credit = [read(folder / "cases" / name / "result.json")["details"] for name in DIRECTIONS]
    backends = model["replicas"]
    need([b["id"] for b in backends] == ["native", "tp2"] and
         all(b["status"] == "accepted" and b["words"] == 65536 and b["claims"] == 4 for b in backends),
         "incomplete native or TP capture")
    orders, ledger = table["checks"]
    need([c["binding"]["snapshotId"] for c in (orders, ledger)] == [202, 303] and
         all(c["baseline"]["engine"] == "flink-iceberg-bounded" and c["baseline"]["accepted"]
             for c in (orders, ledger)), "missing Flink snapshot")
    if refuted:
        need(sorted(r["key"][1:] for r in model["conflicts"]) == [[0, 42], [1, 42]],
             "missing version-42 conflict")
        need(orders["changes"]["added"] == 1 and ledger["changes"]["removed"] == 6,
             "missing Flink comparison discrepancies")
        w = credit["local"]["merchant"]["journal"]
        need(w["sameTransferDifferentOrder"] and w["extra"]["orderId"] == 4101
             and w["missing"]["orderId"] == 4102 and w["extra"]["delta"] == 1000000,
             "missing Anvil journal witness")
    else:
        need(model["jointStatus"] == "accepted" and len(credit["entries"]) == 2
             and credit["local"]["merchant"]["coverage"]["kernelReceipts"] == 5, "incomplete cutover")


def reproduce(stage, options, code, local):
    owner, locked, plan = stage / "intent.json", stage / "sealed.json", stage / "plan.json"
    intent = run(CLI, "intent", plan, "--out", owner)
    seal = run(CLI, "seal", plan, "--out", locked)
    need(digest(owner) == intent["intentSHA256"] and digest(locked) == seal["planSHA256"], "bad lock")
    args = ["batch", locked, *options, "--expect-intent", digest(owner), "--expect-plan", digest(locked)]
    out = stage / "review"
    status = run(CLI, *args, "--out", out, code=code)
    summary = checks(out, code, local, status)
    if stage.name in {"runtime", "divergence"}:
        runtime(out, stage.name == "divergence")
    if stage.name in {"cutover", "mismatch"}:
        cutover(out, stage.name == "mismatch")
    if stage.name == "waiting":
        report = read(out / "cases/iceberg/result.json")
        rows = report["details"]["checks"]
        need([r["status"] for r in rows] == ["accepted"] * 4 + ["pending"]
             and all(r["binding"] == rows[0]["binding"] and r["expectedRows"] == 17 for r in rows)
             and rows[-1]["candidate"]["engine"] == "flink-iceberg-bounded"
             and "snapshots" not in report, "missing reader became eligible for registration")
    need(run(CLI, *args, "--verify", out, code=code)["replayed"], "review did not replay")
    return summary


def history(out, options):
    target = out / "history.sqlite"
    head = run(REG, "init", target)["headSHA256"]
    for label, case, code in (("first", "sample", 0), ("retry", "sample", 0), ("conflict", "alternate", 1)):
        receipt = out / label
        review = out / case
        plan = review / "sealed.json"
        res = run(REG, "record", target, plan, *options, "--expect-plan", digest(plan),
                  "--expect-intent", digest(review / "intent.json"), "--expect-head", head,
                  "--review", review / "review", "--out", receipt, code=code)
        need(res["alreadyRecorded"] == (label == "retry") and res["recorded"] == (code == 0), "bad registry write")
        need(res["receiptSHA256"] == digest(receipt / "receipt.json"), "incorrect receipt digest")
        if label == "first":
            need(res["headSHA256"] != head, "history did not advance")
        else:
            need(res["headSHA256"] == head, "history should not advance")
        head = res["headSHA256"]
    need((out / "first/receipt.json").read_bytes() == (out / "retry/receipt.json").read_bytes(), "retry changed")
    ledger = read(out / "conflict/receipt.json")
    matches = Counter(c["kind"] for chunk in ledger["overlap"] for c in chunk["conflicts"])
    need(matches == ISSUES and not ledger["addedClaims"], "failed to check historical claims")
    run(REG, "status", target, "--expect-head", head, "--plan", digest(out / "sample/sealed.json"))
    run(REG, "status", target, "--expect-head", "0" * 64, code=2)
    return dict(commits=1, retries=1, conflicts=sum(matches.values()))


def controls(work, options):
    plan = work / "sealed.json"
    target = work / "blocked"
    for which in ("--expect-plan", "--expect-intent"):
        run(CLI, "batch", plan, *options, which, "0" * 64, "--out", target, code=2)
        need(not target.exists(), "published a report after a pin mismatch")
    with TemporaryDirectory() as tmp:
        case = Path(tmp) / "copy"
        shutil.copytree(work / "inputs", case)
        f = case / "credit/merchant/journal.csv"
        f.write_bytes(f.read_bytes() + b"\n")
        run(CLI, "batch", plan, *options, "--inputs", case, "--out", target, code=2)
        need(not target.exists(), "published a report after a different posting")
        old = Path(tmp) / "review"
        shutil.copytree(work / "review", old)
        (old / "gate/Decision.lean").write_text("This is data.\n", encoding="utf-8")
        bad = run(CLI, "batch", plan, *options, "--verify", old, code=2)
        need("different evidence" in bad["error"], "missed changed proof")
    return 4


def main():
    p = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    p.add_argument("out", type=Path, help="new directory for starter inputs, reports, registry and receipts")
    src = p.add_mutually_exclusive_group()
    src.add_argument("--root", type=Path, default=HUB.parent, help="workspace with the five pinned projects")
    src.add_argument("--https", action="store_true", help="fetch fresh project checkouts in OUT/checkouts")
    p.add_argument("--jobs", type=int, default=3, choices=range(1, 17))
    args = p.parse_args()
    out = args.out.absolute()
    out.mkdir(mode=0o700)
    root = out / "checkouts" if args.https else args.root.resolve()
    options = ["--root", root, "--jobs", str(args.jobs)]
    if args.https:
        run(CLI, "setup", *options)
    result = {"schema": 1, "scenarios": {}}
    for label, code in (("sample", 0), ("physical", 0), ("reject", 1),
                        ("runtime", 0), ("divergence", 1), ("cutover", 0), ("mismatch", 1),
                        ("waiting", 3), ("overlap", 1), ("alternate", 0)):
        workspace = out / label
        run(CLI, "init", "--scenario", label, "--root", root, "--out", workspace)
        local = "accepted" if label == "overlap" else VERDICTS[code]
        result["scenarios"][label] = reproduce(workspace, options, code, local)
        print(label, VERDICTS[code], "and byte-identical replay", flush=True)
    result["rejectedEdits"] = controls(out / "sample", options)
    result["history"] = history(out, options)
    save(out / "summary.json", result)
    print("Rechecked owner intent, inputs, reports, JUnit and history. See", out / "summary.json")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, KeyError, subprocess.TimeoutExpired) as exc:
        sys.exit(f"acceptance replay failed: {exc}")
