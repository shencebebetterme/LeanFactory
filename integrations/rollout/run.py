"""Check one release plan, TP recording and physical cache audit in Lean."""
from __future__ import annotations

import argparse
import os
from pathlib import Path
import re
import stat
import subprocess
import sys
from tempfile import TemporaryDirectory

from .policy import assess, check_plan, decode, digest, encode, identity, plan_literal, require

HERE = Path(__file__).resolve().parent
HUB = HERE.parents[1]
FILES = ("release.json", "weights.json", "cache.json", "audit.json")
LIMIT = 4 * 1024 * 1024
CODES = {"accepted": 0, "refuted": 1, "pending": 3}
PROOF = "RolloutAcceptance"


def _directory(path):
    require(not any(parent.is_symlink() for parent in (path, *path.parents)), "symlink in directory path")
    return path.resolve(strict=True)


def snapshot(folder):
    """Read only bounded regular files directly under the input directory."""
    data = {}
    fd = os.open(folder, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        names = set(os.listdir(fd))
        require(names.issubset(FILES), "input contains unknown files or subdirectories")
        require("release.json" in names, "missing release.json")
        for name in sorted(names):
            meta = os.stat(name, dir_fd=fd, follow_symlinks=False)
            require(stat.S_ISREG(meta.st_mode) and meta.st_size <= LIMIT, "expected bounded regular input files")
            item = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=fd)
            with os.fdopen(item, "rb") as handle:
                observed = os.fstat(item)
                require(stat.S_ISREG(observed.st_mode) and os.path.samestat(meta, observed), "input changed")
                raw = handle.read(LIMIT + 1)
                require(len(raw) == meta.st_size, "input size changed")
                data[name] = raw
    finally:
        os.close(fd)
    return data


def command(cwd, argv, *, statuses=(0,), timeout=240, lean_paths=()):
    env = {k: v for k, v in os.environ.items() if k not in
           ("LEAN_PATH", "LEAN_SRC_PATH", "PYTHONPATH", "PYTHONHOME", "ELAN_TOOLCHAIN")}
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    env.setdefault("LEAN_NUM_THREADS", "4")
    if lean_paths:
        require(all(os.pathsep not in str(p) for p in lean_paths), "path contains a search path separator")
        env["LEAN_PATH"] = os.pathsep.join(map(str, lean_paths))
    result = subprocess.run(argv, cwd=cwd, env=env, stdin=subprocess.DEVNULL,
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=timeout)
    if result.returncode not in statuses:
        note = (result.stderr or result.stdout).decode("utf-8", "replace")[-1600:]
        raise ValueError(f"{Path(argv[0]).name} failed with exit {result.returncode}: {note}")
    return result


def projects(root):
    dirs = [root / "lean-weight-sync", root / "lean-kv-cache"]
    pin = (HUB / "lean-toolchain").read_bytes().strip()
    for path in dirs:
        require(path.is_dir() and not path.is_symlink() and (path / "lean-toolchain").read_bytes().strip() == pin,
                "expected both trusted sibling projects with the hub Lean toolchain")
    return dirs


def _local(project, script, inputs, cert):
    proc = command(project, [sys.executable, "-BS", "scripts/" + script, *inputs, "--write", cert],
                   statuses=(0, 1))
    report = decode(proc.stdout)
    require(report.get("verified") is True and report.get("accepted") is (proc.returncode == 0),
            "local checker returned no verified decision")
    require(cert.is_file() and not cert.is_symlink() and cert.stat().st_size <= 16 * 1024 * 1024,
            "missing local certificate")
    return report, cert.read_bytes()


def _embed(name, library, source):
    """The only Lean bodies come from fresh, trusted child runs in the private directory."""
    lines = source.decode("utf-8").splitlines()
    require([line for line in lines if line.startswith("import ")] == ["import " + library],
            "unexpected imports in local certificate")
    return "\n".join([f"namespace {name}", *(line for line in lines if not line.startswith("import ")),
                      f"end {name}", ""])


