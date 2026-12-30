"""Read one catalog entry and certify a query against the original local Iceberg files."""

import argparse
from contextlib import closing
from dataclasses import dataclass
from functools import partial
import http.client
import os
from pathlib import Path
import re
import sqlite3
import ssl
import subprocess
from tempfile import TemporaryDirectory
from urllib.parse import urlsplit
from uuid import UUID

from .formats import (MAX_DOCUMENT, PENDING, canonical, check_snapshot, decode, digest, identical,
                      label, new_directory, read, write)
from .pack import package
from .run import EXIT, process

HERE = Path(__file__).resolve().parent
TOKEN = "LEANFACTORY_ICEBERG_TOKEN"
IDENT = r"[a-zA-Z0-9_][a-zA-Z0-9_.-]{0,127}"
MAX_METADATA = 16 << 20


class CatalogError(Exception):
    """Only fixed messages may reach the operator from this boundary."""


def check(ok, reason):
    if not ok:
        raise CatalogError(reason)


def identifier(value):
    check(type(value) is str and re.fullmatch(IDENT, value), "invalid catalog identifier")
    return value


def absolute(value):
    """Require unambiguous local paths. Never rebase a storage URI."""
    check(type(value) is str and not re.search(r"[%\\?#\x00-\x1f\x7f]", value), "invalid storage URI")
    path = Path(urlsplit(value).path)
    check(path.is_absolute() and not str(path).startswith("//") and ".." not in path.parts
          and len(path.parts) > 1 and value in (str(path), "file:" + str(path), "file://" + str(path)),
          "expected a local absolute path or file URI")
    return path


def rest_request(base, prefix, namespace, table, token):
    """Construct only a single-table load route on the operator's origin."""
    check(type(base) is str and re.fullmatch(r"https?://[A-Za-z0-9.-]+(:[0-9]+)?(/[A-Za-z0-9_.-]+)*/?", base),
          "invalid REST origin or base path")
    endpoint = urlsplit(base)
    check(endpoint.port is None or 0 < endpoint.port <= 65535, "invalid REST port")
    for name in endpoint.hostname.split("."):
        check(re.fullmatch(r"[A-Za-z0-9]([A-Za-z0-9-]{0,61}[A-Za-z0-9])?", name), "invalid host name")
    secure = endpoint.scheme == "https"
    check(secure or (endpoint.hostname == "127.0.0.1" and token is None),
          "HTTP is limited to unauthenticated 127.0.0.1")
    parts = [identifier(p) for p in endpoint.path.strip("/").split("/") if p]
    parts.append("v1")
    if prefix is not None:
        parts.extend(identifier(p) for p in prefix.split("/"))
    parts.extend(["namespaces", identifier(namespace), "tables", identifier(table)])
    headers = {"Accept": "application/json", "Cache-Control": "no-cache"}
    if token is not None:
        check(re.fullmatch(r"[A-Za-z0-9._~+/-]{1,8192}=*", token) and len(token) <= 8192,
              "invalid bearer token")
        headers["Authorization"] = "Bearer " + token
    return endpoint, "/" + "/".join(parts) + "?snapshots=all", headers


def rest_lookup(request):
    endpoint, path, headers = request
    if endpoint.scheme == "https":
        context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
        context.load_default_certs()
        connection = http.client.HTTPSConnection(endpoint.hostname, endpoint.port, context=context, timeout=20)
    else:
        connection = http.client.HTTPConnection(endpoint.hostname, endpoint.port, timeout=20)
    with closing(connection):
        connection.request("GET", path, headers=headers)
        with connection.getresponse() as response:
            check(response.status == 200, f"loadTable returned HTTP {response.status}")
            check(response.headers.get_content_type() == "application/json", "expected a JSON REST response")
            raw = response.read(MAX_METADATA + 1)
            check(len(raw) <= MAX_METADATA, "loadTable response exceeds the metadata budget")
    reply = decode(raw)
    check(type(reply.get("metadata")) is dict and type(reply.get("metadata-location")) is str,
          "expected loadTable metadata and metadata-location")
    # Discard config, storage-credentials and every other server-supplied option.
    return reply["metadata-location"], reply["metadata"]


