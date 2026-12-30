"""Record verified reviews in a local, auditable SQLite history. No application tables or payments."""
from __future__ import annotations

import argparse
from contextlib import contextmanager
from dataclasses import replace
from hashlib import sha256
import os
from pathlib import Path
import secrets
import sqlite3
import subprocess
import sys
from xml.etree import ElementTree as ET

from ..projects import HERE, Failure, parse_json
from . import CODES, MAX_CASES, MAX_FACTS, PROJECTS
from .plan import parse
from .proof import prove, source
from .protocol import (Observation, Requirement, digest, direction, encoded, evaluate,
                       fact, label, natural, require, sha)
from .runner import execute
from .trees import publication


APP_ID = 0x4C465231
VERSION = 2
SCHEMA = {
    "tip": """CREATE TABLE tip (
        singleton INTEGER PRIMARY KEY CHECK(singleton=1), registry TEXT NOT NULL,
        sequence INTEGER NOT NULL, head TEXT NOT NULL)""",
    "reviews": """CREATE TABLE reviews (
        sequence INTEGER PRIMARY KEY, plan TEXT NOT NULL UNIQUE, review TEXT NOT NULL,
        receipt TEXT NOT NULL, added INTEGER NOT NULL, claims TEXT NOT NULL,
        previous TEXT NOT NULL, head TEXT NOT NULL)""",
    "claims": """CREATE TABLE claims (
        identity BLOB PRIMARY KEY, sequence INTEGER NOT NULL REFERENCES reviews(sequence),
        payload BLOB NOT NULL) WITHOUT ROWID""",
    "by_review": "CREATE INDEX by_review ON claims(sequence, identity)",
}


def genesis(registry):
    return sha(encoded({"schema": VERSION, "registryId": registry, "sequence": 0}))


def next_head(registry, sequence, plan, review, receipt, added, claims, previous):
    """The receipt includes the previous head. This digest also commits to the complete receipt."""
    return sha(encoded(dict(schema=VERSION, registryId=registry, sequence=sequence, planSHA256=plan,
                            reviewSHA256=review, receiptSHA256=receipt, addedClaims=added,
                            claimsSHA256=claims, previousHeadSHA256=previous)))


def claim_digest(pairs):
    """Canonical order and length-delimited key/value records, including both keys of each credit."""
    h = sha256(b"leanfactory-claims-v2\0")
    for identity, payload in sorted(pairs.items()):
        for part in (identity, payload):
            h.update(len(part).to_bytes(8, "big"))
            h.update(part)
    return h.hexdigest()


def initialize(path):
    # Never open an existing database for initialization.
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    os.close(fd)
    db = sqlite3.connect(path.resolve().as_uri() + "?mode=rw", uri=True)
    registry = secrets.token_hex(32)
    head = genesis(registry)
    try:
        db.execute("BEGIN EXCLUSIVE")
        db.execute(f"PRAGMA application_id={APP_ID}")
        db.execute(f"PRAGMA user_version={VERSION}")
        for statement in SCHEMA.values():
            db.execute(statement)
        db.execute("INSERT INTO tip VALUES (1,?,0,?)", (registry, head))
        db.commit()
    finally:
        db.close()
    return {"schema": VERSION, "registryId": registry, "reviews": 0, "claims": 0, "headSHA256": head}


@contextmanager
def exclusive(path):
    require(path.is_file() and not path.is_symlink(), "expected an existing LeanFactory registry")
    db = sqlite3.connect(path.resolve().as_uri() + "?mode=rw", uri=True, timeout=600, isolation_level=None)
    try:
        db.execute("PRAGMA trusted_schema=OFF")
        db.execute("PRAGMA foreign_keys=ON")
        db.execute("PRAGMA synchronous=FULL")
        db.execute("BEGIN IMMEDIATE")
        require(db.execute("PRAGMA application_id").fetchone() == (APP_ID,)
                and db.execute("PRAGMA user_version").fetchone() == (VERSION,),
                "expected a v2 registry schema. Keep older databases and rebuild from verified reviews")
        require(dict(db.execute("SELECT name, sql FROM sqlite_master WHERE sql IS NOT NULL")) == SCHEMA,
                "unrecognized registry schema")
        require(db.execute("PRAGMA quick_check").fetchall() == [("ok",)]
                and not db.execute("PRAGMA foreign_key_check").fetchall(), "inconsistent registry")
        yield db
        db.commit()
    finally:
        db.close()


