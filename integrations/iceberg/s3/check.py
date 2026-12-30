"""Replay the portable S3 captures and test the URI and response boundaries offline."""

import argparse
from email.message import Message
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace

from ..formats import canonical, decode, digest, read, require
from ..pack import package
from ..run import process
from .relay import Boundary, Handler, section
from .store import Identity, Scope, StorageError, origin

SAMPLE = Path(__file__).resolve().parent / "sample"


def denied(call, *args):
    try:
        call(*args)
    except (StorageError, ValueError):
        return
    raise ValueError("unexpected acceptance at S3 boundary")


def boundaries():
    scope = Scope("s3://audit-store/warehouse/orders")
    require(scope.relative(scope.root + "/data/region=west/o.parquet") == "data/region=west/o.parquet",
            "valid partition path rejected")
    for uri in ("s3://outside/warehouse/orders/data/o", "s3://audit-store/warehouse/orders-old/o",
                "s3://audit-store/warehouse/other/o", "s3a://audit-store/warehouse/orders/o",
                "https://audit-store/warehouse/orders/o", "file:///data/o", scope.root + "/../other",
                scope.root + "/%2e%2e/other", scope.root + "/a//b", scope.root + "/./key",
                scope.root + "/key?versionId=a", scope.root + "/key#x", scope.root + "/a\\b",
                scope.root + "/x%2fy", scope.root + "/a\nx", scope.root + "/glob*"):
        denied(scope.relative, uri)
    for uri in ("s3://user@bucket/orders", "s3://bucket", "s3://bucket/", "s3://bucket/../table",
                "s3://bucket:8000/t", "s3://bucket/t?token=do-not-store"):
        denied(Scope, uri)
    for name in ("v1.metadata.json", "metadata/sub/v1.metadata.json", "metadata/not-metadata"):
        denied(scope.metadata, scope.root + "/" + name)
    for addr, fixture in (("http://127.0.0.1:8080", False), ("http://other:8080", True),
                          ("https://example.org", True), ("https://a@host", False),
                          ("https://a/redirect", False), ("https://a?token=x", False),
                          ("https://a/f#fragment", False), ("http://127.0.0.1", True)):
        denied(origin, addr, "us-east-1", fixture)
    denied(origin, "https://storage.example", "region/header", False)
    require(origin("http://127.0.0.1:8100", "us-east-1", True).port == 8100
            and origin("https://storage.example:443", "us-east-1", False).hostname == "storage.example",
            "valid endpoint rejected")
    require(section("bytes=0-4", 10) == (0, 5) and section("bytes=6-", 10) == (6, 10)
            and section("bytes=-4", 10) == (6, 10), "incorrect range calculation")
    for value in ("bytes=-", "bytes=-0", "bytes=10-15", "bytes=6-3", "bytes=0-2,4-5", "invalid"):
        denied(section, value, 10)
    # A key inside the table is still ineligible unless the freezer pinned it.
    boundary = Boundary(SimpleNamespace(scope=scope, pins={"metadata/pinned": None}))
    for path in (scope.target("metadata/not-frozen"), scope.target("metadata/pinned") + "?list-type=2",
                 "/outside/data/f", "/audit-store/warehouse/orders/metadata/%2e%2e/pinned"):
        denied(boundary.serve, SimpleNamespace(path=path), False)
    errors = []
    request = SimpleNamespace(server=SimpleNamespace(boundary=boundary, server_port=8080),
                              headers=Message(), send_error=errors.append)
    request.headers["Host"] = "127.0.0.1:8080"
    Handler.read_object(request, False)
    request.headers["x-amz-security-token"] = "wrong-token"
    Handler.read_object(request, True)
    require(errors == [403, 403] and boundary.calls == 0, "unauthorized access reached storage")
    headers = Message()
    headers["Content-Length"] = "10"
    headers["ETag"] = '"opaque"'
    headers["Last-Modified"] = "Wed, 21 Oct 2015 07:28:00 GMT"
    first = Identity.parse(headers).receipt("key", "0" * 64)
    headers["x-amz-version-id"] = "new-version"
    second = Identity.parse(headers).receipt("key", "0" * 64)
    require(not first["versioned"] and second["versioned"] and
            first["identitySHA256"] != second["identitySHA256"], "version ID lost")
    headers["Content-Range"] = "bytes 0-9/20"
    denied(Identity.parse, headers)
    del headers["Content-Range"]
    headers["ETag"] = '"duplicate"'
    denied(Identity.parse, headers)


def replay(sample, root, work):
    folder = sample / "input/table"
    receipt = decode(read(sample / "storage.json"))
    snapshot = decode(read(folder / "snapshot.json"))
    artifacts = snapshot["inventory"]["artifacts"]
    objects = receipt["objects"]
    require(receipt["format"] == "iceberg-s3-v1" and receipt["binding"] == snapshot["binding"]
            and receipt["objectsSHA256"] == digest(canonical(objects))
            and receipt["versionedObjects"] == receipt["recheckedObjects"] == len(objects) == 10
            and receipt["bytes"] == sum(x["size"] for x in objects)
            and [{k: item[k] for k in ("path", "sha256", "size")} for item in objects] == artifacts,
            "inconsistent S3 receipt")
    actual = process(sample / "input", work / "pass", root)
    good, = actual["details"]["checks"]
    require(actual["status"] == "accepted" and good["expectedRows"] == 9 and good["binding"] == receipt["binding"]
            and good["binding"]["snapshotId"] == 202 and receipt["currentSnapshot"] == 303
            and b"theorem agree1 " in read(work / "pass" / good["proof"]), "S3 agreement missing")
    package(work / "legacy", [("table", folder / "snapshot.json", folder / "candidate.json", sample / "legacy.json")])
    result = process(work / "legacy", work / "fail", root)
    bad, = result["details"]["checks"]
    witness = bad["candidate"]["witness"]
    require(result["status"] == "refuted" and bad["candidate"]["observedRows"] == 10
            and witness["row"] == ["tea", 5, True] and witness["expected"] == 3 and witness["observed"] == 4
            and witness["maskedLocations"] == [dict(path="data/region=west/orders-2.parquet", position=2)]
            and b"theorem refuted1 " in read(work / "fail" / bad["proof"]), "S3 counterexample missing")
    summary = decode(read(sample / "measurement.json"))
    deleted = "data/west-deletes.parquet"
    require(all(deleted in item["fetched"] for item in receipt["readers"].values())
            and set(summary["directGets"]) == {"duckdb", "pyiceberg"}
            and all(deleted in reads for reads in summary["directGets"].values())
            and deleted not in summary["legacyReader"]["fetched"], "S3 GET observations changed")
    require(summary == decode(read(SAMPLE / "measurement.json")), "changed logical live results")


def main():
    p = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    p.add_argument("--root", type=Path, required=True)
    p.add_argument("--sample", type=Path, default=SAMPLE)
    args = p.parse_args()
    boundaries()
    with TemporaryDirectory() as tmp:
        replay(args.sample.resolve(strict=True), args.root.resolve(strict=True), Path(tmp))
    print("Checked S3 boundaries and replayed the 9-row agreement and 10-row counterexample.")


if __name__ == "__main__":
    main()
