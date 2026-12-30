"""Data-only envelopes shared by the offline runner, packer and optional Spark recorder."""

from contextlib import contextmanager
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import stat
from tempfile import TemporaryDirectory
from uuid import UUID

BATCH = "iceberg-batch-v1"
RESULT = "iceberg-result-v1"
PENDING = "iceberg-unavailable-v1"
SNAPSHOT = "iceberg-snapshot-v1"
EQUALITY = "iceberg-snapshot-v2"
MAX_DOCUMENT = 64 * 1024 * 1024
MAX_CHECK_BYTES = 2 * MAX_DOCUMENT
MAX_BATCH_BYTES = 256 * 1024 * 1024
MAX_CASES = 64
ROLES = ("baseline", "candidate")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def fields(obj, *names):
    require(type(obj) is dict and obj.keys() == set(names), "expected fields " + ", ".join(names))
    return obj


def identical(left, right):
    # bool and int compare equal in Python. Their JSON scalar types must survive.
    return canonical(left) == canonical(right)


def _object(pairs):
    obj = dict(pairs)
    require(len(obj) == len(pairs), "duplicate JSON member")
    return obj


def _reject(_):
    raise ValueError("expected integer, boolean, null or string")


def decode(data):
    obj = json.loads(data.decode("utf-8"), object_pairs_hook=_object,
                     parse_constant=_reject, parse_float=_reject)
    require(type(obj) is dict, "expected a JSON object")
    canonical(obj)  # Reject unpaired Unicode surrogates even in descriptive fields.
    return obj


def canonical(obj):
    return json.dumps(obj, sort_keys=True, ensure_ascii=False, separators=(",", ":"),
                      allow_nan=False).encode("utf-8")


def digest(data):
    return sha256(data).hexdigest()


def rows_digest(rows):
    return digest(b"[" + b",".join(sorted(canonical(r) for r in rows)) + b"]")


def read(path, limit=MAX_DOCUMENT):
    flags = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK
    with os.fdopen(os.open(path, flags), "rb") as f:
        info = os.fstat(f.fileno())
        require(stat.S_ISREG(info.st_mode), f"expected ordinary data file {path.name}")
        require(0 <= info.st_size <= limit, f"file too large {path.name}")
        data = f.read(info.st_size + 1)
        end = os.fstat(f.fileno())
        require(len(data) == info.st_size and info.st_mtime_ns == end.st_mtime_ns
                and info.st_ctime_ns == end.st_ctime_ns, f"file changed while reading {path.name}")
        return data


def write(path, obj, *, limit=None):
    data = (json.dumps(obj, sort_keys=True, ensure_ascii=False, allow_nan=False, indent=2) + "\n").encode()
    if limit is not None and len(data) > limit:
        data = canonical(obj) + b"\n"
        require(len(data) <= limit, f"file too large {path.name}")
    with os.fdopen(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "wb") as out:
        out.write(data)
    return len(data)


@contextmanager
def new_directory(out, source=None):
    dest = out.parent.resolve(strict=True) / out.name
    require(out.name not in ("", ".", "..") and not os.path.lexists(dest), "use a new output directory")
    if source is not None:
        require(not dest.is_relative_to(source.resolve()), "output must be outside the input tree")
    with TemporaryDirectory(dir=dest.parent) as scratch:
        stage = Path(scratch) / "ready"
        stage.mkdir(mode=0o700)
        yield stage
        require(not os.path.lexists(dest), "output directory appeared during processing")
        stage.rename(dest)


def check_binding(binding):
    fields(binding, "tableUuid", "snapshotId", "metadataSha256", "querySha256", "inventorySha256")
    table, sid = binding["tableUuid"], binding["snapshotId"]
    require(type(table) is str and str(UUID(table)) == table, "expected canonical table UUID")
    require(type(sid) is int and 0 < sid < 2**63, "invalid snapshot ID")
    for key in ("metadataSha256", "querySha256", "inventorySha256"):
        value = binding[key]
        require(type(value) is str and re.fullmatch("[0-9a-f]{64}", value), f"invalid {key}")
    return binding


def check_snapshot(snapshot):
    fields(snapshot, "format", "binding", "inventory", "query")
    require(snapshot["format"] in (SNAPSHOT, EQUALITY), "unsupported snapshot format")
    binding = check_binding(snapshot["binding"])
    q = fields(snapshot["query"], "snapshotId", "columns", "predicates")
    require(identical(q["snapshotId"], binding["snapshotId"]), "query snapshot mismatch")
    require(digest(canonical(q)) == binding["querySha256"], "query digest mismatch")
    require(type(snapshot["inventory"]) is dict and
            digest(canonical(snapshot["inventory"])) == binding["inventorySha256"], "inventory digest mismatch")
    inventory = snapshot["inventory"]
    if snapshot["format"] == EQUALITY:
        require(type(inventory.get("equalityDeletes")) is list and inventory["equalityDeletes"],
                "missing equality delete inventory")
    else:
        require("equalityDeletes" not in inventory, "unexpected equality delete inventory")
    cols = q["columns"]
    require(type(cols) is list and cols and all(type(x) is str and x for x in cols)
            and len(cols) == len(set(cols)), "invalid projection")
    require(type(q["predicates"]) is list, "expected predicates")
    for pred in q["predicates"]:
        fields(pred, "column", "op", "value")
        require(type(pred["column"]) is str and pred["column"], "invalid predicate column")
        op, v = pred["op"], pred["value"]
        require(op in ("eq", "lt", "le", "gt", "ge", "isNull", "notNull"), "unsupported comparison")
        require((v is None if op in ("isNull", "notNull") else type(v) in (str, bool, int)),
                "invalid predicate value")
    return snapshot


def label(obj):
    answer = {}
    for field in ("engine", "version"):
        value = obj[field]
        require(type(value) is str and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.+ /:()-]{0,127}", value)
                and value == value.strip(),
                f"invalid {field}")
        answer[field] = value
    return answer


def check_result(obj, snapshot, pending=False):
    if pending:
        fields(obj, "format", "binding", "engine", "version", "reason")
        require(obj["format"] == PENDING and obj["reason"] in (
            "not-exported", "vectorized-boolean-rle", "equality-deletes-unsupported"),
                "unsupported unavailability notice")
    else:
        fields(obj, "format", "binding", "engine", "version", "columns", "rows")
        require(obj["format"] == RESULT, "unsupported reader result format")
        cols = snapshot["query"]["columns"]
        require(identical(obj["columns"], cols), "projection or column order mismatch")
        require(type(obj["rows"]) is list, "expected rows")
        for row in obj["rows"]:
            require(type(row) is list and len(row) == len(cols)
                    and all(x is None or type(x) in (int, bool, str) for x in row), "invalid result row")
    given = check_binding(obj["binding"])
    changed = [k for k, v in snapshot["binding"].items() if not identical(given[k], v)]
    require(not changed, "result binding mismatch in " + ", ".join(sorted(changed)))
    label(obj)
    return obj


def check_batch(batch):
    fields(batch, "format", "checks")
    checks = batch["checks"]
    require(batch["format"] == BATCH and type(checks) is list and 1 <= len(checks) <= MAX_CASES,
            f"expected {BATCH} with 1..{MAX_CASES} checks")
    seen = set()
    for case in checks:
        fields(case, "id", "binding", *ROLES)
        name = case["id"]
        require(type(name) is str and re.fullmatch("[a-z][a-z0-9_-]{0,63}", name), "invalid check ID")
        require(name not in seen, "repeated check ID")
        seen.add(name)
        check_binding(case["binding"])
        for role in ROLES:
            label(fields(case[role], "engine", "version"))
    return checks