def sqlite_lookup(database, catalog, namespace, table):
    check(database.is_file() and database.resolve(strict=True) == database, "expected a local SQLite file")
    # WAL readers can create or alter companion files. Do not use immutable=1
    # on a live catalog, which could also hide a committed pointer change.
    with database.open("rb") as fp:
        header = fp.read(20)
    check(header[:16] == b"SQLite format 3\x00" and header[18:20] == b"\x01\x01",
          "expected a SQLite catalog in rollback-journal mode")
    with closing(sqlite3.connect(database.as_uri() + "?mode=ro", uri=True, timeout=5)) as db:
        db.execute("PRAGMA query_only=ON")
        db.execute("PRAGMA trusted_schema=OFF")
        schema = db.execute("SELECT type FROM sqlite_schema WHERE name='iceberg_tables'").fetchall()
        check(schema == [("table",)], "missing Iceberg SQL catalog table")
        columns = {c[1] for c in db.execute("PRAGMA table_info(iceberg_tables)")}
        statement = ("SELECT metadata_location FROM iceberg_tables WHERE catalog_name COLLATE BINARY=? "
                     "AND table_namespace COLLATE BINARY=? AND table_name COLLATE BINARY=?")
        if "iceberg_type" in columns:
            statement += " AND (iceberg_type='TABLE' OR iceberg_type IS NULL)"
        rows = db.execute(statement + " LIMIT 2", (catalog, namespace, table)).fetchall()
        check(len(rows) == 1 and type(rows[0][0]) is str, "missing or ambiguous catalog table")
        return rows[0][0], None


def source(args):
    # Clear even an unused token from the environment before starting any reader.
    token = os.environ.pop(TOKEN, None)
    namespace, table = identifier(args.namespace), identifier(args.table)
    if args.sqlite is not None:
        check(args.prefix is None and not args.bearer_env and args.catalog_name is not None,
              "SQLite requires --catalog-name and excludes REST options")
        return partial(sqlite_lookup, args.sqlite.absolute(), identifier(args.catalog_name), namespace, table)
    check(args.catalog_name is None, "--catalog-name is only for SQLite")
    check(not args.bearer_env or token, "missing LEANFACTORY_ICEBERG_TOKEN")
    request = rest_request(args.rest, args.prefix, namespace, table, token if args.bearer_env else None)
    return partial(rest_lookup, request)


@dataclass(frozen=True)
class Pointer:
    uri: str
    file: Path
    sha256: str
    head: int


def selected(table, snapshot):
    hits = [s for s in table["snapshots"] if identical(s["snapshot-id"], snapshot)]
    check(len(hits) == 1, "requested snapshot missing, expired or ambiguous")
    return hits[0]


def resolve(lookup, root, args):
    uri, echo = lookup()
    path = absolute(uri)
    check(path.parent == root / "metadata" and path.name.endswith(".metadata.json")
          and path.resolve(strict=True) == path, "metadata pointer outside the approved table")
    raw = read(path, MAX_METADATA)
    checksum = digest(raw)
    check(args.metadata_sha256 in (None, checksum), "metadata pin mismatch")
    data = decode(raw)
    check(data["format-version"] == 2 and data["table-uuid"] == args.table_uuid,
          "expected the approved Iceberg v2 table UUID")
    check(absolute(data["location"].rstrip("/")) == root, "table location differs from approved root")
    check(not {"py-io-impl", "io-impl"}.intersection(data.get("properties", {})),
          "custom storage implementations are outside the local profile")
    head = data["current-snapshot-id"]
    check(type(head) is int and 0 < head < 2**63, "invalid current snapshot")
    selected(data, head)
    snap = selected(data, args.snapshot)
    if echo is not None:
        # Servers may serialize other fields with different defaults. Bind the
        # identities of both snapshots and inspect only the file for execution.
        for key in ("table-uuid", "location", "format-version", "current-snapshot-id", "last-sequence-number"):
            check(identical(data[key], echo[key]), "catalog and stored table metadata disagree")
        for item in (snap, selected(data, head)):
            other = selected(echo, item["snapshot-id"])
            for key in ("sequence-number", "manifest-list", "parent-snapshot-id", "schema-id"):
                check(identical(item.get(key), other.get(key)), "catalog and stored snapshots disagree")
    return Pointer(uri, path, checksum, head)


