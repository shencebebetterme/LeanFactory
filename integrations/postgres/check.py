"""Local PostgreSQL, two independent writers/readers and end-to-end Lean verification."""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal, localcontext
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time

from factory.acceptance.trees import inventory
from .cluster import HERE, isolated, script
from .records import Invalid, display, require, text_json, units
from .source import TABLES, fetch


HUB = HERE.parents[1]
CREDIT = HERE.parent / "credit"
CASES = {
    "normal": 0, "plain": 0, "wrong": 1, "reassigned": 1, "wrong-bridge": 1,
    "waiting": 3, "rollback": 3, "restored": 0,
}


def evidence(folder, root):
    """Only the independently saved RPC observations enter these evidence directories."""
    for name in ("hook", "plain", "rollback", "restored"):
        sample = CREDIT / ("sample-iris" if name == "plain" else "sample")
        destination = folder / name
        (destination / "bridge").mkdir(parents=True)
        for file in ("deployment.json", "source.json", "destination.json"):
            shutil.copyfile(sample / "bridge" / file, destination / "bridge" / file)
        if name == "plain":
            shutil.copytree(sample / "iris", destination / "iris")
        if name in ("rollback", "restored"):
            good = json.loads((sample / "bridge/destination.json").read_bytes())
            orphaned = json.loads((root / "lean-cctp/examples/rpc/rollback.json").read_bytes())
            views = [good, orphaned] + ([good] if name == "restored" else [])
            (destination / "merchant").mkdir()
            (destination / "merchant/views.json").write_bytes(text_json({"views": views}))


def clone(writer, name, *, template="hook", empty=False):
    """Create a separate batch for a deliberate test mutation in the isolated cluster."""
    with writer.transaction():
        for relation, columns, _, _ in TABLES:
            if empty and relation == "postings":
                continue
            writer.execute(f"INSERT INTO lf_credit.{relation} (batch_id, {columns}) "
                           f"SELECT %s, {columns} FROM lf_credit.{relation} WHERE batch_id = %s",
                           (name, template))


def mismatches(writer):
    clone(writer, "wrong")
    writer.execute(script("wrong.sql"))
    # The wrong merchant register agrees with the wrong journal. Each child
    # accepts independently, leaving a joint invoice mismatch.
    clone(writer, "reassigned", template="wrong")
    writer.execute("""
        UPDATE lf_credit.orders o SET deposit = original.deposit FROM lf_credit.orders original
        WHERE o.batch_id = 'reassigned' AND original.batch_id = 'hook' AND o.order_id <> original.order_id
    """)


def command(batch, out, rpc=None, *, failure=False, env=None):
    args = [sys.executable, "-B", "-m", "integrations.postgres", "--batch", batch, "--out", str(out)]
    if rpc:
        args.extend(["--evidence", str(rpc)])
    result = subprocess.run(args, cwd=HUB, capture_output=True, timeout=40, env=env)
    if failure:
        require(result.returncode == 2 and not out.exists() and not result.stdout,
                "failed export published data")
        require(b"test-private" not in result.stderr, "unsafe database diagnostic")
        return
    require(result.returncode == 0, "PostgreSQL export command failed")
    report = json.loads(result.stdout)
    require(report["status"] == "exported" and report["readOnly"] and report["isolation"] == "repeatable read",
            "invalid export summary")
    require(report["sha256"] == {k: v["sha256"] for k, v in inventory(out).items() if "sha256" in v},
            "saved bytes differ from export summary")


def blocked_cut(writer, observer, out):
    """Pause the unmodified SELECT on the last relation, commit a reorg, then unblock it."""
    with ThreadPoolExecutor(max_workers=1) as pool:
        with writer.transaction():
            writer.execute("LOCK TABLE lf_credit.balances IN ACCESS EXCLUSIVE MODE")
            reading = pool.submit(command, "hook", out / "concurrent", out / "evidence/hook")
            until = time.monotonic() + 8
            while True:
                waiting = observer.execute("""
                    SELECT EXISTS (
                        SELECT 1 FROM pg_locks l JOIN pg_stat_activity a ON a.pid = l.pid
                        WHERE a.application_name = 'lf_credit_export' AND a.usename = 'lf_reader'
                          AND l.relation = 'lf_credit.balances'::regclass
                          AND l.mode = 'AccessShareLock' AND NOT l.granted
                    )
                """).fetchone()[0]
                if waiting:
                    break
                require(not reading.done() and time.monotonic() < until, "reader never reached the balance query")
                time.sleep(0.02)
            writer.execute(script("rollback.sql"))
        reading.result(timeout=30)
    require(inventory(out / "concurrent") == inventory(out / "normal"), "mixed two committed snapshots")
    command("hook", out / "rollback", out / "evidence/rollback")
    require(len(fetch("hook").heads) == 2, "new transaction did not observe committed replacements")
    command("hook", out / "obsolete", out / "evidence/hook", failure=True)


