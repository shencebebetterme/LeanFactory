"""Closed Lean literals for the typed vLLM schedule and regenerated weight proof."""
from __future__ import annotations

from pathlib import Path
import subprocess
import sys

from factory.acceptance.proof import replay
from factory.acceptance.protocol import digest, natural, numeral, require, sha
from factory.projects import TOOLCHAIN, Failure, command, parse_json
from .policy import ARRAYS, SLOT, plan, validate

BASE = Path(__file__).resolve().parent


def delivery(root, folder, private):
    repo = root / "lean-weight-sync"
    require(not repo.is_symlink() and (repo / "lean-toolchain").read_text().strip() == TOOLCHAIN,
            "use the trusted sibling lean-weight-sync checkout")
    command(repo, "lake", "build")
    manifest, output = folder / "weights/release.json", private / "issued"
    proc = subprocess.run([sys.executable, "-EBS", "scripts/accept.py", manifest, "--write", output],
                          cwd=repo, stdin=subprocess.DEVNULL, capture_output=True, timeout=1500)
    if proc.returncode not in (0, 1):
        raise Failure("invalid weight evidence: " + proc.stderr[-1200:].decode(errors="replace"))
    report = parse_json(proc.stdout, repo.name)
    body = (output / "Release.lean").read_bytes()
    sig = sha(manifest.read_bytes())
    require(report["verified"] is True and report["accepted"] is (proc.returncode == 0) and
            report["probeAccepted"] is None and report["memoryAccepted"] is report["accepted"] and
            report["manifestSha256"] == sig and body.startswith(f"-- manifest-sha256 {sig}\n".encode()) and
            report["artifacts"]["Release.lean"] == sha(body), "weight certificate mismatch")
    return report, body


def record(*fields):
    return "⟨" + ", ".join(map(str, fields)) + "⟩"


def rows(items, render):
    return "[" + ",\n  ".join(map(render, items)) + "]"


def hashed(hexadecimal):
    return "0x" + digest(hexadecimal)


def opt(v, render):
    return "none" if v is None else "some " + str(render(v))


def profile(doc):
    return record(numeral(doc["model"]), hashed(doc["manifestSHA256"]), doc["blockSize"], doc["numBlocks"])


def literal(c):
    return record(c["request"], c["tokens"], opt(c["salt"], numeral), rows(c["keys"], hashed),
                  str(c["reset"]).lower(), str(c["cleared"]).lower(), c["past"], c["scheduled"],
                  *(c[k] for k in ARRAYS), rows(c["removed"], hashed), rows(c["stored"], hashed),
                  c["storedTokens"], opt(c["parent"], hashed), rows(c["indexed"], lambda x: opt(x, hashed)))


def window(w):
    def shard(r):
        return record(r["rank"], r["layer"], hashed(r["gateSha256"]), hashed(r["upSha256"]))
    return record(w["version"], rows(w["shards"], shard), rows(w["calls"], literal))


POSITIVE = """
theorem accepted : Approved := ⟨Publication.bound, scheduler, hits, isolation, alignment⟩

theorem everyHit {pre post : List Step} {s : Step} {i b : Nat}
    (cut : audit.steps = pre ++ s :: post) (used : s.call.hit[i]? = some b) :
    ∃ e, s.hits[i]? = some e ∧ e.block = b ∧ Produced pre e ∧ s.call.reset = false ∧
      e.version = s.launch.version ∧ e.salt = s.call.salt ∧
      e.context = s.call.tokens.take ((i + 1) * s.bs) := accepted.hit cut used

theorem invalidated {pre mid post : List Step} {x y : Step}
    (cut : audit.steps = pre ++ x :: (mid ++ y :: post))
    (salt : x.call.salt = y.call.salt) (changed : x.launch.version ≠ y.launch.version) :
    ∃ s ∈ mid ++ [y], s.call.reset = true ∧ s.call.cleared = true :=
  accepted.invalidation cut salt changed

theorem allDeliveries {u : WeightSync.Release.Update} (hu : u ∈ deliveredWeights.updates) :
    ∃ w ∈ audit.windows, w.version = u.version ∧
      (w.calls.map Call.scheduled).sum = u.stop - u.start ∧
      w.shards = (delivered deliveredWeights u).shards ∧
      w.calls.head?.map Call.past = some 0 ∧ ∃ c ∈ w.calls, 0 < c.past :=
  accepted.publication hu

theorem eachWindow {w : Window} (hw : w ∈ audit.windows) :
    ∃ u ∈ deliveredWeights.updates, u.version = w.version ∧
      (delivered deliveredWeights u).shards = w.shards ∧
      (w.calls.map Call.scheduled).sum = u.stop - u.start := accepted.authorized hw

theorem requested {i : Nat} {l : Launch} (seen : audit.launches[i]? = some l) :
    intent.requests[i]? = some l.slot := accepted.launch seen
"""