def identities(value):
    claim = fact(value["family"], value["row"])
    return [encoded([kind, *key]) for kind, key, _ in claim.entries()]


def audit_claims(db, seq, count, expected):
    require(type(count) is int and 0 <= count <= 2 * MAX_FACTS, f"invalid claim count at review {seq}")
    rows = db.execute("SELECT identity,payload FROM claims WHERE sequence=? ORDER BY identity LIMIT ?",
                      (seq, count + 1)).fetchall()
    claims = dict(rows)
    require(len(rows) == len(claims) == count, f"incomplete claim index at review {seq}")
    require(all(type(k) is bytes and type(v) is bytes for k, v in rows)
            and claim_digest(claims) == digest(expected), f"changed claim index at review {seq}")
    # A credit must still have both keys, pointing at the very same typed observation.
    for identity, payload in rows:
        item = parse_json(payload, "registry")
        require(type(item) is dict and item.keys() == {"family", "id", "index", "row"}
                and encoded(item) == payload, f"noncanonical claim at review {seq}")
        label(item["id"])
        require(natural(item["index"]) < MAX_FACTS, "invalid claim index")
        keys = identities(item)
        require(identity in keys and all(claims.get(k) == payload for k in keys),
                f"mismatched claim keys at review {seq}")


def audit_history(db, expected=None):
    """Rebuild the indexed history under the same lock as any subsequent insertion."""
    tip = db.execute("SELECT registry,sequence,head FROM tip WHERE singleton=1").fetchone()
    require(tip is not None, "missing registry head")
    registry, reviews, target = tip
    head = genesis(digest(registry))
    count = total = 0
    query = "SELECT sequence,plan,review,receipt,added,claims,previous,head FROM reviews ORDER BY sequence"
    for seq, plan, review, receipt, added, claims, previous, recorded in db.execute(query):
        count += 1
        require(seq == count and previous == head, f"broken registry sequence at review {seq}")
        audit_claims(db, seq, added, claims)
        head = next_head(registry, seq, digest(plan), digest(review), digest(receipt), added, claims, head)
        require(head == recorded, f"broken history digest at review {seq}")
        total += added
    require(reviews == count and head == target, "registry head does not match history")
    require(db.execute("SELECT count(*) FROM claims").fetchone() == (total,), "unexpected unindexed claims")
    if expected is not None:
        require(digest(expected) == head, "unexpected registry head. Check the database and pinned history")
    return {"schema": VERSION, "registryId": registry, "reviews": count, "claims": total, "headSHA256": head}


def status(path, expected=None, plan=None):
    with exclusive(path) as db:
        summary = audit_history(db, expected)
        if plan is not None:
            row = db.execute("SELECT sequence, review, receipt, previous, head FROM reviews WHERE plan=?",
                             (digest(plan),)).fetchone()
            summary.update(planSHA256=plan, recorded=row is not None)
            if row:
                summary.update(sequence=row[0], reviewSHA256=row[1], receiptSHA256=row[2],
                               previousHeadSHA256=row[3], reviewHeadSHA256=row[4])
    return summary


def entries(report):
    cases = report["cases"]
    require(type(cases) is list and 1 <= len(cases) <= MAX_CASES, "incomplete review")
    rows, observations = [], []
    for item in cases:
        kind = direction(item["direction"])
        name = label(item["id"])
        values = item["identities"]
        require(item["status"] == "accepted" and type(values) is list and values
                and len(rows) + len(values) <= MAX_FACTS, "incomplete or oversized review")
        facts = tuple(fact(kind, x) for x in values)
        observed = sha(encoded(item))
        observations.append(Observation(Requirement(name, kind, observed), observed, "accepted", facts))
        rows.extend(dict(family=kind, id=name, index=i, row=value) for i, value in enumerate(values))
    # Defend this boundary even if a caller supplied inconsistent accepted summaries.
    require(evaluate([o.req for o in observations], observations)[0] == "accepted",
            "conflicting identities in accepted review")
    return rows


def lookup(db, incoming, until):
    """Select whole past facts even if just one of their two credit keys overlaps."""
    selected = {}
    for value in incoming:
        for key in identities(value):
            match = db.execute("""
                SELECT c.payload, r.review FROM claims c JOIN reviews r USING(sequence)
                WHERE c.identity=? AND c.sequence < ?""", (key, until)).fetchone()
            if match is None:
                continue
            payload, review = match
            old = parse_json(payload, "registry")
            require(key in identities(old), "mismatched registry index")
            selected[review, payload] = {**old, "priorReview": digest(review)}
    return list(selected.values())