def negative_cases(writer, out):
    for i, (query, reason) in enumerate((
        ("UPDATE lf_credit.entry_log SET signed_amount = NULL WHERE batch_id = %s", "NULL"),
        ("UPDATE lf_credit.entry_log SET signed_amount = 0.0000001 WHERE batch_id = %s", "precision"),
        ("UPDATE lf_credit.entry_log SET signed_amount = 'NaN' WHERE batch_id = %s", "finite"),
        ("UPDATE lf_credit.bridge_journal SET net = 9223372036854.775808 WHERE batch_id = %s", "net"),
        ("UPDATE lf_credit.bridge_journal SET key_chain_id = 1 WHERE batch_id = %s", "chains"),
        ("UPDATE lf_credit.bridge_journal SET nonce = '0x' || repeat('11', 32) WHERE batch_id = %s", "nonce"),
        ("UPDATE lf_credit.cuts SET posting_count = 1 WHERE batch_id = %s", "posting count"),
        ("UPDATE lf_credit.cuts SET view_no = 1 WHERE batch_id = %s", "view number"),
        ("UPDATE lf_credit.entry_log SET invoice = 42 WHERE batch_id = %s", "unknown order"),
        ("UPDATE lf_credit.entry_log SET token = '0x' || repeat('ab', 20) WHERE batch_id = %s", "token"),
        ("UPDATE lf_credit.entry_log SET block_hash = '0x' || repeat('ff', 32) WHERE batch_id = %s", "position"),
        ("DELETE FROM lf_credit.balances WHERE batch_id = %s AND order_id = 4101", "balance"),
    )):
        name = f"invalid{i}"
        clone(writer, name)
        writer.execute(query, (name,))
        try:
            fetch(name)
        except Invalid as exc:
            require(reason in str(exc), f"incorrect validation category for test {i}")
        else:
            raise Invalid(f"accepted bad SQL data for test {i}")
    command("invalid0", out / "null", failure=True)
    command("hook", out / "route", out / "evidence/plain", failure=True)
    command("hook", out / "collision", out / "normal", failure=True)
    clone(writer, "head")
    writer.execute("UPDATE lf_credit.cuts SET head_hash = '0x' || repeat('ff',32) WHERE batch_id='head'")
    command("head", out / "fork", out / "evidence/hook", failure=True)
    command("hook", out / "privacy", failure=True, env={**os.environ, "LF_PG_SERVICE": "test-private"})
    command("hook", out / "uri", failure=True, env={**os.environ, "LF_PG_SERVICE": "test-private://invalid"})
    args = [sys.executable, "-B", "-m", "integrations.postgres", "--batch", "hook",
            "--out", str(out / "unexpected"), "--dsn", "postgresql://test-private@invalid"]
    bad = subprocess.run(args, cwd=HUB, capture_output=True, timeout=10)
    require(bad.returncode == 2 and b"test-private" not in bad.stderr + bad.stdout,
            "unexpected connection argument was echoed")


def amounts():
    with localcontext() as ctx:
        ctx.prec = 2
        for n in (0, -1, 1, -250001, 1234567, -(1 << 63), (1 << 63) - 1):
            require(units(Decimal(display(n) + "00"), "test") == n, "base unit round trip")
        for bad in (1.0, "1.0", Decimal("1e-7"), Decimal("1e1000"), Decimal("-Infinity")):
            try:
                units(bad, "test")
            except Invalid:
                continue
            raise Invalid("accepted a nonrepresentable amount")