CLAIM = """
namespace Window
open RolloutGate
set_option maxRecDepth 65536
set_option maxHeartbeats 48000000

abbrev weights := Trainer.Replay.sample
abbrev cache := Consumer.Replay.sample
abbrev observations := Consumer.Replay.audit
def Publish : Prop := Ready order weights cache ∧ KVCache.Isolated cache observations
"""

ACCEPT = """
theorem publish : Publish :=
  ⟨⟨localWeights, localCache.1, by decide +kernel⟩, localCache⟩

theorem delivered :
    weights.frames.map (resident weights.shape) = order.approved ∧
    consumed cache = weights.frames.map (resident weights.shape) ∧
    cache.frames.map call = order.requests :=
  publish.1.chain

theorem everyForward {pre post : List KVCache.Event} {f : KVCache.Frame}
    (cut : cache.events = pre ++ .run f :: post) : Backed weights f :=
  publish.1.forward cut

theorem everyDispatch {i : Nat} {entry : KVCache.Entry} {u : KVCache.Launch}
    (found : observations.steps[i]? = some entry) (run : entry.op = .run u) :
    ∃ f, cache.events[i]? = some (.run f) ∧ f.launch = u ∧ Backed weights f ∧
      entry.io.ticket = f.view.table ∧ entry.io.lanes = cache.layout.lanes f.launch :=
  publish.1.launch publish.2 found run

theorem sharedLease :
    ∃ warm cold rest b, cache.frames.reverse = warm :: cold :: rest ∧
      cold.past = 0 ∧ cache.layout.page ≤ warm.past ∧ cold.view.request ≠ warm.view.request ∧
      warm.view.table.head? = some b ∧
      (⟨b, warm.view.slice cache.layout 0 warm.past⟩ : KVCache.Page) ∈ cold.written cache.layout :=
  publish.1.shared
"""

PENDING = """
theorem prefixAligned : Aligned order weights cache := by decide +kernel
theorem missing : ¬ Complete order weights cache := by decide +kernel
theorem withheld : ¬ Publish := fun h => missing h.1.linked.2.1
"""

MISMATCH = """
theorem bothLocal : WeightSync.Valid weights ∧ KVCache.Isolated cache observations :=
  ⟨localWeights, localCache⟩
theorem conflict : ¬ Contract order weights cache := by decide +kernel
theorem refuted : ¬ Publish := fun h => conflict h.1.linked
"""


def _locator(finding, plan):
    """Identify the differing call field or exact TP word in the two recordings."""
    if finding["kind"] == "request":
        i = finding["index"]
        field = {"request": "request", "adapter": "adapter", "tokens": "tokens",
                 "version": "version", "past": "past"}[finding["field"]]
        return f"""
theorem divergentRequest :
    (order.requests[{i}]?).map Request.{field} ≠
    (cache.frames[{i}]?).map (fun f => (call f).{field}) := by decide +kernel
"""
    if "projection" not in finding or finding["kind"] not in ("trainer", "installation"):
        return ""
    i, j = finding["index"], finding["row"] * plan["cols"] + finding["col"]
    rank, local, col = finding["rank"], finding["fusedRow"], finding["col"]
    part = {"gate": "gate", "up": "up"}[finding["projection"]]
    other = "order.approved" if finding["kind"] == "trainer" else "cache.releases"
    a, b = finding["expected"], finding["observed"]
    physical, peer = (b, a) if finding["kind"] == "trainer" else (a, b)
    version = finding["version"]
    logical = finding["row"]
    half = "0" if part == "gate" else "weights.shape.blockRows"
    return f"""
def handoff : Option (List Nat) := do
  let frame ← weights.frames[{i}]?
  let worker ← frame.workers[{rank}]?
  let release ← {other}[{i}]?
  return [frame.version, worker.ack, release.version, worker.rank,
          {half} + {logical} % weights.shape.blockRows,
          {logical} / weights.shape.blockRows, {logical} * weights.shape.width + {col}]

theorem coordinate :
    handoff = some [{version}, {version}, {version}, {rank}, {local}, {rank}, {j}] :=
  by decide +kernel

def atRank : Option Nat := do
  let frame ← weights.frames[{i}]?
  let worker ← frame.workers[{rank}]?
  let row ← worker.fused[{local}]?
  row[{col}]?

def atPeer : Option Nat := do
  let release ← {other}[{i}]?
  release.{part}[{j}]?

theorem divergentWord : atRank = some {physical} ∧ atPeer = some {peer} ∧ atRank ≠ atPeer :=
  by decide +kernel
"""


