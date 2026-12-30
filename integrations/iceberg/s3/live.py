"""Exercise the read-only capture over a fresh loopback Moto S3 service."""

import argparse
from collections import Counter
from contextlib import closing, contextmanager
import os
from pathlib import Path
from secrets import compare_digest, token_hex
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
from threading import Thread

import boto3
from botocore.config import Config
from moto.server import create_backend_app
from werkzeug.serving import WSGIRequestHandler, make_server
from werkzeug.wrappers import Response

from ..formats import canonical, decode, digest, new_directory, read, require, write
from .relay import exported, native
from .store import ENV

HERE = Path(__file__).resolve().parent
HUB = HERE.parents[2]
BUCKET = "factory-audit"
EAST = "data/region=east/orders-1.parquet"


class Quiet(WSGIRequestHandler):
    def log(self, *args):
        pass


class Audit:
    """Observe real upstream requests and inject distinct, explicitly labelled controls."""

    def __init__(self):
        self.app = create_backend_app("s3")
        self.events = Counter()
        self.forbidden = []
        self.table = self.action = self.rewrite = None
        self.triggered = False
        self.direct = None

    def start(self, table, action):
        self.table, self.action = table, action
        self.events.clear()
        self.triggered = False

    def __call__(self, env, respond):
        auth = env.get("HTTP_AUTHORIZATION", "")
        if auth.startswith("AWS4-HMAC-SHA256 Credential=fixture-writer/"):
            return self.app(env, respond)
        verb, path = env["REQUEST_METHOD"], env["PATH_INFO"]
        prefix = f"/{BUCKET}/warehouse/{self.table}/"
        if self.direct is not None:
            token, allowed, fetched = self.direct
            if (auth.startswith("AWS4-HMAC-SHA256 Credential=local-reader/")
                    and compare_digest(env.get("HTTP_X_AMZ_SECURITY_TOKEN", ""), token)
                    and verb in ("HEAD", "GET") and not env["QUERY_STRING"]
                    and path.startswith(prefix) and path.removeprefix(prefix) in allowed):
                if verb == "GET":
                    fetched.add(path.removeprefix(prefix))
                return self.app(env, respond)
        if (not auth.startswith("AWS4-HMAC-SHA256 Credential=fixture-reader/")
                or not path.startswith(prefix) or verb not in ("HEAD", "GET")
                or env["QUERY_STRING"] or (verb == "GET" and not env.get("HTTP_IF_MATCH"))):
            self.forbidden.append((verb, path))
            return Response(status=403)(env, respond)
        name = path.removeprefix(prefix)
        self.events[verb, name] += 1
        if self.action == "redirect":
            self.triggered = True
            return Response("do-not-log-response", 307, headers={"Location": "/another-bucket/private"})(env, respond)
        if self.events[verb, name] == 2:
            if self.action == "rewrite" and name == EAST and verb == "HEAD":
                self.rewrite()
                self.triggered = True
            targets = {"corruption": EAST, "reader-corruption": "data/region=west/orders-2.parquet"}
            if verb == "GET" and targets.get(self.action) == name:
                # Test the content check independently of the unchanged S3 identity headers.
                response = Response.from_app(self.app, env)
                response.data = bytes([response.data[0] ^ 1]) + response.data[1:]
                self.triggered = True
                return response(env, respond)
        return self.app(env, respond)


@contextmanager
def service():
    audit = Audit()
    server = make_server("127.0.0.1", 0, audit, threaded=True, request_handler=Quiet)
    port = server.server_port
    endpoint = f"http://127.0.0.1:{port}"
    thread = Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        client = boto3.client("s3", endpoint_url=endpoint, region_name="us-east-1",
                              aws_access_key_id="fixture-writer", aws_secret_access_key="local-only",
                              config=Config(proxies={}, s3={"addressing_style": "path"}))
        with closing(client) as writer:
            writer.create_bucket(Bucket=BUCKET)
            writer.put_bucket_versioning(Bucket=BUCKET, VersioningConfiguration={"Status": "Enabled"})

            def rewrite():
                args = dict(Bucket=BUCKET, Key="warehouse/orders/" + EAST)
                before = writer.get_object(**args)
                data = before["Body"].read()
                if before["ETag"].endswith('-1"'):
                    # Arrow used a one-part multipart upload. Repeat the same upload shape.
                    upload = writer.create_multipart_upload(**args)
                    key = dict(**args, UploadId=upload["UploadId"])
                    part = writer.upload_part(**key, PartNumber=1, Body=data)
                    writer.complete_multipart_upload(
                        **key, MultipartUpload={"Parts": [{"PartNumber": 1, "ETag": part["ETag"]}]})
                else:
                    writer.put_object(**args, Body=data)
                after = writer.get_object(**args)
                require(after["Body"].read() == data and before["ETag"] == after["ETag"]
                        and before["VersionId"] != after["VersionId"],
                        "expected a byte-identical new version")
            audit.rewrite = rewrite
            yield audit, writer, endpoint, port
    finally:
        server.shutdown()
        thread.join()
        server.server_close()


