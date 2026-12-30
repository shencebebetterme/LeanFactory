"""Offline integration and fault controls. Add --live to recreate every contract observation."""

from __future__ import annotations

import argparse
import csv
from pathlib import Path
import shutil
import sys
from tempfile import TemporaryDirectory

from .capture import CASES, LIVE_ONLY, capture
from .runtime import CODES, HERE, HUB, command, decode, digest, directory, encode, lean, projects, require


def tree(folder):
    return {p.relative_to(folder).as_posix(): p.read_bytes() for p in folder.rglob("*") if p.is_file()}


class Trial:
    def __init__(self, folder, repo):
        self.folder = folder
        self.repo = repo
        self.number = 0

    def run(self, source, status, *, proof=True):
        self.number += 1
        target = self.folder / f"proof{self.number}"
        code = CODES.get(status, 2)
        proc = command(HUB, [sys.executable, "-BS", "-m", "integrations.credit.run", "--input",
                             source, "--root", self.repo, "--out", target], codes=(code,))
        if code == 2:
            require(proc.stderr and not target.exists(), "error must not expose a partially verified result")
            print(f"{source.name} invalid", flush=True)
            return proc.stderr
        raw = tree(target)
        record = decode(raw["result.json"])
        require(proc.stdout == raw["result.json"], "CLI and result disagree")
        require(record["direction"] == "credit" and record["schema"] == 1, "wrong result type")
        require(record["status"] == status and ("credits" in record) == (code == 0), "wrong decision")
        require(set(raw) == {"result.json", *record["proofs"]}, "unexpected output files")
        require(bool(record["proofs"]) == proof, "wrong proof availability")
        require(all(str(self.folder).encode() not in payload for payload in raw.values()), "unstable paths")
        if proof:
            item = raw["CreditRelease.lean"]
            kernel = record["details"]["kernel"]
            require(kernel["leanchecker"] and kernel["theorems"] > 0 and kernel["proofSHA256"] == digest(item),
                    "missing compiled proof replay")
            require(b"#eval" not in item, "diagnostic probe leaked into proof")
        print(f"{source.name} {status}", flush=True)
        return record, raw


def altered_domain(repo, fresh):
    """Change only the first domain in this test process's newly issued theorem."""
    mark = b"def published : List (List Nat) := [[0,"
    require(fresh.count(mark) == 1, "expected one publication")
    altered = fresh.replace(mark, mark[:-2] + b"1,")
    with TemporaryDirectory(prefix="negative-credit-") as work:
        try:
            lean(Path(work), projects(repo), "ShiftedDomain", altered)
        except ValueError as exc:
            require("bridge.credits = published" in str(exc) and "is false" in str(exc),
                    "unexpected reason for rejecting the public row")
            return
        raise ValueError("altered public domain passed the kernel")


