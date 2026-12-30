"""Run the operator-selected Java 17 runtime in a private directory and export complete rows."""

import os
from pathlib import Path
import re
import socket
import subprocess
from tempfile import TemporaryDirectory

from ..evolution.layout import use_repository
from ..formats import (MAX_DOCUMENT, RESULT, canonical, check_result, check_snapshot, decode, digest,
                       fields, identical, read, require, write)
from ..spark_export import check_files
from .runtime import COMPILER, FLINK, ICEBERG, JARS, verified

ENGINE = "flink-iceberg-bounded"
VERSION = f"{FLINK}+{ICEBERG}"
JAVA_SOURCE = Path(__file__).resolve().with_name("BoundedRead.java")


def request_for(metadata, snapshot, *, evolution):
    """Reconstruct the complete inventory before exposing any table path to the JVM."""
    from freeze import freeze
    from upgrade_format import validate_snapshot

    check_snapshot(snapshot)
    validate_snapshot(snapshot)
    check_files(metadata, snapshot)
    query = snapshot["query"]
    if evolution:
        from ..evolution.source import freeze_current
        _, rebuilt, _ = freeze_current(metadata, query)
    else:
        rebuilt = freeze(metadata, query)
    require(identical(rebuilt, snapshot), "snapshot differs from a fresh physical scan")
    content = read(metadata)
    binding = snapshot["binding"]
    require(digest(content) == binding["metadataSha256"], "metadata changed during preflight")
    table = decode(content)
    require("schema.name-mapping.default" not in table.get("properties", {}), "unsupported name fallback")
    selected, = [s for s in table["snapshots"] if s["snapshot-id"] == binding["snapshotId"]]
    inv = snapshot["inventory"]
    return dict(metadata=str(metadata), sequence=inv["sequence"], binding=binding,
                manifestList=selected["manifest-list"], query=query, fields=inv["columns"],
                limit=request_limit(snapshot))


def execute(java, cache, work):
    """Execute only fixed source and verified libraries, without inheriting JVM or catalog options."""
    require(os.pathsep not in str(work), "classpath separator in scratch path")
    classes = work / "classes"
    classes.mkdir()
    cp = os.pathsep.join([str(classes), *(str(cache / name) for name in JARS if name != COMPILER)])
    host = socket.gethostname()
    require(re.fullmatch(r"[A-Za-z0-9._-]+", host), "unexpected host name")
    hosts = work / "hosts"
    hosts.write_text(f"127.0.0.1 localhost {host}\n", encoding="ascii")
    environment = dict(HOME=str(work), PATH=os.defpath, LANG="C.UTF-8", TMPDIR=str(work))
    base = [str(java), "-XX:ActiveProcessorCount=2", "-XX:+PerfDisableSharedMem", "-Xms128m", "-Xmx1200m",
            "-Djava.net.preferIPv4Stack=true", f"-Djdk.net.hosts.file={hosts}", f"-Djava.io.tmpdir={work}",
            f"-Duser.home={work}", "-Duser.timezone=UTC", "-Dfile.encoding=UTF-8"]

    def run(name, cmd, timeout):
        log = work / (name + ".log")
        with log.open("xb") as output:
            result = subprocess.run(base + cmd, cwd=work, env=environment, timeout=timeout,
                                    stdin=subprocess.DEVNULL, stdout=output, stderr=subprocess.STDOUT)
        if result.returncode:
            with log.open("rb") as stream:
                stream.seek(max(0, log.stat().st_size - (64 << 10)))
                detail = stream.read().decode(errors="replace").splitlines()
            causes = [line.strip() for line in detail if line.strip().startswith(("Caused by:", "Exception in thread"))]
            reason = causes[-1] if causes else " ".join(detail[:5])
            raise ValueError(f"{name} failed ({result.returncode}) " + reason[:1200])

    run("compile", ["-jar", str(cache / COMPILER), "-17", "-proc:none", "-nowarn", "-classpath", cp,
                    "-d", str(classes), str(JAVA_SOURCE)], 90)
    opens = [f"--add-opens=java.base/{package}=ALL-UNNAMED"
             for package in ("java.lang", "java.util", "java.io", "java.nio", "sun.nio.ch")]
    run("Flink", [*opens, "-cp", cp, "BoundedRead"], 300)


