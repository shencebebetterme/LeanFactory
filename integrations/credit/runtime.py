"""Bounded data-only input and local proof replay. No submitted code or plugins."""

from __future__ import annotations

from hashlib import sha256
import json
import os
from pathlib import Path
import re
import stat
import subprocess

HERE = Path(__file__).resolve().parent
HUB = HERE.parents[1]
BRIDGE = ("deployment.json", "source.json", "destination.json", "journal.json")
MERCHANT = ("policy.json", "journal.csv", "balances.csv")
IRIS = ("registration.json", "orders.json")
PROOF = "CreditRelease"
CODES = {"accepted": 0, "refuted": 1, "pending": 3}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def digest(raw):
    return sha256(raw).hexdigest()


def encode(data):
    return (json.dumps(data, indent=2, sort_keys=True, ensure_ascii=True, allow_nan=False) + "\n").encode()


def _object(pairs):
    data = dict(pairs)
    require(len(data) == len(pairs), "duplicate JSON key")
    return data


def _invalid_number(_):
    raise ValueError("JSON numbers must be integers")


def decode(raw):
    return json.loads(raw.decode("utf-8"), object_pairs_hook=_object, parse_float=_invalid_number,
                      parse_constant=_invalid_number)


def directory(path):
    require(not any(p.is_symlink() for p in (path, *path.parents)), "symlink in directory path")
    path = path.resolve(strict=True)
    require(path.is_dir(), "expected a directory")
    return path


def locations(folder, out):
    source = directory(folder)
    require(not out.is_symlink() and not out.exists(), "choose a new output directory")
    target = directory(out.parent) / out.name
    require(source not in target.parents and source != target, "output must be outside the input")
    return source, target


def _file(fd, name, limit):
    meta = os.stat(name, dir_fd=fd, follow_symlinks=False)
    require(stat.S_ISREG(meta.st_mode) and meta.st_size <= limit, "expected a bounded regular file")
    raw_fd = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=fd)
    with os.fdopen(raw_fd, "rb") as f:
        current = os.fstat(raw_fd)
        require(stat.S_ISREG(current.st_mode) and os.path.samestat(current, meta), "input replaced")
        raw = f.read(limit + 1)
        final = os.fstat(raw_fd)
        require(len(raw) == meta.st_size and meta.st_mtime_ns == final.st_mtime_ns,
                "input changed while reading")
    if name.endswith(".json"):
        decode(raw)
    return raw


def _iris(root, flags, data):
    feed = os.open("iris", flags, dir_fd=root)
    try:
        require(set(os.listdir(feed)) == {*IRIS, "responses"}, "unexpected Iris archive structure")
        for name in IRIS:
            data["iris/" + name] = _file(feed, name, 4 << 20)
        responses = os.open("responses", flags, dir_fd=feed)
        try:
            names = os.listdir(responses)
            require("manifest.json" in names and len(names) <= 65, "invalid Iris response inventory")
            budget = 4 << 20
            for name in sorted(names):
                require(re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,95}\.json", name),
                        "invalid Iris response name")
                raw = _file(responses, name, budget)
                budget -= len(raw)
                data["iris/responses/" + name] = raw
        finally:
            os.close(responses)
    finally:
        os.close(feed)


def snapshot(source):
    """Read a fixed set of data files relative to already-open directories."""
    data = {}
    flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
    root = os.open(source, flags)
    try:
        directories = set(os.listdir(root))
        require(directories in ({"bridge", "merchant"}, {"bridge", "merchant", "iris"}),
                "expected bridge/, merchant/ and optional iris/ directories")
        if "iris" in directories:
            _iris(root, flags, data)
        for sub, files in (("bridge", BRIDGE), ("merchant", MERCHANT)):
            fd = os.open(sub, flags, dir_fd=root)
            try:
                names = set(os.listdir(fd))
                extras = {"views.json"} if sub == "merchant" else set()
                require(set(files) <= names <= set(files) | extras,
                        f"expected {', '.join(files)} in {sub}/" +
                        (" and optionally views.json" if extras else ""))
                for name in sorted(names):
                    limit = (32 if name == "views.json" else 4) << 20
                    data[sub + "/" + name] = _file(fd, name, limit)
            finally:
                os.close(fd)
    finally:
        os.close(root)
    policy = decode(data["merchant/policy.json"])
    require(type(policy) is dict and policy.get("kind") == "mint", "expected a merchant mint policy")
    return data