def verify_cases(checker, cases):
    expected = {name: "refuted" for name in CASES}
    expected.update(accepted="accepted", fiat="accepted", restored="accepted", iris="accepted",
                    unconfirmed="pending", partial="pending", rollback="pending", receded="pending")
    results = {}
    for name in CASES:
        row, files = checker.run(cases / name, expected[name])
        results[name] = row
        if row["status"] == "accepted":
            for declaration in (b"everyBurn", b"everyCredit", b"consumed", b"uniqueKeys", b"everyShared"):
                require(b"theorem " + declaration in files["CreditRelease.lean"], "missing direct credit proof")
            # Independently recover public identifiers from the source accounting book.
            export = decode((cases / name / "bridge/journal.json").read_bytes())
            credits = []
            for x in sorted(export, key=lambda r: r["key"]["blockNumber"]):
                k, p = x["key"], x["posting"]
                credits.append(dict(sourceDomain=0, nonce=p["nonce"], chainId=p["chainId"],
                                    transactionHash=k["transactionHash"], logIndex=k["logIndex"]))
            require(row["credits"] == credits, "published transfer or full nonce changed")
        if name == "iris":
            require(b"theorem everyIrisOrder" in files["CreditRelease.lean"]
                    and b"theorem irisWindow" in files["CreditRelease.lean"], "unbound Iris evidence")
        if name == "accepted":
            altered_domain(checker.repo, files["CreditRelease.lean"])
            # A retained certificate is never run. Compare only newly issued files.
            moved = shutil.copytree(cases / name, checker.folder / "relocated")
            require(checker.run(moved, "accepted")[1] == files, "path-dependent result")

    details = {k: v["details"] for k, v in results.items()}
    good = details["accepted"]
    require(good["local"]["merchant"]["coverage"]["allReceipts"], "missing full coverage marker")
    require([r["merchantLogs"] for r in good["sharedReceipts"]] == [3, 4]
            and all(r["sameReceipt"] for r in good["sharedReceipts"]), "missing complete bridge logs")
    require([r["view"] for r in details["restored"]["sharedReceipts"]] == [0, 0, 2, 2],
            "losing previously committed views")
    iris = details["iris"]["local"]["iris"]
    require(iris["status"] == "accepted" and iris["sameRegistration"] and
            iris["matched"] == [[True, False], [False, True]]
            and results["iris"]["credits"] == results["fiat"]["credits"], "Iris correlation changed")
    require(details["iris-swapped"]["local"]["iris"]["failed"] == ["orders"], "missed wrong Iris invoice")
    require(good["window"]["burned"] == 2_000_027 and good["window"]["fees"] == 27
            and good["window"]["merchantNet"] == 2_000_000, "fee or amount mismatch")
    require({int(x["nonce"], 16) % (2**64) for x in results["accepted"]["credits"]} == {17}
            and len({x["nonce"] for x in results["accepted"]["credits"]}) == 2, "nonce truncation")
    require([x["logIndex"] for x in results["fiat"]["credits"]] == [1, 1], "wrong FiatToken log")
    require(results["accepted"]["credits"] == results["restored"]["credits"], "reappearance duplicated a key")
    require([v["netChange"] for v in details["restored"]["snapshots"]] ==
            [2_000_000, -2_000_000, 2_000_000], "incorrect reorg adjustments")
    require([v["posted"] for v in details["rollback"]["snapshots"]] ==
            [2_000_000, 0], "orphan still paid")
    for name in ("partial", "unconfirmed", "rollback", "receded"):
        w = details[name]["window"]
        require(w["burned"] == w["merchantNet"] + w["awaitingDepthOrBranch"] + w["fees"],
                "pending conservation")
    require(details["partial"]["unmatchedOrders"] == [4101], "wrong pending order")
    receded = details["receded"]
    require(all(x["status"] == "accepted" for x in receded["local"].values())
            and receded["merchantClosed"] and not receded["bridgeDepthMet"]
            and [e["orderId"] for e in receded["entries"] if not e["bridgeDepthMet"]] == [4101]
            and receded["window"]["merchantNet"] == 2_000_000, "stale bridge confirmation reused")
    for name, cause in (("reassigned", "invoiceRegistry"), ("chain", "destinationChain"),
                        ("transaction", "currentTransfers"), ("block", "currentTransfers"),
                        ("token", "mintToken")):
        d = details[name]
        require(all(x["status"] == "accepted" for x in d["local"].values()), "expected local acceptance")
        require(cause in d["failed"] and d["window"]["merchantNet"] == 2_000_000, "wrong discrepancy")
    require(details["reassigned"]["merchantTransfers"] == good["merchantTransfers"]
            and details["reassigned"]["snapshots"] == good["snapshots"], "expected identical transfers and totals")
    for name in ("block", "transaction"):
        alt = details[name]["merchantTransfers"][0]
        real = good["merchantTransfers"][0]
        require((alt["transactionHash"] == real["transactionHash"]) == (name == "block")
                and alt["blockHash"] != real["blockHash"], "transaction and branch controls conflated")
    require(details["wrong-sql"]["local"]["merchant"]["status"] == "refuted", "missed local SQL fault")