def certify(chunk, prior, folder):
    """Check exactly the matching subset selected from the trusted local registry."""
    groups, observed = {}, []
    for prefix, records in (("prior", prior), ("new", chunk)):
        for kind in PROJECTS:
            group = [r for r in records if r["family"] == kind]
            if group:
                name = f"{prefix}-{kind}"
                digest_value = sha(encoded(group))
                groups[name] = group
                obs = tuple(fact(kind, row["row"]) for row in group)
                observed.append(Observation(Requirement(name, kind, digest_value), digest_value, "accepted", obs))
    plan = [o.req for o in observed]
    status, conflicts = evaluate(plan, observed)
    proof = prove(folder, source(plan, observed, status, conflicts))
    return dict(groups=groups, status=status, conflicts=conflicts, gate=proof)


def additions(db, incoming, sequence):
    """Replay first ownership of reusable identities, including during an idempotent retry."""
    added = {}
    for item in incoming:
        for key in identities(item):
            owner = db.execute("SELECT sequence FROM claims WHERE identity=?", (key,)).fetchone()
            if owner is None or owner[0] == sequence:
                added.setdefault(key, encoded(item))
            else:
                require(owner[0] < sequence and item["family"] != "credit", "inconsistent claim ownership")
    return added


def junit(outcome, checks):
    """Expose a separate history verdict even when the local review was entirely green."""
    failed = outcome != "accepted"
    suite = ET.Element("testsuite", name="LeanFactory.registry", tests="1", errors="0", skipped="0",
                       failures=str(int(failed)))
    test = ET.SubElement(suite, "testcase", name="cross-review consistency", classname="LeanFactory.registry")
    if failed:
        kinds = sorted({c["kind"] for check in checks for c in check["conflicts"]})
        ET.SubElement(test, "failure", type=outcome, message="Registry conflict: " + ", ".join(kinds)).text = (
            "See receipt.json and history-*/Decision.lean")
    ET.indent(suite)
    return ET.tostring(suite, encoding="utf-8", xml_declaration=True) + b"\n"


def decide(db, history, plan, review, incoming, folder):
    stored = db.execute("SELECT sequence,review,receipt,previous,head FROM reviews WHERE plan=?", (plan,)).fetchone()
    require(not stored or stored[1] == review, "plan already registered with different review evidence")
    number = stored[0] if stored else history["reviews"] + 1
    previous = stored[3] if stored else history["headSHA256"]
    registry = history["registryId"]
    checks = []
    # Each incoming fact can match at most two existing identities.
    for start in range(0, len(incoming), 256):
        chunk = incoming[start:start+256]
        prior = lookup(db, chunk, number)
        if prior:
            name = f"history-{len(checks)+1}"
            checks.append({"proofs": name, **certify(chunk, prior, folder / name)})
    failed = any(check["status"] != "accepted" for check in checks)
    outcome = "refuted" if failed else "accepted"
    added = {} if failed else additions(db, incoming, number)
    keys = claim_digest(added)
    tests = junit(outcome, checks)
    receipt = dict(schema=VERSION, registryId=registry, planSHA256=plan, reviewSHA256=review, status=outcome,
                   priorReviews=number-1, previousHeadSHA256=previous, checkedFacts=len(incoming),
                   addedClaims=len(added), claimsSHA256=keys, overlap=checks, junitSHA256=sha(tests))
    content = encoded(receipt)
    receipt_id = sha(content)
    review_head = None if failed else next_head(registry, number, plan, review, receipt_id,
                                                len(added), keys, previous)
    if stored:
        require(not failed and receipt_id == stored[2] and review_head == stored[4],
                "prior registry receipt differs")
    elif not failed:
        db.execute("INSERT INTO reviews VALUES (?,?,?,?,?,?,?,?)",
                   (number, plan, review, receipt_id, len(added), keys, previous, review_head))
        db.executemany("INSERT INTO claims VALUES (?,?,?)", ((k, number, v) for k, v in added.items()))
        audit_claims(db, number, len(added), keys)
        db.execute("UPDATE tip SET sequence=?, head=? WHERE singleton=1", (number, review_head))
    (folder / "junit.xml").write_bytes(tests)
    (folder / "receipt.json").write_bytes(content)
    return {"status": outcome, "exit": CODES[outcome], "planSHA256": plan, "reviewSHA256": review,
            "registryId": registry, "alreadyRecorded": bool(stored), "recorded": not failed,
            "receiptSHA256": receipt_id, "sequence": None if failed else number,
            "previousHeadSHA256": previous, "reviewHeadSHA256": review_head,
            "headSHA256": history["headSHA256"] if stored or failed else review_head}