def versions(writer):
    listing = writer.list_object_versions(Bucket=BUCKET)
    require(not listing["IsTruncated"] and not listing.get("DeleteMarkers"), "unexpected fixture deletion")
    return {(item["Key"], item["VersionId"]) for item in listing["Versions"]}


def direct_reads(repo, tmp, audit, port, receipt, snapshot):
    """Compare native SDKs directly against the fixture, with the production relay absent."""
    allowed = {item["path"] for item in receipt["objects"]}
    reads = {}
    paths = []
    for engine in ("duckdb", "pyiceberg"):
        token, fetched = token_hex(32), set()
        audit.direct = token, allowed, fetched
        try:
            job = native(repo, snapshot, engine, False, f"s3://{BUCKET}/warehouse/orders", port, token)
        finally:
            audit.direct = None
        result, reads[engine] = exported(job, snapshot, engine, fetched)
        require("data/west-deletes.parquet" in fetched and "data/region=west/orders-2.parquet" in fetched,
                "native reader did not load the S3 data and delete files")
        paths.append(tmp / (engine + ".json"))
        write(paths[-1], result)
    return paths, reads


def measure(root, out, tmp, audit, writer, endpoint, port):
    repo = root / "lean-iceberg"
    env = {k: v for k, v in os.environ.items() if k not in ENV and not k.startswith(("AWS_", "PYTHON"))}
    env.update(AWS_EC2_METADATA_DISABLED="true", OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1")
    fixture = subprocess.run([repo / ".venv/bin/python", "-I", HERE / "fixture.py", str(port)],
                             cwd=repo, env=env, capture_output=True, timeout=180)
    require(fixture.returncode == 0, "native S3 fixture writer failed")
    setup = decode(fixture.stdout)
    require(setup["bucket"] == BUCKET, "wrong fixture bucket")
    for sid in (101, 202):
        write(tmp / f"query-{sid}.json", {**setup["query"], "snapshotId": sid})
    before = versions(writer)
    outcomes = {}

    def run(name, *options, expected=0, case="orders", sid=202, action=None, signal=None):
        audit.start(case, action)
        uri = f"s3://{BUCKET}/warehouse/{case}"
        dest = out / name
        result = subprocess.run([
            sys.executable, "-EB", "-m", "integrations.iceberg.s3", "--root", root, "--endpoint", endpoint,
            "--loopback-fixture", "--region", "us-east-1", "--table-root", uri, "--table-uuid", setup["uuid"],
            "--metadata", uri + "/metadata/v1.metadata.json", "--snapshot", str(sid),
            "--query", tmp / f"query-{sid}.json", "--out", dest, *options,
        ], cwd=HUB, env=env, capture_output=True, timeout=1100)
        require(not audit.forbidden, "unauthorized request reached the S3 server")
        require(result.returncode == expected, f"{name} returned {result.returncode}. {result.stderr[-450:]!r}")
        require(not action or audit.triggered, "control did not reach the intended read")
        if expected == 2:
            require(not dest.exists() and result.stderr and (not signal or signal in result.stderr)
                    and b"do-not-log-response" not in result.stderr, "failed S3 check published output")
            outcomes[name] = "invalid"
            return
        receipt = decode(read(dest / "storage.json"))
        require(receipt["status"] == decode(result.stdout)["status"], "receipt mismatch")
        outcomes[name] = receipt["status"]
        paths = {obj["path"] for obj in receipt["objects"]}
        require(receipt["versionedObjects"] == receipt["recheckedObjects"] == len(paths)
                and receipt["currentSnapshot"] == 303 and receipt["binding"]["snapshotId"] == sid,
                "unexpected object identities or snapshot")
        require(all(audit.events[verb, path] >= 2 for path in paths for verb in ("HEAD", "GET"))
                and paths == {path for _, path in audit.events}, "missing or out-of-snapshot object checks")
        for item in receipt["readers"].values():
            require(all(audit.events["GET", path] >= 3 for path in item["fetched"]),
                    "reader did not fetch fresh upstream bytes")
        if receipt["status"] == "frozen":
            require(not (dest / "report").exists(), "unverified capture published a verdict")
            return receipt
        report = decode(read(dest / "report/result.json"))
        check, = report["details"]["checks"]
        require(digest(read(dest / "report" / check["proof"])) == check["proofSHA256"]
                and check["status"] == receipt["status"] and check["binding"] == receipt["binding"],
                "missing or inconsistent Lean evidence")
        return receipt, check

    frozen = run("frozen", "--freeze-only", "--require-versioned")
    pin = ("--objects-sha256", frozen["objectsSHA256"], "--metadata-sha256", frozen["binding"]["metadataSha256"])
    good, current = run("current", "--require-versioned", *pin)
    require(current["expectedRows"] == 9 and current["decision"] == "ready" and good["physicalRows"] == 48
            and good["recheckedObjects"] == 10, "unexpected selected snapshot")
    inputs = out / "current/input/table"
    require(read(inputs / "snapshot.json") == read(out / "frozen/snapshot.json"), "changed frozen inventory")
    exports, direct = direct_reads(repo, tmp, audit, port, good, decode(read(inputs / "snapshot.json")))
    observed = ("--results", *exports, *pin)
    _, external = run("external", *observed)
    require(current == external, "same exported reader files produced different evidence")
    _, historical = run("historical", sid=101)
    require(historical["expectedRows"] == 0 and historical["decision"] == "ready", "time travel failed")
    _, compatible = run("duckdb", "--compare", "duckdb-legacy", *pin)
    require(compatible["decision"] == "ready", "unexpected DuckDB comparison")
    old, legacy = run("legacy", "--compare", "pyiceberg-legacy", *pin, expected=1)
    witness = legacy["candidate"]["witness"]
    require(legacy["decision"] == "regression" and witness["row"] == ["tea", 5, True]
            and witness["expected"] == 3 and witness["observed"] == 4
            and witness["maskedLocations"] == [dict(path="data/region=west/orders-2.parquet", position=2)],
            "unexpected position-delete counterexample")
    deleted = "data/west-deletes.parquet"
    require(deleted in old["readers"]["baseline"]["fetched"] and deleted not in old["readers"]["candidate"]["fetched"],
            "historical delete object observation changed")
    run("redirect", "--freeze-only", action="redirect", expected=2, signal=b"S3 HEAD returned HTTP 307")
    require(sum(audit.events.values()) == 1, "unexpected redirect follow-up")
    run("foreign", "--freeze-only", case="foreign", expected=2, signal=b"outside approved table")
    run("stale-delete", "--freeze-only", case="stale-delete", expected=2)
    require(audit.events["GET", deleted] == 1, "stale delete was not read")
    run("corruption", "--freeze-only", action="corruption", expected=2, signal=b"object bytes changed")
    run("reader-corruption", action="reader-corruption", expected=2, signal=b"object bytes changed")
    require(versions(writer) == before, "read-only operations changed S3 objects")
    run("replacement", *observed, action="rewrite", expected=2, signal=b"object identity changed")
    run("stale-pin", "--freeze-only", *pin, expected=2, signal=b"object set pin mismatch")
    fresh = run("refreshed", "--freeze-only")
    require(fresh["binding"] == frozen["binding"] and fresh["objectsSHA256"] != frozen["objectsSHA256"]
            and len(versions(writer) - before) == 1, "byte-identical version change was lost")
    writer.put_bucket_versioning(Bucket=BUCKET, VersioningConfiguration={"Status": "Suspended"})
    key = dict(Bucket=BUCKET, Key="warehouse/orders/metadata/v1.metadata.json")
    writer.put_object(**key, Body=writer.get_object(**key)["Body"].read())
    run("no-version", "--freeze-only", "--require-versioned", expected=2, signal=b"no version ID")
    for file in out.rglob("*"):
        if file.is_file():
            data = read(file)
            require(all(value not in data for value in (b"s3://", endpoint.encode(), b"fixture-reader",
                                                        b"fixture-writer", b"local-only")),
                    "raw storage locator or credential in portable evidence")
    archive = out / "sample"
    archive.mkdir()
    shutil.copytree(out / "current/input", archive / "input")
    shutil.copyfile(out / "current/storage.json", archive / "storage.json")
    shutil.copyfile(out / "legacy/input/table/candidate.json", archive / "legacy.json")
    record = dict(service="moto-s3-5.1.14", head=303, selected=202, objects=good["recheckedObjects"],
                  expectedRows=current["expectedRows"], historicalReaderRows=legacy["candidate"]["observedRows"],
                  directGets=direct, legacyReader=old["readers"]["candidate"], scenarios=outcomes)
    write(archive / "measurement.json", record)
    return record


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    for name in list(os.environ):
        if name in ENV or name.startswith("AWS_"):
            os.environ.pop(name)
    os.environ.update(AWS_EC2_METADATA_DISABLED="true", AWS_CONFIG_FILE=os.devnull,
                      AWS_SHARED_CREDENTIALS_FILE=os.devnull)
    with new_directory(args.out) as dest, TemporaryDirectory() as tmp, service() as local:
        report = measure(args.root.resolve(strict=True), dest, Path(tmp), *local)
    print(canonical(report).decode())


if __name__ == "__main__":
    main()