def modify_json(path, action):
    obj = decode(path.read_bytes())
    action(obj)
    path.write_bytes(encode(obj))


def busy_blocks(checker, live):
    require({p.name for p in live.iterdir()} == set(CASES + LIVE_ONLY), "missing live captures")
    ok, _ = checker.run(live / "busy", "accepted")
    coverage = ok["details"]["local"]["merchant"]["coverage"]
    require(coverage == dict(receipts=130, logs=135, kernelReceipts=2, kernelLogs=2, allReceipts=False),
            "merchant coverage was lost on a busy block")
    require(ok["credits"][0]["logIndex"] == ok["details"]["entries"][0]["transactionIndex"] == 128,
            "the in-block offset was lost")
    mismatch, _ = checker.run(live / "busy-offset", "refuted")
    bad, good = mismatch["details"], ok["details"]
    require(all(x["status"] == "accepted" for x in bad["local"].values())
            and bad["unmatchedOrders"] == [4102] and "transactionPositions" in bad["failed"]
            and bad["snapshots"] == good["snapshots"] and bad["merchantTransfers"] == good["merchantTransfers"]
            and bad["entries"][0]["transactionHash"] == good["entries"][0]["transactionHash"]
            and bad["entries"][0]["logIndex"] == 0,
            "same-transaction log offset disagreement not detected")
    require(b"logIndex" in checker.run(live / "busy-local", "invalid"), "expected block index error")


