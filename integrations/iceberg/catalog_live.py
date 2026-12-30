"""Measure original Iceberg files through SQLite and Apache's RESTCatalogServlet."""

import argparse
from contextlib import contextmanager
import os
from pathlib import Path
import subprocess
import sys

from .catalog import HERE, TOKEN
from .formats import canonical, decode, digest, new_directory, read, require, write
from .rest_runtime import classpath
from .run import EXIT

HUB = HERE.parents[1]
TABLES = ("orders", "returns")


@contextmanager
def warehouse(repo):
    """Only this test helper has catalog write access, limited to a fresh fixture."""
    with subprocess.Popen([repo / ".venv/bin/python", "-EB", HERE / "catalog_fixture.py"], cwd=repo,
                          stdin=subprocess.PIPE, stdout=subprocess.PIPE) as control:
        def move(action):
            control.stdin.write((action + "\n").encode())
            control.stdin.flush()
            return decode(control.stdout.readline())["head"]

        try:
            root = Path(decode(control.stdout.readline())["root"])
            yield root, move
        finally:
            control.stdin.close()
            require(control.wait(timeout=45) == 0, "SQL catalog fixture failed")


class LoadOnly:
    """A Jetty filter confines the real Iceberg servlet to two exact table reads."""

    def __init__(self, move):
        self.move = move
        self.count = 0
        self.denied = 0
        self.planned = None
        self.head = None

    def schedule(self, offset, action):
        require(self.planned is None, "transition still pending")
        self.planned = self.count + offset, action

    def doFilter(self, request, response, chain):
        if (request.getMethod() != "GET" or request.getQueryString() != "snapshots=all"
                or request.getHeader("Authorization") is not None
                or request.getRequestURI() not in ["/v1/namespaces/analytics/tables/" + n for n in TABLES]):
            self.denied += 1
            response.sendError(403)
            return
        self.count += 1
        if self.planned and self.count == self.planned[0]:
            self.head = self.move(self.planned[1])
            self.planned = None
        chain.doFilter(request, response)

    def init(self, _):
        pass

    def destroy(self):
        pass


@contextmanager
def service(root, gate):
    import jpype
    from jpype import JClass as java

    if not os.environ.get("JAVA_HOME"):
        import jdk4py
        os.environ["JAVA_HOME"] = str(jdk4py.JAVA_HOME)
    jpype.startJVM(jpype.getDefaultJVMPath(), "-Xmx512m", "-XX:ActiveProcessorCount=2",
                   classpath=classpath(), convertStrings=True)
    require(java("java.lang.Runtime").version().feature() == 17, "expected Java 17")
    catalog = java("org.apache.iceberg.jdbc.JdbcCatalog")()
    catalog.setConf(java("org.apache.hadoop.conf.Configuration")())
    props = java("java.util.HashMap")()
    props.put("uri", "jdbc:sqlite:" + (root / "iceberg.sqlite").as_uri() + "?mode=ro")
    props.put("warehouse", (root / "warehouse").as_uri())
    props.put("jdbc.init-catalog-tables", "false")
    catalog.initialize("demo", props)
    adapter = java("org.apache.iceberg.rest.RESTCatalogAdapter")(catalog)
    servlet = java("org.apache.iceberg.rest.RESTCatalogServlet")(adapter)
    server = java("org.eclipse.jetty.server.Server")(java("java.net.InetSocketAddress")("127.0.0.1", 0))
    context = java("org.eclipse.jetty.servlet.ServletContextHandler")()
    context.setContextPath("/")
    context.addServlet(java("org.eclipse.jetty.servlet.ServletHolder")(servlet), "/*")
    restricted = jpype.JProxy("jakarta.servlet.Filter", inst=gate)
    handlers = java("java.util.EnumSet").of(java("jakarta.servlet.DispatcherType").REQUEST)
    context.addFilter(java("org.eclipse.jetty.servlet.FilterHolder")(restricted), "/*", handlers)
    server.setHandler(context)
    try:
        server.start()
        port = server.getConnectors()[0].getLocalPort()
        yield f"http://127.0.0.1:{port}"
    finally:
        server.stop()
        adapter.close()
        catalog.close()