def invoke(cwd, argv, home, failure, allowed=(0,)):
    env = {k: os.environ[k] for k in ("PATH", "JAVA_HOME", "LANG", "LC_ALL") if k in os.environ}
    env.update(HOME=str(home), TMPDIR=str(home), OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1")
    job = subprocess.run(argv, cwd=cwd, env=env, timeout=600, stdin=subprocess.DEVNULL,
                         stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    check(job.returncode in allowed, failure)
    return job


def export(repo, work, base, frozen, pair):
    """Distinguish a reader's explicit lack of support from a bad capture."""
    flags = {"duckdb-pyiceberg": [], "duckdb-spark": ["--duckdb-only"]}.get(pair, ["--freeze-only"])
    args = [*base, "--out", frozen.parent]
    error = "capture failed, check the table profile, file availability and reader installation"
    job = invoke(repo, [*args, *flags], work, error, (0, 2) if not flags else (0,))
    if job.returncode == 0:
        return
    check(job.stdout, error)
    notice = decode(job.stdout)
    check(notice["status"] == "unavailable" and notice["verified"] is False
          and notice["engine"] == "pyiceberg" and notice["reason"] == "equality-deletes-unsupported", error)
    invoke(repo, [*args, "--duckdb-only"], work, error)
    snapshot = check_snapshot(decode(read(frozen)))
    check(snapshot["inventory"].get("equalityDeletes") and identical(snapshot["binding"], notice["binding"]),
          "missing or inconsistent reader binding")
    write(frozen.parent / "pyiceberg.json", dict(format=PENDING, binding=notice["binding"],
                                                 reason=notice["reason"], **label(notice)))


def spark(metadata, frozen, home, mode, version, *, candidate):
    dest = home / ("candidate.json" if candidate else "baseline.json")
    invoke(HERE.parents[1], [
        HERE / ".venv/bin/python", "-EB", "-m", "integrations.iceberg.spark_export",
        "--runtime", version, "--mode", mode, "--metadata", metadata, "--snapshot", frozen, "--out", dest,
    ], home, "Spark export failed", allowed=(0, 3) if candidate else (0,))
    return dest


def capture(args):
    lookup = source(args)
    root = absolute(str(args.table_root.absolute()))
    check(root.is_dir() and root.resolve(strict=True) == root, "expected a canonical table root")
    check(str(UUID(args.table_uuid)) == args.table_uuid, "expected a canonical table UUID")
    query = decode(read(args.query))
    check(0 < args.snapshot < 2**63 and identical(query["snapshotId"], args.snapshot),
          "query must name the pinned snapshot")
    repo = args.root.resolve(strict=True) / "lean-iceberg"
    resolve_now = partial(resolve, lookup, root, args)
    with new_directory(args.out, root) as stage, TemporaryDirectory() as tmp:
        work = Path(tmp)
        pin = resolve_now()
        frozen = work / "source/snapshot.json"
        write(work / "query.json", query, limit=MAX_DOCUMENT)
        base = [repo / ".venv/bin/python", "-EB", "scripts/upgrade.py", "--metadata", pin.file,
                "--query", work / "query.json"]
        pair = None if args.freeze_only or args.results else args.compare or "duckdb-pyiceberg"
        export(repo, work, base, frozen, pair)
        snap = check_snapshot(decode(read(frozen)))
        binding = snap["binding"]
        check(binding["tableUuid"] == args.table_uuid and binding["metadataSha256"] == pin.sha256
              and identical(query, snap["query"]), "captured a different table or query")
        if args.freeze_only:
            write(stage / "snapshot.json", snap, limit=MAX_DOCUMENT)
        else:
            if args.results:
                before, after = args.results
            elif pair == "duckdb-pyiceberg":
                before, after = frozen.parent / "duckdb.json", frozen.parent / "pyiceberg.json"
            elif pair == "duckdb-spark":
                before = frozen.parent / "duckdb.json"
                after = spark(pin.file, frozen, work, "row", "1.10.2", candidate=True)
            else:
                vectorized = pair == "spark-vectorized"
                before = spark(pin.file, frozen, work, "row", "1.10.2" if vectorized else "1.9.2",
                               candidate=False)
                after = spark(pin.file, frozen, work, "vectorized" if vectorized else "row", "1.10.2",
                              candidate=True)
            try:
                package(stage / "input", [("table", frozen, before, after)])
            except (OSError, ValueError, TypeError, KeyError) as exc:
                raise CatalogError("missing, invalid or mismatched reader export") from exc
        check(pin == resolve_now(), "catalog pointer changed during capture")
        status = "frozen"
        if not args.freeze_only:
            status = process(stage / "input", stage / "report", args.root)["status"]
        invoke(repo, [*base, "--recheck", frozen], work, "physical inventory changed or became unreadable")
        check(pin == resolve_now(), "catalog pointer changed during verification")
        inventory = snap["inventory"]
        receipt = dict(format="iceberg-catalog-v1", source="sqlite" if args.sqlite else "rest",
                       binding=binding, currentSnapshot=pin.head, status=status, pointerReads=3,
                       artifacts=len(inventory["artifacts"]), dataFiles=len(inventory["files"]),
                       positionDeleteFiles=len(inventory["deletes"]),
                       equalityDeleteFiles=len(inventory.get("equalityDeletes", [])),
                       physicalRows=sum(len(f["rows"]) for f in inventory["files"]))
        write(stage / "catalog.json", receipt)
    return receipt


def parser():
    p = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    endpoint = p.add_mutually_exclusive_group(required=True)
    endpoint.add_argument("--rest", help="trusted HTTPS catalog base or http://127.0.0.1:PORT")
    endpoint.add_argument("--sqlite", type=Path, help="trusted Iceberg SQL catalog database file")
    p.add_argument("--prefix", help="REST prefix after /v1/")
    p.add_argument("--bearer-env", action="store_true", help="use " + TOKEN + " for HTTPS only")
    p.add_argument("--catalog-name", help="SQLite catalog name")
    for key in ("namespace", "table", "table-uuid"):
        p.add_argument("--" + key, required=True)
    for key in ("root", "table-root", "query", "out"):
        p.add_argument("--" + key, type=Path, required=True)
    p.add_argument("--snapshot", type=int, required=True)
    p.add_argument("--metadata-sha256", help="optional independent metadata byte pin")
    mode = p.add_mutually_exclusive_group()
    mode.add_argument("--compare", choices=("duckdb-pyiceberg", "duckdb-spark", "spark-upgrade", "spark-vectorized"))
    mode.add_argument("--freeze-only", action="store_true", help="omit all readers and proofs")
    mode.add_argument("--results", type=Path, nargs=2, metavar=("BASELINE", "CANDIDATE"),
                      help="compare externally supplied reader exports against the fresh inventory")
    return p


def main():
    p = parser()
    args = p.parse_args()
    try:
        receipt = capture(args)
    except CatalogError as exc:
        p.error(str(exc))
    except Exception:
        # Network, service, driver, input and child errors may include sensitive data.
        p.error("invalid input, unavailable catalog, failed reader or incomplete verification")
    print(canonical(receipt).decode())
    return 0 if args.freeze_only else EXIT[receipt["status"]]


if __name__ == "__main__":
    raise SystemExit(main())