def edit_csv(path, field, action):
    with path.open(newline="") as f:
        rows = list(csv.DictReader(f))
    for row in rows:
        row[field] = action(row)
    with path.open("w", newline="") as f:
        writer = csv.DictWriter(f, list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def partial_evidence(checker, cases):
    for side in ("source", "destination"):
        path = shutil.copytree(cases / "accepted", checker.folder / (side + "-confirmations"))
        modify_json(path / "bridge/deployment.json", lambda d: d.update({side + "Depth": 3}))
        result, _ = checker.run(path, "pending", proof=False)
        require(result["details"]["local"]["bridge"]["reason"] == side + "Confirmations",
                "missing confirmation diagnosis")
    path = shutil.copytree(cases / "accepted", checker.folder / "merchant-missing")
    view = path / "merchant/views.json"
    shutil.copyfile(path / "bridge/destination.json", view)
    modify_json(view, lambda d: d["receipts"].pop())
    result, _ = checker.run(path, "pending", proof=False)
    require(result["details"]["local"]["merchant"]["reason"] == "merchantReceipt",
            "missing merchant receipt diagnosis")
    path = shutil.copytree(cases / "wrong-sql", checker.folder / "partial-proof")
    modify_json(path / "bridge/deployment.json", lambda d: d.update(sourceDepth=3))
    result, files = checker.run(path, "refuted")
    require(not result["details"]["local"]["bridge"]["verified"]
            and b"theorem rejectedMerchant" in files["CreditRelease.lean"],
            "local refutation hidden by unrelated pending evidence")


def receipt_cases(checker, cases):
    def fresh(name, base="accepted"):
        path = shutil.copytree(cases / base, checker.folder / name)
        view = path / "merchant/views.json"
        if not view.exists():
            shutil.copyfile(path / "bridge/destination.json", view)
        return path, view

    def conflict(path):
        result, files = checker.run(path, "refuted")
        d = result["details"]
        require("sharedReceipts" in d["failed"] and all(side["verified"] for side in d["local"].values())
                and b"theorem contradicted" in files["CreditRelease.lean"], "receipt mismatch left unproved")
        return d

    def pruned(view, keep=1):
        for r in view["receipts"]:
            r["logs"] = r["logs"][:keep]

    path, view = fresh("pruned")
    modify_json(view, pruned)
    sample = conflict(path)
    require(sample["failed"] == ["sharedReceipts"]
            and sample["local"]["merchant"]["coverage"]["allReceipts"]
            and sample["window"]["merchantNet"] == 2_000_000
            and [(r["bridgeLogs"], r["merchantLogs"], r["firstDifferentLog"])
                 for r in sample["sharedReceipts"]] == [(3, 1, 1), (4, 1, 1)],
            "two truncated receipts appeared complete")

    path, view = fresh("old-pruned", "rollback")
    modify_json(view, lambda v: pruned(v["views"][0]))
    old = conflict(path)
    require(old["failed"] == ["sharedReceipts"] and old["local"]["merchant"]["status"] == "pending"
            and all(x["view"] == 0 for x in old["sharedReceipts"]), "historical mismatch ignored")

    path, view = fresh("iris-pruned", "iris")
    modify_json(view, lambda v: pruned(v, 2))
    require(conflict(path)["local"]["iris"]["status"] == "accepted", "Iris bypassed receipt comparison")

    def alter(view):
        # Keep the numeric payload but change its encoded length. The ledger
        # only needs word-sized transfer data and cannot see this on its own.
        msg = view["receipts"][0]["logs"][-1]
        msg["data"] = "0x00" + msg["data"][2:]
        view["receipts"][1]["logs"][2]["topics"][1] = "0x" + "00" * 32

    path, view = fresh("opaque-and-topic")
    modify_json(view, alter)
    receipts = conflict(path)["sharedReceipts"]
    require([r["firstDifferentLog"] for r in receipts] == [2, 2], "opaque data or topic ignored")

    def mutate(view):
        # Reorder two non-Transfer logs and preserve their ordinal positions.
        logs = view["receipts"][0]["logs"]
        logs[1], logs[2] = logs[2], logs[1]
        logs[1]["logIndex"], logs[2]["logIndex"] = "0x1", "0x2"
        view["receipts"][1]["logs"][-1]["address"] = "0x" + "12" * 20

    path, view = fresh("sequence-and-emitter")
    modify_json(view, mutate)
    require([r["firstDifferentLog"] for r in conflict(path)["sharedReceipts"]] == [1, 3],
            "non-Transfer log order or emitter ignored")

    path, view = fresh("altered-transaction")
    modify_json(view, lambda v: v["transactions"][0].update(input="0x1234"))
    row = conflict(path)["sharedReceipts"][0]
    require(not row["sameMetadata"] and row["firstDifferentLog"] == -1, "changed calldata accepted")

    def failed(view):
        view["receipts"][0].update(status="0x0", logs=[])
        for w in view["balances"]:
            if w["account"] == "0xe11ba2b4d45eaed5996cd0823791e0c93114882d":
                w["result"] = "0x" + "00"*32

    path, view = fresh("failed-call")
    modify_json(view, failed)
    journal = path / "merchant/journal.csv"
    journal.write_bytes(b"".join(line for line in journal.read_bytes().splitlines(keepends=True)
                                  if b",4102," not in line))
    edit_csv(path / "merchant/balances.csv", "balance",
             lambda row: "0.000000" if row["order_id"] == "4102" else row["balance"])
    row = conflict(path)["sharedReceipts"][0]
    require(row["bridgeStatus"] == 1 and row["merchantStatus"] == 0, "failed transaction accepted")

    def wrap(view):
        view["chainId"] = dict(jsonrpc="2.0", id=1, result=view["chainId"])
        for key in ("transactions", "receipts"):
            view[key] = [dict(jsonrpc="2.0", id=100 + i, result=r) for i, r in enumerate(reversed(view[key]))]

    path, view = fresh("wrapped")
    modify_json(view, wrap)
    result, _ = checker.run(path, "accepted")
    require(all(r["sameReceipt"] for r in result["details"]["sharedReceipts"]), "order-dependent join")


def iris_cases(checker, cases):
    def fresh(name):
        return shutil.copytree(cases / "iris", checker.folder / name)

    path = fresh("iris-registration")
    modify_json(path / "bridge/deployment.json", lambda d: d.update(sourceDepth=1))
    row, files = checker.run(path, "refuted")
    d = row["details"]
    require(all(x["status"] == "accepted" for x in d["local"].values())
            and d["failed"] == ["registration"] and not d["local"]["iris"]["sameRegistration"]
            and b"theorem differentRegistration" in files["CreditRelease.lean"],
            "an independent valid Iris proof was detached from the reviewed deployment")

    path = fresh("iris-pending")
    modify_json(path / "iris/responses/manifest.json", lambda d: d["requests"].append(d["requests"].pop(0)))
    row, _ = checker.run(path, "pending", proof=False)
    require(row["details"]["local"]["iris"]["reason"] == "irisPending", "Iris waiting was bypassed")

    path = fresh("iris-unconsumed")
    modify_json(path / "iris/responses/fast.json",
                lambda d: d["messages"][0].update(attestation="0x" + "11" * 65))
    row, files = checker.run(path, "refuted")
    require(row["details"]["local"]["iris"]["failed"] == ["consumed"]
            and b"theorem rejectedIris" in files["CreditRelease.lean"], "unconsumed response accepted")

    path = fresh("iris-missing")
    (path / "iris/orders.json").unlink()
    checker.run(path, "invalid")

    path = fresh("iris-symlink")
    f = path / "iris/responses/fast.json"
    f.unlink()
    f.symlink_to(cases / "iris/iris/responses/fast.json")
    checker.run(path, "invalid")

    path = fresh("iris-extra")
    (path / "iris/responses/invalid.lean").write_bytes(b"#check False")
    checker.run(path, "invalid")


def sparse_corruption(checker, live):
    def edit(v):
        receipt = v["receipts"][128]
        assert int(receipt["transactionIndex"], 16) == 128
        msg = receipt["logs"][-1]
        msg["data"] = msg["data"][:-2] + ("ff" if msg["data"][-2:] == "00" else "00")

    path = shutil.copytree(live / "busy", checker.folder / "busy-opaque")
    modify_json(path / "merchant/views.json", edit)
    row, files = checker.run(path, "refuted")
    d = row["details"]
    require(d["failed"] == ["sharedReceipts"] and all(x["status"] == "accepted" for x in d["local"].values())
            and d["local"]["merchant"]["coverage"]["kernelLogs"] == 2
            and d["sharedReceipts"][0]["firstDifferentLog"] == 2
            and b"theorem contradicted" in files["CreditRelease.lean"], "sparse payload omission")


def controls(checker, sample):
    def fresh(name):
        return shutil.copytree(sample, checker.folder / name)

    def rpc_case(name):
        path = fresh(name)
        shutil.copy(path / "bridge/destination.json", path / "merchant/views.json")
        return path

    # Deliberately inconsistent RPC exports test exact positions independently
    # of the contract captures used in verify_cases.
    def reindex(view):
        logs = view["receipts"][0]["logs"]
        logs[0], logs[1] = logs[1], logs[0]
        for index, log in enumerate(logs):
            log["logIndex"] = hex(index)

    shifted = rpc_case("shifted-log")
    modify_json(shifted / "merchant/views.json", reindex)
    edit_csv(shifted / "merchant/journal.csv", "log_index",
             lambda row: "1" if row["order_id"] == "4102" else row["log_index"])
    result, proof = checker.run(shifted, "refuted")
    require("transactionPositions" in result["details"]["failed"] and
            b"theorem orderWithheld" in proof["CreditRelease.lean"], "missed log index")

    def shift_tx(view):
        # The same Transfer key and block hash now claim a different transaction slot.
        # A local merchant verifier sees a complete block with one extra empty receipt.
        del view["transactions"]
        before = "0x" + "ab"*32
        view["blocks"][0]["transactions"].insert(0, before)
        receipt = view["receipts"][0]
        receipt["transactionIndex"] = "0x1"
        for log in receipt["logs"]:
            log["transactionIndex"] = "0x1"
        view["receipts"].append(dict(receipt, transactionIndex="0x0", transactionHash=before, logs=[]))

    slot = rpc_case("shifted-slot")
    modify_json(slot / "merchant/views.json", shift_tx)
    result, _ = checker.run(slot, "refuted")
    require(set(result["details"]["failed"]) == {"transactionPositions", "sharedHeaders", "sharedReceipts"},
            "transaction slot not linked to the header")

    def scale(policy):
        policy["decimals"] = 5
        for order in policy["orders"]:
            order.update(due="10.00000", refundCap="0.00000")

    precision = rpc_case("different-scale")
    modify_json(precision / "merchant/policy.json", scale)
    modify_json(precision / "merchant/views.json", lambda x: x["decimals"].update(result=f"0x{5:064x}"))
    edit_csv(precision / "merchant/journal.csv", "delta", lambda _: "10.00000")
    edit_csv(precision / "merchant/balances.csv", "balance", lambda _: "10.00000")
    result, _ = checker.run(precision, "refuted")
    require(result["details"]["failed"] == ["tokenPrecision"], "cross-source decimal mismatch")

    def swap(journal):
        journal[0]["key"], journal[1]["key"] = journal[1]["key"], journal[0]["key"]

    bad = fresh("bridge-keys")
    modify_json(bad / "bridge/journal.json", swap)
    result, _ = checker.run(bad, "refuted")
    require("journal" in result["details"]["local"]["bridge"]["failed"], "missed bridge keys")

    bad = fresh("truncated-nonce")
    short = "0x" + "00"*31 + "11"
    modify_json(bad / "bridge/journal.json", lambda journal: journal[0]["posting"].update(nonce=short))
    result, _ = checker.run(bad, "refuted")
    require(result["details"]["local"]["bridge"]["status"] == "refuted", "shortened nonce matched")

    incomplete = fresh("missing-receipt")
    modify_json(incomplete / "bridge/source.json", lambda d: d["receipts"].pop())
    result, _ = checker.run(incomplete, "pending", proof=False)
    require(not result["details"]["local"]["bridge"]["verified"], "missing receipt accepted")

    broken = fresh("malformed")
    edit_csv(broken / "merchant/journal.csv", "delta", lambda _: "0.1234567")
    checker.run(broken, "invalid")
    broken = fresh("duplicate-key")
    f = broken / "merchant/policy.json"
    f.write_bytes(b'{"version":1,' + f.read_bytes()[1:])
    checker.run(broken, "invalid")
    broken = fresh("injected")
    (broken / "CreditRelease.lean").write_text("#check False\n")
    checker.run(broken, "invalid")
    broken = fresh("linked")
    f = broken / "merchant/journal.csv"
    f.unlink()
    f.symlink_to(sample / "merchant/journal.csv")
    checker.run(broken, "invalid")
    for destination in (sample, sample / "untrusted-output"):
        result = command(HUB, [sys.executable, "-BS", "-m", "integrations.credit.run",
                               "--root", checker.repo, "--input", sample, "--out", destination], codes=(2,))
        require(result.stderr, "output path accepted unexpectedly")


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--live", action="store_true", help="redeploy both local contract configurations")
    args = parser.parse_args()
    repo = directory(args.root)
    with TemporaryDirectory(prefix="test-credit-") as scratch:
        root = Path(scratch)
        original = root / "offline"
        capture(repo, original, False)
        require(tree(HERE / "sample") == tree(original / "accepted"), "committed sample changed")
        require(tree(HERE / "sample-iris") == tree(original / "iris"), "committed Iris sample changed")
        if args.live:
            live = root / "live"
            capture(repo, live, True)
            require(all(tree(original / name) == tree(live / name) for name in CASES),
                    "contract or SQLite recapture changed")
            print(f"All {len(CASES)} live exports match their offline inputs byte for byte.", flush=True)
        checker = Trial(root, repo)
        verify_cases(checker, original)
        partial_evidence(checker, original)
        if args.live:
            busy_blocks(checker, live)
            sparse_corruption(checker, live)
        receipt_cases(checker, original)
        iris_cases(checker, original)
        controls(checker, original / "accepted")
        print(f"{checker.number} credit cases and output guards passed.")


if __name__ == "__main__":
    main()