def _canary(witness):
    return f"""
def endpoints : Option (List Nat) := do
  let warm ← cache.frames.reverse[0]?
  let cold ← cache.frames.reverse[1]?
  let lease ← warm.view.table.head?
  return [cold.view.request, warm.view.request, warm.view.version, warm.view.adapter,
          lease.block, lease.born, cache.layout.page]

theorem observedLease : endpoints =
    some [{witness['writer']}, {witness['reader']}, {witness['version']}, {witness['adapter']},
          {witness['block']}, {witness['born']}, {witness['tokens']}] := by decide +kernel
"""


def certificate(plan, hashes, local, status, details):
    (weights, wt), (cache, ct) = local
    program = [(HERE / "Handoff.lean").read_text(encoding="utf-8")]
    program += [f"-- sha256 {name} {hashes[name]}" for name in FILES]
    program += [_embed("Trainer", "WeightSync", wt), _embed("Consumer", "KVCache", ct)]
    plan_decl = "def order : Plan := " + plan_literal(plan)
    program.append(CLAIM.replace("def Publish", plan_decl + "\n\ndef Publish"))
    if weights["accepted"]:
        program.append("theorem localWeights : WeightSync.Valid weights := Trainer.Replay.result")
    else:
        program.append("theorem localWeights : ¬ WeightSync.Valid weights := Trainer.Replay.refuted")
    if cache["accepted"]:
        program.append("theorem localCache : KVCache.Isolated cache observations := Consumer.Replay.good")
    else:
        program.append("theorem localCache : ¬ KVCache.Isolated cache observations := Consumer.Replay.bad")
    if not weights["accepted"]:
        program.append("theorem refuted : ¬ Publish := fun h => localWeights h.1.trainer")
    elif not cache["accepted"]:
        program.append("theorem refuted : ¬ Publish := fun h => localCache h.2")
    elif status == "refuted":
        program.extend([MISMATCH, _locator(details["finding"], plan)])
    elif status == "accepted":
        program.extend([ACCEPT, _canary(details["canary"])])
    else:
        program.append(PENDING)
    program.append("end Window\n")
    return "\n".join(program).encode()


def kernel(work, dirs, source):
    paths = [work, *(p / ".lake/build/lib/lean" for p in dirs)]
    lean = ["lean", "--trust=0", "-s64000", "-DwarningAsError=true", f"--root={work}"]
    path = work / (PROOF + ".lean")
    path.write_bytes(source)
    command(HUB, [*lean, "-o", path.with_suffix(".olean"), path], lean_paths=paths)
    audit = (HUB / "factory/audit.lean.in").read_text(encoding="utf-8")
    audit = audit.replace("-- IMPORTS", "import " + PROOF).replace("-- MODULES", "`" + PROOF)
    check = work / "Check.lean"
    check.write_text(audit, encoding="utf-8")
    proc = command(HUB, [*lean, check], lean_paths=paths)
    count = re.findall(rb"^LEANFACTORY_AUDIT 1 (\d+)$", proc.stdout, re.M)
    require(len(count) == 1 and int(count[0]) > 0, "incomplete theorem audit")
    command(HUB, ["leanchecker", PROOF], lean_paths=paths)
    return dict(theorems=int(count[0]), leanchecker=True, proofSHA256=digest(source))