def fingerprints(root):
    return {p.relative_to(root): digest(read(p)) for p in root.rglob("*") if p.is_file()}


def measure(root, dest, storage, gate, endpoint):
    results = {}

    def run(name, *extra, table="orders", sqlite=False, expect=0, error=None):
        location = storage / table
        query = location / "query.json"
        meta = decode(read(location / "metadata/v1.metadata.json"))
        route = (["--sqlite", storage / "iceberg.sqlite", "--catalog-name", "demo"] if sqlite
                 else ["--rest", endpoint])
        out = dest / name
        count = gate.count
        job = subprocess.run([
            sys.executable, "-EBS", "-m", "integrations.iceberg.catalog", "--root", root,
            *route, "--namespace", "analytics", "--table", table, "--table-root", location,
            "--table-uuid", meta["table-uuid"], "--snapshot", str(decode(read(query))["snapshotId"]),
            "--query", query, "--out", out, *extra,
        ], cwd=HUB, capture_output=True, timeout=930)
        require(job.returncode == expect, f"{name} returned {job.returncode}. {job.stderr[-600:]!r}")
        if expect == 2:
            require(not out.exists() and (not error or error in job.stderr), "invalid capture was published")
            results[name] = dict(status="invalid")
            return
        require(gate.count - count == (0 if sqlite else 3), "unexpected number of table loads")
        receipt = decode(read(out / "catalog.json"))
        require(receipt == decode(job.stdout) and receipt["pointerReads"] == 3, "missing pointer reads")
        if "--freeze-only" in extra:
            require(receipt["status"] == "frozen" and {p.name for p in out.iterdir()} ==
                    {"snapshot.json", "catalog.json"}, "unexpected evidence for a freeze-only run")
            results[name] = dict(status="frozen")
            return read(out / "snapshot.json")
        report = decode(read(out / "report/result.json"))
        item, = report["details"]["checks"]
        require(EXIT[report["status"]] == expect and receipt["status"] == item["status"]
                and receipt["binding"] == item["binding"], "incorrect proof verdict")
        require(digest(read(out / "report" / item["proof"])) == item["proofSHA256"], "wrong Lean proof")
        require(item["expectedRows"] == (9 if table == "orders" else 18), "wrong expected answer")
        results[name] = dict(status=item["status"], decision=item["decision"], expected=item["expectedRows"],
                             candidate=item["candidate"].get("observedRows"),
                             reason=item["candidate"].get("reason"))
        return receipt, item

    original = fingerprints(storage)
    sql, sql_check = run("sqlite", sqlite=True)
    frozen = run("frozen", "--freeze-only")
    require(frozen == read(dest / "sqlite/input/table/snapshot.json"), "catalog inventories differ")
    pin = sql["binding"]["metadataSha256"]
    rest, rest_check = run("spark", "--compare", "spark-upgrade", "--metadata-sha256", pin)
    require(sql["binding"] == rest["binding"] and sql["currentSnapshot"] == rest["currentSnapshot"] == 303
            and rest["binding"]["snapshotId"] == 202 and rest["physicalRows"] == 48
            and rest["positionDeleteFiles"] == 1, "the two catalogs did not pin the historical snapshot")
    rows = rest_check["candidate"]["rowsSHA256"]
    require(rows == sql_check["candidate"]["rowsSHA256"], "catalog observations disagree")

    def external(table):
        path = storage / (table + "-legacy")
        return "--results", path / "duckdb.json", path / "candidate.json"

    _, legacy = run("legacy", *external("orders"), expect=1)
    witness = legacy["candidate"]["witness"]
    require(witness["row"] == ["tea", 5, True] and witness["observed"] == 4 and witness["expected"] == 3
            and witness["maskedLocations"] == [dict(path="data/region-west/orders-2.parquet", position=2)],
            "missing position-delete discrepancy")
    _, vector = run("vectorized", "--compare", "spark-vectorized", expect=3)
    require(vector["candidate"]["reason"] == "vectorized-boolean-rle", "unexpected Spark interruption")
    require(fingerprints(storage) == original, "reader mutated fixture storage")

    gate.schedule(2, "rewrite")
    run("metadata-race", expect=2, error=b"catalog pointer changed during capture")
    require(gate.head == 303, "expected a metadata-only catalog commit")
    run("stale-pin", "--metadata-sha256", pin, expect=2, error=b"metadata pin mismatch")
    run("stale-results", *external("orders"), expect=2, error=b"mismatched reader export")
    gate.schedule(3, "append")
    run("append-race", expect=2, error=b"catalog pointer changed during verification")
    require(gate.head != 303, "expected a new head")
    stable = fingerprints(storage)
    fresh, new_check = run("refreshed")
    require(fresh["binding"] != rest["binding"] and fresh["currentSnapshot"] == gate.head
            and fresh["binding"]["snapshotId"] == 202 and new_check["candidate"]["rowsSHA256"] == rows,
            "historical query changed after refreshing the pointer")

    eq, _ = run("equality", "--compare", "duckdb-spark", table="returns")
    require(eq["equalityDeleteFiles"] == 2 and eq["positionDeleteFiles"] == 1,
            "missing equality or position deletes")
    _, prior = run("equality-legacy", *external("returns"), table="returns", expect=1)
    require(prior["candidate"]["observedRows"] == 12 and prior["decision"] == "regression",
            "missing legacy DuckDB discrepancy")
    witness = prior["candidate"]["witness"]
    require(witness["row"] == ["east", 100] and witness["expected"] == 2 and witness["observed"] == 0
            and witness["survivingLocations"] == [dict(path="data/b-east.parquet", position=p)
                                                   for p in (0, 1)], "missing surviving rows")
    _, unsupported = run("equality-unavailable", table="returns", expect=3)
    require(unsupported["candidate"]["reason"] == "equality-deletes-unsupported",
            "the unsupported PyIceberg read was counted as a completed observation")
    require(fingerprints(storage) == stable, "reader mutated updated fixture storage")
    require(gate.denied == 0 and gate.planned is None, "unexpected route or missed catalog transition")
    for p in dest.rglob("*"):
        if p.is_file():
            content = read(p)
            require(str(storage).encode() not in content and endpoint.encode() not in content,
                    "absolute fixture locator in portable evidence")
    return dict(service="iceberg-rest-servlet-1.10.2", jdbc="sqlite-3.50.3.0",
                catalogGets=gate.count, historicalRowsSHA256=rows, results=results)


def archive(dest):
    """Retain a small portable equality-delete batch and its actual alternatives."""
    output = dest / "catalog_cases"
    output.mkdir()
    for source, name in [
        ("measurement", "measurement"),
        ("equality/catalog", "catalog"),
        ("equality/input/table/snapshot", "snapshot"),
        ("equality/input/table/baseline", "duckdb"),
        ("equality/input/table/candidate", "spark"),
        ("equality-legacy/input/table/candidate", "duckdb-legacy"),
        ("equality-unavailable/input/table/pending", "pyiceberg"),
    ]:
        write(output / (name + ".json"), decode(read(dest / (source + ".json"))))


def main():
    p = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    p.add_argument("--root", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    args = p.parse_args()
    os.environ.pop(TOKEN, None)
    root = args.root.resolve(strict=True)
    with new_directory(args.out) as dest, warehouse(root / "lean-iceberg") as (source, move):
        gate = LoadOnly(move)
        with service(source, gate) as endpoint:
            summary = measure(root, dest, source, gate, endpoint)
        write(dest / "measurement.json", summary)
        archive(dest)
    print(canonical(summary).decode())


if __name__ == "__main__":
    main()