def crossing(issue):
    n, j, b, writer, v, req, new = (natural(issue[k]) for k in
        ("call", "index", "block", "writer", "writerVersion", "request", "version"))
    return f"""
def reader := audit.steps[{n}]'(by decide +kernel)
def block := reader.hits[{j}]'(by decide +kernel)

theorem stale :
    reader.call.request = {req} ∧ reader.launch.version = {new} ∧
    reader.call.hit[{j}]? = some {b} ∧ block.block = {b} ∧
    block.writer = {writer} ∧ block.version = {v} ∧ block.version ≠ reader.launch.version :=
  by decide +kernel

theorem earlierOwner : Produced (audit.steps.take {n}) block ∧ ¬ Safe audit :=
  scheduler.crossed (s := reader) (i := {j}) (post := audit.steps.drop {n+1})
    rfl (by decide +kernel) stale.2.2.2.2.2.2
"""


def program(order, audit, sig, stats, issue, hashes):
    plan(order)
    validate(audit)
    slots = rows(order["requests"], lambda r: record(*(r[k] for k in SLOT)))
    trace = record(profile(audit), audit["initialFree"], rows(audit["windows"], window))
    source = f"""import Delivered
import Prefix

-- order-sha256 {digest(hashes["vllm.json"]["sha256"])}
-- schedule-sha256 {digest(hashes["schedule.json"]["sha256"])}
namespace Signoff
open V1Prefix
set_option maxRecDepth 65536
set_option maxHeartbeats 96000000

def intent : Order := {record(profile(order), slots)}
def manifest : Nat := {hashed(sig)}
def audit : Audit := {trace}
abbrev deliveredWeights := Publication.sample
abbrev Approved := Ready intent manifest deliveredWeights Publication.coverage audit

theorem totals :
    audit.launches.length = {stats["calls"]} ∧
    (audit.launches.map (fun l => l.call.scheduled)).sum = {stats["freshTokens"]} ∧
    (audit.launches.map (fun l => l.call.past)).sum = {stats["reusedTokens"]} ∧
    (audit.windows.map Window.version) = {stats["windows"]} := by decide +kernel
"""
    kind = None if issue is None else issue["kind"]
    for theorem, prop, finding in (("scheduler", "Native", "firstPool"), ("hits", "Safe", "firstReuse"),
                                   ("isolation", "Separate", "firstNamespace")):
        negative = "¬ " if stats[finding] is not None else ""
        source += f"\ntheorem {theorem} : {negative}{prop} audit := by decide +kernel\n"
    if kind is None:
        source += "\ntheorem alignment : Aligned intent manifest deliveredWeights audit := by decide +kernel\n"
        source += POSITIVE
    else:
        reasons = dict(handoff="Publication.memory h.weights.valid", pool="scheduler h.native",
                       staleHit="hits h.safe", namespace="isolation h.separate")
        if kind not in reasons:
            source += """
theorem disagreement : ¬ Aligned intent manifest deliveredWeights audit := by decide +kernel
"""
        if kind == "staleHit" and issue["writerVersion"] != issue["version"]:
            source += crossing(issue)
        why = reasons.get(kind, "disagreement h.link")
        source += f"\ntheorem refuted : ¬ Approved := fun h => {why}\n"
    return (source + "\nend Signoff\n").encode()


def prove(output, root, body, *args):
    modules = {"Delivered": body, "Prefix": (BASE / "Prefix.lean").read_bytes(),
               "Joint": program(*args)}
    return replay(output, modules, [root / "lean-weight-sync"])