def materialize(work, data):
    """Both child runs consume private copies of the same bounded input bytes."""
    for sub in ("bridge", "merchant"):
        (work / sub).mkdir()
    if "iris/registration.json" in data:
        (work / "iris/responses").mkdir(parents=True)
    copies = dict(data)
    copies.setdefault("merchant/views.json", data["bridge/destination.json"])
    for name, raw in copies.items():
        with (work / name).open("xb") as dst:
            dst.write(raw)


def command(cwd, argv, *, codes=(0,), paths=(), timeout=300):
    env = {k: v for k, v in os.environ.items() if k not in
           ("LEAN_PATH", "LEAN_SRC_PATH", "PYTHONPATH", "PYTHONHOME", "ELAN_TOOLCHAIN")}
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    env.setdefault("LEAN_NUM_THREADS", "4")
    if paths:
        require(all(os.pathsep not in str(p) for p in paths), "unexpected path separator")
        env["LEAN_PATH"] = os.pathsep.join(map(str, paths))
    proc = subprocess.run(list(map(str, argv)), cwd=cwd, stdin=subprocess.DEVNULL,
                          capture_output=True, timeout=timeout, env=env)
    if proc.returncode not in codes:
        message = (proc.stderr or proc.stdout).decode("utf-8", "replace")[-1800:]
        raise ValueError(f"{Path(argv[0]).name} returned {proc.returncode}: {message}")
    return proc


def projects(root):
    workspace = directory(root)
    expected = (HUB / "lean-toolchain").read_bytes().strip()
    repos = [directory(workspace / name) for name in ("lean-cctp", "lean-stablecoin-ledger")]
    for path in repos:
        require((path / "lean-toolchain").read_bytes().strip() == expected, "different Lean toolchain")
    return repos


def lean(work, repos, name, source, *, compile_module=False):
    paths = [work, *(p / ".lake/build/lib/lean" for p in repos)]
    check = ["lean", "--trust=0", "-s64000", "-DwarningAsError=true", f"--root={work}"]
    src = work / (name + ".lean")
    with src.open("xb") as f:
        f.write(source)
    if compile_module:
        check.extend(["-o", src.with_suffix(".olean")])
    return command(HUB, [*check, src], paths=paths).stdout


def kernel(work, repos, source):
    """Compile the fused proof, inspect all theorem dependencies and replay its module."""
    lean(work, repos, PROOF, source, compile_module=True)
    audit = (HUB / "factory/audit.lean.in").read_text(encoding="utf-8")
    audit = audit.replace("-- IMPORTS", "import " + PROOF).replace("-- MODULES", "`" + PROOF)
    output = lean(work, repos, "AuditCredit", audit.encode())
    count = re.findall(rb"^LEANFACTORY_AUDIT 1 ([0-9]+)$", output, re.M)
    require(len(count) == 1 and int(count[0]) > 0, "incomplete theorem audit")
    command(HUB, ["leanchecker", PROOF], paths=[work, *(p / ".lake/build/lib/lean" for p in repos)])
    return dict(theorems=int(count[0]), leanchecker=True, proofSHA256=digest(source))


def publish(out, status, details, summary, proof=None, credits=None):
    require(status in CODES and (status == "pending" or proof), "incomplete decision")
    result = dict(schema=1, direction="credit", status=status, summary=summary,
                  proofs=[PROOF + ".lean"] if proof else [], details=details)
    if status == "accepted":
        require(credits, "no credits available")
        result["credits"] = credits
    payload = encode(result)
    out.mkdir(mode=0o700)
    if proof:
        with (out / (PROOF + ".lean")).open("xb") as f:
            f.write(proof)
    with (out / "result.json").open("xb") as f:
        f.write(payload)
    return CODES[status], payload
