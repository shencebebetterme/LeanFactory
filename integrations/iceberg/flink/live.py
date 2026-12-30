"""Recreate local tables, run actual bounded jobs and send the exports through Lean."""

import argparse
from contextlib import nullcontext
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

from ..evolution import fixture, readers
from ..evolution.layout import use_repository
from ..evolution.run import replay
from ..formats import canonical, decode, digest, read, require, rows_digest
from ..pack import package
from ..run import process
from . import mixed as comparison
from .check import SAMPLE, rejected
from .driver import ENGINE, VERSION, capture, request_for

HUB = Path(__file__).resolve().parents[3]


def table_tree(root):
    return {p.relative_to(root): digest(read(p)) for p in root.rglob("*") if p.is_file()}


def run(root, cache, java, legacy, trace, dbgen, work, spark=None):
    repo = use_repository(root)
    import equality_fixture
    import upgrade
    import upgrade_fixture

    def measure(name, metadata, folder, count, *, evolution=False, failure=None):
        snapshot = folder / "snapshot.json"
        output = work / (name + ".json")
        source = table_tree(metadata.parent.parent)
        command = [sys.executable, "-EB", "-m", "integrations.iceberg.flink", "--root", root,
                   "--cache", cache, "--java", java, "--metadata", metadata, "--snapshot", snapshot,
                   "--scratch", work, "--out", output]
        if evolution:
            command.append("--evolution")
        log = work / (name + ".trace")
        if trace:
            command = ["strace", "-f", "-s", "256", "-e", "trace=bind,listen,connect", "-o", log, *command]
        proc = subprocess.run(command, cwd=HUB, stderr=subprocess.PIPE, timeout=450)
        diagnostic = proc.stderr.decode(errors="replace")
        if failure:
            require(proc.returncode == 2 and failure in diagnostic and not output.exists(),
                    "unexpected outcome for the mixed-spec split " + diagnostic)
        else:
            require(proc.returncode == 0, diagnostic)
        if trace:
            lines = log.read_text().splitlines()
            network = [s for s in lines if "AF_INET" in s]
            require(any("bind(" in s for s in network) and any("listen(" in s for s in lines)
                    and all('inet_addr("127.0.0.1")' in s for s in network), "unexpected network endpoint")
        require(table_tree(metadata.parent.parent) == source, "local table changed")
        if failure:
            return None
        result = decode(read(output))
        require(len(result["rows"]) == count, "wrong row count")
        if (SAMPLE / name).is_dir():
            saved = decode(read(SAMPLE / name / "flink.json"))
            require(rows_digest(result["rows"]) == rows_digest(saved["rows"]), "different Flink measurement")
        return output

    def pair(name, metadata, q, count, **options):
        folder = work / (name + "-capture")
        docs = upgrade.collect(metadata, q, duckdb_only=True, **options)
        if "candidate" in docs:
            actual, before = docs["candidate"], decode(read(SAMPLE / name / "legacy.json"))
            require(actual["version"] == before["version"] and
                    rows_digest(actual["rows"]) == rows_digest(before["rows"]), "unexpected legacy result")
        upgrade.publish(folder, docs)
        output = measure(name, metadata, folder, count)
        return name, folder / "snapshot.json", folder / "duckdb.json", output

    orders = upgrade_fixture.write_table(work / "orders-table", 16)
    query = decode(read(work / "orders-table/query.json"))
    require(query["snapshotId"] == 202 and decode(read(orders))["current-snapshot-id"] == 303,
            "expected a historical query")
    cases = [pair("orders", orders, query, 9, reader=legacy)]
    none = dict(query, predicates=[dict(column="region", op="eq", value="north")])
    cases.append(pair("empty", orders, none, 0))
    nullable = dict(snapshotId=202, columns=["shipped", "store_id", "sku"], predicates=[
        dict(column="sku", op="isNull", value=None), dict(column="quantity", op="lt", value=7),
        dict(column="store_id", op="le", value=25), dict(column="shipped", op="eq", value=False)])
    cases.append(pair("nullable", orders, nullable, 6))
    ledger = equality_fixture.write_table(work / "ledger-table")
    cases.append(pair("ledger", ledger, decode(read(work / "ledger-table/query.json")), 18, duckdb_reader=legacy))

    # Each alternative fixture reuses the ledger UUID. Keep these distinct worlds in separate batches.
    plain = equality_fixture.write_table(work / "plain-table", scope="unpartitioned")
    other = pair("plain", plain, decode(read(work / "plain-table/query.json")), 14)
    package(work / "plain-pair", [other])
    require(process(work / "plain-pair", work / "plain-proof", root)["status"] == "accepted",
            "unexpected unpartitioned result")
    mixed = equality_fixture.write_table(work / "mixed-table", scope="global")
    mixed_dir = work / "mixed-capture"
    upgrade.publish(mixed_dir, upgrade.collect(mixed, decode(read(work / "mixed-table/query.json")), duckdb_only=True))
    measure("mixed", mixed, mixed_dir, None, failure="Invalid partition spec id from content file")
    package(work / "waiting", [], [("mixed", mixed_dir / "snapshot.json", mixed_dir / "duckdb.json", ENGINE, VERSION)])
    pending = process(work / "waiting", work / "mixed-proof", root)
    require(pending["status"] == "pending" and pending["details"]["checks"][0]["expectedRows"] == 17,
            "a failed split assignment must leave the comparison pending")
    if spark:
        source = table_tree(mixed.parent.parent)
        shutil.copyfile(work / "waiting/mixed/pending.json", mixed_dir / "flink.json")
        comparison.capture_spark(spark, mixed, mixed_dir)
        require(table_tree(mixed.parent.parent) == source, "table changed during the Spark reads")
        comparison.check(root, mixed_dir, work)

    frozen = work / "orders-capture/snapshot.json"
    changed = decode(read(frozen))
    with rejected("metadata digest mismatch"):
        request_for(ledger, changed, evolution=False)
    changed["inventory"]["files"][0]["rows"][0][1] += 1
    changed["binding"]["inventorySha256"] = digest(canonical(changed["inventory"]))
    with rejected("fresh physical scan"):
        request_for(orders, changed, evolution=False)
    # A command exiting successfully without a Flink job must never publish a result.
    missing = work / "no-result.json"
    with rejected("completed.json"):
        capture(root=root, cache=cache, java=Path("/bin/true"), metadata=orders, scratch=work,
                snapshot=frozen, out=missing)
    require(not missing.exists(), "export from an incomplete job")

    evolved = fixture.build(work / "evolved")
    folder = work / "evolution-capture"
    readers.capture(evolved, work / "evolved/query.json", folder, control=True)
    external = measure("evolution", evolved, folder, 9, evolution=True)
    proof = replay(repo, folder, metadata=evolved, control=False, external=external, out=work / "field-proof")
    require(proof["status"] == "accepted" and proof["checked"][-1] == "external", "field-ID replay failed")

    if dbgen:
        import lineitem
        data = lineitem.build(work / "dbgen")
        case = pair("lineitem", data, decode(read(work / "dbgen/query.json")), 882)
        cases.append(case)
        require(len(set(map(canonical, decode(read(case[3]))["rows"]))) == 322, "wrong distinct count")
    package(work / "pairs", cases)
    report = process(work / "pairs", work / "report", root)
    require(report["status"] == "accepted" and len(report["details"]["checks"]) == len(cases),
            "Flink disagrees with the physical scan")
    print(report["summary"], "The field-ID and unpartitioned checks also passed. Mixed specs remained pending.")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    cli.add_argument("--root", type=Path, default=HUB.parent)
    cli.add_argument("--cache", type=Path, required=True)
    cli.add_argument("--java", type=Path, required=True)
    cli.add_argument("--legacy", type=Path, help="also reproduce the old PyIceberg and DuckDB recordings")
    cli.add_argument("--trace", action="store_true", help="use Linux strace to check network endpoints")
    cli.add_argument("--dbgen", action="store_true", help="include a 6,005-row, two-commit date and decimal query")
    cli.add_argument("--spark", type=Path, help="Spark venv Python for four reads of the mixed-spec query")
    cli.add_argument("--out", type=Path, help="new directory to retain the local test tables and evidence")
    options = cli.parse_args()
    if options.out:
        options.out.mkdir(mode=0o700)
    with (nullcontext(options.out) if options.out else TemporaryDirectory()) as temp:
        run(options.root.resolve(), options.cache.resolve(), options.java.resolve(), options.legacy,
            options.trace, options.dbgen, Path(temp).resolve(), options.spark)
