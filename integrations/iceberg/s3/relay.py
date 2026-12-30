"""Expose only verified, allowlisted S3 object reads to native engine clients."""

from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, HTTPServer
import os
from pathlib import Path
import re
from secrets import compare_digest, token_hex
import subprocess
from tempfile import TemporaryDirectory
from threading import Thread

from ..formats import PENDING, RESULT, canonical, check_result, decode
from .store import StorageError, check

MAX_CALLS = 4096
MAX_READ = 1 << 30


def section(value, size):
    match = re.fullmatch(r"bytes=([0-9]{0,12})-([0-9]{0,12})", value)
    check(match and any(match.groups()), "invalid S3 range")
    a, b = match.groups()
    start = int(a) if a else max(0, size - int(b))
    stop = min(int(b) + 1, size) if a and b else size
    check(0 <= start < stop <= size, "unavailable S3 range")
    return start, stop


class Boundary:
    def __init__(self, objects):
        self.objects = objects
        self.paths = {objects.scope.target(name): name for name in objects.pins}
        self.token = token_hex(32)
        self.fetched = set()
        self.failure = None
        self.calls = self.bytes = 0

    def serve(self, request, head):
        path, _, query = request.path.partition("?")
        # Only a literal equals sign or the SDK's URI encoding of that character is needed.
        relative = self.paths.get(path.replace("%3D", "=").replace("%3d", "="))
        check(relative and query in ("", "x-id=HeadObject" if head else "x-id=GetObject"),
              "unapproved S3 object or operation")
        identity, _ = self.objects.pins[relative]
        self.calls += 1
        self.bytes += 0 if head else identity.size
        check(self.calls <= MAX_CALLS and self.bytes <= MAX_READ, "engine S3 read budget exceeded")
        ranges = request.headers.get_all("Range", [])
        check(len(ranges) <= 1 and not (head and ranges), "unsupported S3 range request")
        lo, hi = section(ranges[0], identity.size) if ranges else (0, identity.size)
        if head:
            self.objects.fetch(relative, head=True)
        else:
            # Re-read the complete upstream object even for a short range requested by the engine.
            body = self.objects.fetch(relative)
            self.fetched.add(relative)
        request.send_response(206 if ranges else 200)
        request.send_header("Content-Length", str(hi - lo))
        request.send_header("ETag", identity.etag)
        request.send_header("Last-Modified", identity.modified)
        request.send_header("Accept-Ranges", "bytes")
        request.send_header("Content-Type", "application/octet-stream")
        if ranges:
            request.send_header("Content-Range", f"bytes {lo}-{hi-1}/{identity.size}")
        request.end_headers()
        if not head:
            request.wfile.write(body[lo:hi])


class Handler(BaseHTTPRequestHandler):
    timeout = 25

    def do_HEAD(self):
        self.read_object(True)

    def do_GET(self):
        self.read_object(False)

    def read_object(self, head):
        boundary = self.server.boundary
        tokens = self.headers.get_all("x-amz-security-token", [])
        if (len(tokens) != 1 or not compare_digest(tokens[0].encode(), boundary.token.encode())
                or self.headers.get("Host") != f"127.0.0.1:{self.server.server_port}"):
            self.send_error(403)
            return
        try:
            check(boundary.failure is None, "aborted S3 relay")
            boundary.serve(self, head)
        except Exception as exc:
            if boundary.failure is None:
                boundary.failure = exc if isinstance(exc, StorageError) else StorageError("S3 relay failure")
            self.send_error(403)

    def log_message(self, *args):
        pass


class Server(HTTPServer):
    request_queue_size = 64

    def handle_error(self, *args):
        self.boundary.failure = StorageError("S3 relay connection failed")


@contextmanager
def gateway(objects):
    boundary = Boundary(objects)
    with Server(("127.0.0.1", 0), Handler) as server:
        server.boundary = boundary
        worker = Thread(target=server.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True)
        worker.start()
        try:
            yield server.server_port, boundary
        finally:
            server.shutdown()
            worker.join()


def native(repo, snapshot, engine, legacy, root, port, token):
    """Start an isolated reader with only a loopback endpoint and one transient session."""
    runtime = repo / (".venv/legacy/bin/python" if legacy else ".venv/bin/python")
    inv = snapshot["inventory"]
    with TemporaryDirectory() as home:
        payload = dict(engine=engine, port=port, token=token, root=root,
                       metadata=root + "/" + inv["metadata"],
                       uuid=snapshot["binding"]["tableUuid"], query=snapshot["query"],
                       types={c["name"]: c["type"] for c in inv["columns"]},
                       equality=bool(inv.get("equalityDeletes")))
        env = dict(HOME=home, TMPDIR=home, PATH=os.environ["PATH"], AWS_EC2_METADATA_DISABLED="true",
                   OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1")
        return subprocess.run([runtime, "-I", Path(__file__).resolve().with_name("reader.py")],
                              cwd=repo, env=env, input=canonical(payload), capture_output=True, timeout=450)


def exported(job, snapshot, engine, fetched):
    inv = snapshot["inventory"]
    check(job.returncode == 0, "native S3 reader failed")
    observed = decode(job.stdout)
    pending = "reason" in observed
    check(observed["engine"] == engine and inv["metadata"] in fetched, "missing engine metadata GET")
    if not pending:
        check(inv["manifestList"] in fetched, "missing engine manifest-list GET")
        observed["rows"].sort(key=canonical)
        observed["columns"] = snapshot["query"]["columns"]
    data = dict(**observed, format=PENDING if pending else RESULT, binding=snapshot["binding"])
    return check_result(data, snapshot, pending=pending), sorted(fetched)


def observe(repo, objects, snapshot, engine, legacy=False):
    with gateway(objects) as (port, boundary):
        job = native(repo, snapshot, engine, legacy, objects.scope.root, port, boundary.token)
    if boundary.failure is not None:
        raise boundary.failure
    return exported(job, snapshot, engine, boundary.fetched)