def decide(work, dirs, data, docs, hashes):
    for name, raw in data.items():
        (work / name).write_bytes(raw)
    for path in dirs:
        command(path, ["lake", "build"])
    w = _local(dirs[0], "verify.py", [work / "weights.json"], work / "Training.lean")
    k = _local(dirs[1], "verify_external.py", [work / "cache.json", work / "audit.json"],
               work / "Inference.lean")
    require(w[1].startswith(f"-- input-sha256 {hashes['weights.json']}\n".encode()) and
            k[1].startswith((f"-- input-sha256 {hashes['cache.json']}\n"
                             f"-- audit-sha256 {hashes['audit.json']}\n").encode()),
            "the local evidence changed during verification")
    good_w, good_k = w[0]["accepted"], k[0]["accepted"]
    if good_w and good_k:
        status, details = assess(docs["release.json"], docs["weights.json"], docs["cache.json"])
    else:
        status = "refuted"
        details = dict(finding=dict(kind="local_weights" if not good_w else "local_cache"))
    details["local"] = dict(weights=good_w, cache=good_k)
    details["measurements"] = {key: k[0]["cache"][key] for key in
                               ("frames", "reads", "writes", "reused", "logits", "logitChanges", "greedyChanges")}
    if not good_w:
        details["weightFailure"] = w[0].get("first")
    if not good_k:
        details["cacheFailure"] = dict(linked=k[0]["linked"], physical=k[0]["physical"],
                                       trace={key: k[0]["cache"][key] for key in ("firstBad", "reason", "detail")})
    proof = certificate(docs["release.json"], hashes, (w, k), status, details)
    details["kernel"] = kernel(work, dirs, proof)
    return status, details, proof


def run(folder, out, root):
    folder = _directory(folder)
    require(not os.path.lexists(out), "output must be a new directory")
    parent = _directory(out.parent)
    require(not parent.is_relative_to(folder), "output must be outside the input directory")
    data = snapshot(folder)
    docs = {name: decode(raw) for name, raw in data.items()}
    hashes = {name: digest(raw) for name, raw in data.items()}
    plan = docs["release.json"]
    check_plan(plan)
    if "weights.json" in docs:
        require(docs["weights.json"].get("format") == "weight-sync-v1", "expected weight-sync-v1")
    if "cache.json" in docs:
        require(docs["cache.json"].get("schema") == "hf-paged-v2", "expected hf-paged-v2")
    if "audit.json" in docs:
        require(docs["audit.json"].get("schema") == "hf-pool-v1", "expected hf-pool-v1")
    missing = [name for name in FILES if name not in docs]
    if missing:
        status, details, proof = "pending", dict(finding=dict(kind="missing_files", files=missing)), None
        summary = "Waiting for the complete recording set. No release was authorized."
    else:
        dirs = projects(root.resolve(strict=True))
        with TemporaryDirectory(prefix="lf-rollout-") as tmp:
            status, details, proof = decide(Path(tmp).resolve(), dirs, data, docs, hashes)
        if status == "accepted":
            summary = "All approved versions reached the intended calls and the warm request reused the cold page."
        elif status == "pending":
            summary = "The verified observations form a prefix. The requested window is still incomplete."
        elif all(details["local"].values()):
            summary = "Both local checks passed, but the release handoff failed."
        else:
            summary = "A local recording violates the weight or cache contract."
    details.update(model=plan["model"], layer=plan["layer"], inputs=hashes)
    result = dict(schema=1, direction="rollout", status=status, summary=summary,
                  proofs=[PROOF + ".lean"] if proof is not None else [], details=details)
    if status == "accepted":
        result["releases"] = [identity(plan, x) for x in docs["cache.json"]["releases"]]
    out.mkdir(mode=0o700)
    if proof is not None:
        with (out / (PROOF + ".lean")).open("xb") as handle:
            handle.write(proof)
    payload = encode(result)
    with (out / "result.json").open("xb") as handle:
        handle.write(payload)
    sys.stdout.buffer.write(payload)
    return CODES[status]


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--root", type=Path, required=True, help="trusted workspace containing both Lean projects")
    args = parser.parse_args()
    try:
        return run(args.input, args.out, args.root)
    except (OSError, ValueError, KeyError, TypeError, RecursionError, subprocess.TimeoutExpired) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    sys.exit(main())
