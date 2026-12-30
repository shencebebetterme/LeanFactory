"""Confine signed S3 reads to one explicit origin and the approved table prefix."""

from contextlib import closing
from dataclasses import dataclass
import http.client
from importlib.util import module_from_spec, spec_from_file_location
import os
import re
import ssl
import sys
from urllib.parse import quote, urlsplit

from ..formats import canonical, check_snapshot, decode, digest, identical, read

MAX_OBJECT = 64 << 20
MAX_BYTES = 256 << 20
MAX_OBJECTS = 1536
ENV = ("LEANFACTORY_S3_ACCESS_KEY_ID", "LEANFACTORY_S3_SECRET_ACCESS_KEY", "LEANFACTORY_S3_SESSION_TOKEN")


class StorageError(Exception):
    """Only non-sensitive diagnostics may cross the CLI boundary."""


def check(ok, message):
    if not ok:
        raise StorageError(message)


def key(value):
    check(type(value) is str and 1 <= len(value) <= 1024 and
          all(p not in (".", "..") and re.fullmatch(r"[A-Za-z0-9._=-]{1,255}", p)
              for p in value.split("/")), "invalid or ambiguous S3 object key")
    return value


class Scope:
    def __init__(self, uri):
        matched = re.fullmatch(r"s3://([a-z0-9][a-z0-9.-]{1,61}[a-z0-9])/(.+)", uri)
        check(matched, "expected a canonical s3://bucket/table-prefix")
        self.bucket, self.prefix = matched.groups()
        check(".." not in self.bucket and not re.fullmatch(r"[0-9.]+", self.bucket), "invalid S3 bucket")
        key(self.prefix)
        self.root = uri

    def relative(self, uri):
        check(type(uri) is str and uri.startswith(self.root + "/"), "S3 reference outside approved table")
        relative = key(uri[len(self.root) + 1:])
        key(self.prefix + "/" + relative)
        return relative

    def target(self, relative):
        return "/" + self.bucket + "/" + key(self.prefix + "/" + key(relative))

    def metadata(self, uri):
        relative = self.relative(uri)
        check(re.fullmatch(r"metadata/[^/]+\.metadata\.json", relative), "expected a pinned metadata object")
        return relative


def origin(address, region, fixture):
    check(re.fullmatch(r"https?://[A-Za-z0-9.-]+(:[0-9]{1,5})?", address), "expected a bare S3 endpoint")
    parts = urlsplit(address)
    check(parts.port is None or 0 < parts.port <= 65535, "invalid endpoint port")
    check(all(re.fullmatch(r"[A-Za-z0-9]([A-Za-z0-9-]{0,61}[A-Za-z0-9])?", label)
              for label in parts.hostname.split(".")), "invalid endpoint host")
    if fixture:
        check(parts.scheme == "http" and parts.hostname == "127.0.0.1" and parts.port,
              "fixture mode requires HTTP on 127.0.0.1 with an explicit port")
    else:
        check(parts.scheme == "https", "HTTPS required for credentialed reads")
    check(re.fullmatch(r"[a-z0-9][a-z0-9-]{0,62}", region), "invalid S3 region")
    return parts


def credentials(fixture):
    from botocore.credentials import Credentials
    access, secret, session = (os.environ.pop(name, None) for name in ENV)
    if fixture:
        check(not (access or secret or session), "remove external S3 credentials before running a local fixture")
        return Credentials("fixture-reader", "local-only")
    check(access and secret and re.fullmatch("[A-Za-z0-9._-]{1,256}", access)
          and all(v is None or re.fullmatch(r"[!-~]{1,8192}", v) for v in (secret, session)),
          "supply explicit read-only LEANFACTORY_S3 credentials")
    return Credentials(access, secret, session)


@dataclass(frozen=True)
class Identity:
    size: int
    etag: str
    modified: str
    version: str | None

    @classmethod
    def parse(cls, headers):
        def field(name, pattern, optional=False):
            values = headers.get_all(name, [])
            if not values and optional:
                return None
            check(len(values) == 1 and re.fullmatch(pattern, values[0]), "absent or invalid S3 object headers")
            return values[0]

        size = int(field("Content-Length", "[0-9]{1,12}"))
        check(size <= MAX_OBJECT and not headers.get("Transfer-Encoding") and not headers.get("Content-Range"),
              "oversize or incomplete S3 object")
        return cls(size, field("ETag", r'"[a-zA-Z0-9._:+/=-]{1,256}"'),
                   field("Last-Modified", r"[a-zA-Z0-9 ,:+-]{1,128}"),
                   field("x-amz-version-id", r"[!-~]{1,2048}", optional=True))

    def receipt(self, relative, checksum):
        # Keep raw endpoint, ETag, timestamps and opaque service version IDs private.
        stamp = digest(canonical([self.size, self.etag, self.modified, self.version]))
        return dict(path=relative, size=self.size, sha256=checksum, identitySHA256=stamp,
                    versioned=self.version not in (None, "null"))