class PublicationFailure(Failure):
    """The transaction succeeded, but the client did not obtain a complete receipt."""

    def __init__(self, summary, cause):
        self.summary = summary
        super().__init__("Review already committed. Run status DB --plan " + summary["planSHA256"]
                         + " and retry the exact verified review with a fresh --out. "
                         + "Do not reapply external side effects. Publication error " + str(cause))


def record(path, report, target, expected=None):
    """Serialize writers and verify the entire local index before deciding the incoming batch."""
    require(report["status"] == "accepted", "only a freshly accepted review can be registered")
    plan = digest(report["planSHA256"])
    review = sha(encoded(report))
    incoming = entries(report)
    require(target.resolve() not in {Path(str(path.resolve()) + ext) for ext in ("", "-wal", "-journal", "-shm")},
            "keep receipt directories separate from SQLite files")
    committed = False
    try:
        with publication(target, None, marker="receipt.json") as (_, folder):
            with exclusive(path) as db:
                history = audit_history(db, expected)
                summary = decide(db, history, plan, review, incoming, folder)
            committed = summary["recorded"]
    except (OSError, Failure) as exc:
        if committed:
            raise PublicationFailure(summary, exc) from exc
        raise
    return summary


def main(argv=None):
    cli = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    subs = cli.add_subparsers(dest="mode", required=True)
    subs.add_parser("init", allow_abbrev=False, help="initialize a new v2 registry").add_argument("db", type=Path)
    inspect = subs.add_parser("status", allow_abbrev=False, help="verify the full history and show the current head")
    inspect.add_argument("db", type=Path)
    inspect.add_argument("--expect-head", help="require the independently saved current history SHA-256")
    inspect.add_argument("--plan", help="also look up this plan SHA-256")
    p = subs.add_parser("record", allow_abbrev=False, help="replay a complete review and check historical use")
    p.add_argument("db", type=Path)
    p.add_argument("plan", type=Path)
    p.add_argument("--review", type=Path, required=True, help="previously generated evidence to check anew")
    p.add_argument("--inputs", type=Path)
    p.add_argument("--expect-plan")
    p.add_argument("--expect-intent", help="check the independently approved owner files before replay")
    p.add_argument("--expect-head", help="require this current registry head while holding the write lock")
    p.add_argument("--root", type=Path, default=HERE.parent)
    p.add_argument("--jobs", type=int, default=3)
    p.add_argument("--max-input-gib", type=int, default=1)
    p.add_argument("--out", type=Path, required=True, help="new directory for the history decision")
    args = cli.parse_args(argv)
    try:
        if args.mode == "init":
            sys.stdout.buffer.write(encoded(initialize(args.db)))
            return 0
        if args.mode == "status":
            sys.stdout.buffer.write(encoded(status(args.db, args.expect_head, args.plan)))
            return 0
        require(1 <= args.jobs <= 16 and 1 <= args.max_input_gib <= 1024, "invalid resource limit")
        if args.expect_head is not None:
            digest(args.expect_head)
        bundle = replace(parse(args.plan, args.inputs), budget=args.max_input_gib << 30)
        bundle.separate(args.db)
        bundle.separate(args.out)
        require(not args.db.resolve().is_relative_to(args.review.resolve())
                and not args.out.resolve().is_relative_to(args.review.resolve()), "keep review read-only")
        report = execute(args.root.resolve(), bundle, None, args.review, args.jobs, args.expect_plan, args.expect_intent)
        if report["status"] == "accepted":
            summary = record(args.db, report, args.out, args.expect_head)
        else:
            summary = {"status": report["status"], "exit": report["exit"], "recorded": False}
        sys.stdout.buffer.write(encoded(summary))
        return summary["exit"]
    except PublicationFailure as exc:
        sys.stderr.buffer.write(encoded({**exc.summary, "status": "publication-failed", "exit": 2,
                                         "error": ascii(str(exc))[1:-1]}))
        return 2
    except (Failure, OSError, ValueError, TypeError, LookupError, ArithmeticError, RuntimeError,
            sqlite3.Error, subprocess.TimeoutExpired) as exc:
        sys.stderr.buffer.write(encoded({"status": "invalid", "exit": 2, "error": ascii(str(exc))[1:-1]}))
        return 2


if __name__ == "__main__":
    sys.exit(main())