def completed(work, request, snapshot):
    """A zero-length spool alone is never evidence of a successful empty scan."""
    from upgrade_format import validate_result

    receipt = fields(decode(read(work / "completed.json", 2048)), "flink", "iceberg", "jobId",
                     "tableUuid", "snapshotId", "rows", "requestSha256", "rowsSha256")
    binding = snapshot["binding"]
    require(receipt["flink"] == FLINK and receipt["iceberg"] == ICEBERG and
            re.fullmatch(r"[0-9a-f]{32}", receipt["jobId"]), "unexpected JVM runtime or job ID")
    require(receipt["tableUuid"] == binding["tableUuid"] and
            identical(receipt["snapshotId"], binding["snapshotId"]) and
            receipt["requestSha256"] == digest(request), "job completed for another request")
    raw = read(work / "rows.jsonl")
    require(digest(raw) == receipt["rowsSha256"], "sink bytes changed")
    count = receipt["rows"]
    require(type(count) is int and 0 <= count <= request_limit(snapshot) and
            count == raw.count(b"\n") and (not raw or raw.endswith(b"\n")), "incomplete sink output")
    # Split only on the one-byte line terminator. U+2028 and U+2029 can occur inside real strings.
    rows = [fields(decode(b'{"row":' + line + b'}'), "row")["row"] for line in raw.split(b"\n")[:-1]]
    result = dict(format=RESULT, binding=binding, engine=ENGINE, version=VERSION,
                  columns=snapshot["query"]["columns"], rows=sorted(rows, key=canonical))
    check_result(result, snapshot)
    validate_result(result, snapshot, {f["name"]: f["type"] for f in snapshot["inventory"]["columns"]})
    return result, receipt


def request_limit(snapshot):
    from upgrade_format import MAX_CELLS, MAX_ROWS
    return min(MAX_ROWS, 2 * MAX_CELLS // len(snapshot["query"]["columns"]))


def capture(*, root, metadata, snapshot, cache, java, scratch, out, evolution=False):
    use_repository(root)
    metadata = Path(os.path.abspath(metadata))
    require(metadata == metadata.resolve(strict=True), "supply the original metadata path without links")
    table = metadata.parent.parent
    dest = out.parent.resolve(strict=True) / out.name
    scratch = scratch.resolve(strict=True)
    cache = verified(cache)
    require(not os.path.lexists(dest), "use a new result filename")
    require(all(not p.is_relative_to(table) for p in (dest, scratch, cache)),
            "keep the cache, scratch directory and output outside the table")
    require(not dest.is_relative_to(cache) and not scratch.is_relative_to(cache), "cache is read-only")
    java = java.resolve(strict=True)
    require(java.is_file() and os.access(java, os.X_OK), "expected a Java 17 executable")
    snapshot_path = snapshot
    snapshot_bytes = read(snapshot_path)
    snapshot_digest = digest(snapshot_bytes)
    snapshot = decode(snapshot_bytes)
    del snapshot_bytes
    request = canonical(request_for(metadata, snapshot, evolution=evolution))
    with TemporaryDirectory(dir=scratch) as tmp:
        work = Path(tmp)
        (work / "request.json").write_bytes(request)
        execute(java, cache, work)
        result, receipt = completed(work, request, snapshot)
    require(digest(read(snapshot_path)) == snapshot_digest, "supplied snapshot changed during execution")
    check_files(metadata, snapshot)
    verified(cache)
    with TemporaryDirectory(dir=dest.parent) as staging:
        stage = Path(staging) / "result.json"
        write(stage, result, limit=MAX_DOCUMENT)
        os.link(stage, dest)  # Publish atomically without overwriting any existing capture.
    return receipt