class S3:
    """Use Botocore for signing only. No redirects, retry handlers, proxies or endpoint discovery."""

    def __init__(self, scope, endpoint, region, fixture):
        self.scope = scope
        self.endpoint = origin(endpoint, region, fixture)
        self.region = region
        self.creds = credentials(fixture)
        self.tls = None
        if not fixture:
            self.tls = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
            self.tls.load_default_certs()

    def request(self, relative, identity=None):
        from botocore.auth import S3SigV4Auth
        from botocore.awsrequest import AWSRequest

        method = "HEAD" if identity is None else "GET"
        target = quote(self.scope.target(relative), safe="/")
        headers = {"Host": self.endpoint.netloc, "Cache-Control": "no-cache"}
        if identity:
            headers["If-Match"] = identity.etag
        request = AWSRequest(method=method, url=self.endpoint.geturl() + target, headers=headers)
        S3SigV4Auth(self.creds, "s3", self.region).add_auth(request)
        host, port = self.endpoint.hostname, self.endpoint.port
        connection = (http.client.HTTPSConnection(host, port, timeout=20, context=self.tls)
                      if self.tls else http.client.HTTPConnection(host, port, timeout=20))
        with closing(connection):
            connection.request(method, target, headers=dict(request.headers))
            with connection.getresponse() as response:
                check(response.status == 200, f"S3 {method} returned HTTP {response.status}")
                observed = Identity.parse(response.headers)
                if identity is None:
                    return observed
                check(observed == identity, "S3 object identity changed")
                body = response.read(identity.size + 1)
                check(len(body) == identity.size, "incomplete S3 response")
                return body


class Objects:
    """Stage exact object bytes for the independent freezer. Readers fetch again over S3."""

    def __init__(self, transport, cache, *, require_versioned=False):
        self.require_versioned = require_versioned
        self.s3 = transport
        self.scope = transport.scope
        self.cache = cache
        self.pins = {}
        self.size = 0

    def resolve(self, uri):
        if uri == self.scope.root:
            return self.cache
        relative = self.scope.relative(uri)
        path = self.cache / relative
        if relative not in self.pins:
            check(len(self.pins) < MAX_OBJECTS, "S3 object count exceeds capture budget")
            identity = self.s3.request(relative)
            check(not self.require_versioned or identity.version not in (None, "null"),
                  "S3 object has no version ID")
            self.size += identity.size
            check(self.size <= MAX_BYTES, "S3 byte budget exceeded")
            body = self.s3.request(relative, identity)
            if relative.endswith(".metadata.json"):
                check(len(body) <= 16 << 20, "oversize S3 metadata")
                properties = decode(body).get("properties", {})
                check(type(properties) is dict and not any(k.lower().startswith(
                    ("py-io-impl", "io-impl", "s3.", "s3a.", "aws.", "fs.", "http.", "client.", "hadoop."))
                    for k in properties), "custom storage properties are unsupported")
            self.pins[relative] = identity, digest(body)
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open("xb") as f:
                f.write(body)
        return path

    def fetch(self, relative, *, head=False):
        check(relative in self.pins, "unfrozen S3 object requested")
        identity, checksum = self.pins[relative]
        if head:
            check(self.s3.request(relative) == identity, "S3 object identity changed")
            return identity
        body = self.s3.request(relative, identity)
        check(digest(body) == checksum, "S3 object bytes changed")
        return body

    def recheck(self):
        # Re-read every object including files a query optimizer skipped. Metadata was pinned first.
        for path in reversed(self.pins):
            self.fetch(path, head=True)
            self.fetch(path)

    def receipt(self):
        return [info.receipt(name, checksum) for name, (info, checksum) in sorted(self.pins.items())]


def adapted_freezer(scripts, objects):
    """Load a private instance of the trusted sibling's freezer with one URI resolver."""
    spec = spec_from_file_location("iceberg_s3_freezer", scripts / "freeze.py")
    freezer = module_from_spec(spec)
    sys.path.insert(0, str(scripts))
    try:
        spec.loader.exec_module(freezer)
    finally:
        sys.path.pop(0)
    parse_avro = freezer.avro

    def checked_avro(path, limit):
        header, rows = parse_avro(path, limit)
        for row in rows:
            if "manifest_path" in row:
                objects.scope.relative(row["manifest_path"])
            else:
                data = row["data_file"]
                objects.scope.relative(data["file_path"])
                if data.get("referenced_data_file") is not None:
                    objects.scope.relative(data["referenced_data_file"])
        return header, rows

    # The storage boundary changes. All Iceberg parsing, sequence, type, delete
    # target and artifact validation is still performed by the original freezer.
    freezer.local_uri = objects.resolve
    freezer.avro = checked_avro
    return freezer


def freeze(args, query, objects, repo):
    scope = objects.scope
    scope.metadata(args.metadata)
    freezer = adapted_freezer(repo / "scripts", objects)
    freezer.query_shape(query)
    path = objects.resolve(args.metadata)
    raw = read(path, 16 << 20)
    check(args.metadata_sha256 in (None, digest(raw)), "S3 metadata pin mismatch")
    table = decode(raw)
    check(table["table-uuid"] == args.table_uuid and table["location"] in (scope.root, scope.root + "/"),
          "stored table differs from approved UUID or root")
    for snap in table["snapshots"]:
        scope.relative(snap["manifest-list"])
    for field, name in (("metadata-log", "metadata-file"), ("statistics", "statistics-path"),
                        ("partition-statistics", "statistics-path")):
        for row in table.get(field, []):
            scope.relative(row[name])
    head = table["current-snapshot-id"]
    check(type(head) is int and 0 < head < 2**63 and
          sum(identical(x["snapshot-id"], head) for x in table["snapshots"]) == 1, "invalid table head")
    snapshot = check_snapshot(freezer.freeze(path, query))
    entries = [{k: v[k] for k in ("path", "size", "sha256")} for v in objects.receipt()]
    check(identical(entries, snapshot["inventory"]["artifacts"]) and
          snapshot["binding"]["metadataSha256"] == digest(raw), "S3 inventory does not match captured bytes")
    return snapshot, head