def exercise(pg_bin, out):
    rpc = out / "evidence"
    with isolated(pg_bin) as (writer, observer, version):
        grants = writer.execute("""
            SELECT has_table_privilege('lf_reader', 'lf_credit.entry_log', 'SELECT'),
                   has_table_privilege('lf_reader', 'lf_credit.postings', 'UPDATE')
        """).fetchone()
        require(grants == (False, False), "reader can see the source table or write the view")
        command("hook", out / "records")
        saved = fetch("hook")
        require(len(saved.files) == 4 and all((out / "records" / k).read_bytes() == v
                                              for k, v in saved.files.items()), "wrong standalone SQL records")
        for batch, case, reference in (("hook", "normal", "sample"), ("plain", "plain", "sample-iris")):
            command(batch, out / case, rpc / batch)
            require(inventory(out / case) == inventory(CREDIT / reference), "re-export differs from sample")
        print(f"PostgreSQL {version}: two SQL batches match both independent credit samples.", flush=True)
        negative_cases(writer, out)

        mismatches(writer)
        command("wrong", out / "wrong", rpc / "hook")
        wrong = inventory(out / "wrong")
        different = [name for name, entry in inventory(out / "normal").items() if entry != wrong[name]]
        require(different == ["merchant/journal.csv"], "misallocation must preserve even per-order balances")

        command("reassigned", out / "reassigned", rpc / "hook")
        clone(writer, "wrong-bridge")
        writer.execute("UPDATE lf_credit.bridge_journal SET log_index = 1 WHERE batch_id = 'wrong-bridge'")
        command("wrong-bridge", out / "wrong-bridge", rpc / "hook")
        clone(writer, "waiting", empty=True)
        with writer.transaction():
            writer.execute("UPDATE lf_credit.batches SET confirmations = 5 WHERE batch_id = 'waiting'")
            writer.execute("UPDATE lf_credit.balances SET balance = 0 WHERE batch_id = 'waiting'")
            writer.execute("UPDATE lf_credit.cuts SET posting_count = 0 WHERE batch_id = 'waiting'")
        command("waiting", out / "waiting", rpc / "hook")

        blocked_cut(writer, observer, out)
        with writer.transaction():
            writer.execute(script("restore.sql"))
        command("hook", out / "restored", rpc / "restored")
        print("Concurrent rollback committed while the reader waited. Its files match the previous cut.", flush=True)


def verify(root, out):
    """Run the same joint entry point used by the customer after the test server is gone."""
    reports = out / "reviews"
    reports.mkdir()
    env = {k: v for k, v in os.environ.items() if not k.startswith(("PG", "LF_"))}
    for case, expected in CASES.items():
        result = subprocess.run([sys.executable, "-BS", "-m", "integrations.credit.run",
                                 "--root", root, "--input", out / case, "--out", reports / case],
                                env=env, cwd=HUB, capture_output=True, timeout=600)
        require(result.returncode == expected, f"unexpected credit decision for {case}")
        doc = json.loads(result.stdout)
        details = doc["details"]
        require(details["kernel"]["leanchecker"] and doc["proofs"] == ["CreditRelease.lean"],
                "missing credit proof")
        require(doc["status"] == {0: "accepted", 1: "refuted", 3: "pending"}[expected]
                and len(doc.get("credits", [])) == (0 if expected else 2), "inconsistent release status")
        if case == "wrong":
            require(details["local"]["merchant"]["reason"] == "journal", "wrong journal diagnostic")
        if case == "wrong-bridge":
            require(details["local"]["bridge"]["status"] == "refuted", "wrong bridge diagnostic")
        if case == "reassigned":
            require(all(r["status"] == "accepted" for r in details["local"].values())
                    and "invoiceRegistry" in details["failed"], "missing joint registry conflict")
        if case == "plain":
            require(details["local"]["iris"]["status"] == "accepted", "Iris evidence was omitted")
        if case in ("waiting", "rollback", "restored"):
            expected_changes = {"waiting": [0], "rollback": [2, -2], "restored": [2, -2, 2]}[case]
            require([s["netChange"] for s in details["snapshots"]] == [n * 10**6 for n in expected_changes],
                    "unexpected movement across SQL snapshots")
        print(case, doc["status"], flush=True)


def main():
    cli = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    cli.add_argument("--pg-bin", type=Path, required=True, help="trusted PostgreSQL server bin directory")
    cli.add_argument("--root", type=Path, required=True, help="workspace containing both Lean projects")
    cli.add_argument("--out", type=Path, required=True, help="new private output directory")
    args = cli.parse_args()
    root = args.root.resolve(strict=True)
    out = args.out.parent.resolve(strict=True) / args.out.name
    out.mkdir(mode=0o700)
    amounts()
    evidence(out / "evidence", root)
    exercise(args.pg_bin, out)
    verify(root, out)


if __name__ == "__main__":
    main()
