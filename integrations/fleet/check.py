"""Prove the exact cross-project relation on the freshly issued child certificates."""
from __future__ import annotations

from pathlib import Path
import subprocess
import sys

from factory.acceptance.proof import replay
from factory.acceptance.protocol import digest, natural, require, sha
from factory.projects import Failure, parse_json
from .policy import literal

BASE = Path(__file__).resolve().parent


def issue(repo, script, inputs, target):
    proc = subprocess.run([sys.executable, "-EBS", "scripts/" + script, *inputs, "--write", target],
                          cwd=repo, stdin=subprocess.DEVNULL, capture_output=True, timeout=1500)
    if proc.returncode not in (0, 1):
        raise Failure(f"{repo.name} did not issue a proof: {proc.stderr[-1200:].decode(errors='replace')!r}")
    doc = parse_json(proc.stdout, repo.name)
    require(doc["verified"] is True and doc["accepted"] is (proc.returncode == 0),
            "unexpected child disposition")
    return doc


def check(folder, root, tmp):
    weights = root / "lean-weight-sync"
    cache = root / "lean-kv-cache"
    manifest = folder / "weights/release.json"
    audit, bindings = folder / "audit.json", folder / "bindings.json"
    wd, kd = tmp / "issued", tmp / "Device.lean"
    w = issue(weights, "accept.py", [manifest], wd)
    k = issue(cache, "verify_external.py", ["--physical", audit, "--bindings", bindings], kd)
    wm, km = (wd / "Release.lean").read_bytes(), kd.read_bytes()
    sig = sha(manifest.read_bytes())
    require(w["manifestSha256"] == sig and wm.startswith(f"-- manifest-sha256 {sig}\n".encode()),
            "release certificate is for a different manifest")
    header = f"-- input-sha256 {sha(audit.read_bytes())}\n-- bindings-sha256 {sha(bindings.read_bytes())}\n"
    require(km.startswith(header.encode()), "cache certificate is for different physical evidence")
    require(w["probeAccepted"] is None and w["accepted"] is w["memoryAccepted"],
            "use probes=null for the streamed weight profile")
    return w, k, {"Delivered": wm, "Used": km, "Fleet": (BASE / "Fleet.lean").read_bytes()}


def witness(v):
    """Give the operator a kernel-checked location as well as the overall refusal."""
    if v["kind"] == "request":
        i = natural(v["index"])
        statement = f"intent.requests[{i}]? ≠ (served.launches.map slot)[{i}]?"
    elif v["kind"] == "manifest":
        statement = "intent.manifest ≠ digest"
    elif v["kind"] == "publicationCut":
        statement = (f"∃ s ∈ spans 0 served.launches, s.start = {natural(v['start'])} ∧ "
                     f"s.stop = {natural(v['stop'])} ∧ s.call.request = {natural(v['request'])} ∧ "
                     "¬ Fits delivery s")
    elif v["kind"] in ("mountedLayer", "mountedShard") and v["field"] in ("upSha256", "gateSha256"):
        field = v["field"]
        tag, layer = natural(v["version"]), natural(v["layer"])
        sent, seen = (int(digest(v[k]), 16) for k in ("expected", "actual"))
        if v["kind"] == "mountedLayer":
            left, right = "stamps", "(mounts.coverage.map measured)"
            lookup = f"fun c => (c.version, c.layer, c.{field})"
            key = f"{tag}, {layer}"
        else:
            left, right = "(received delivery)", "(mounts.coverage.map observed)"
            lookup = f"fun s => s.2.2.map fun l => (s.1, s.2.1, l.rank, l.{field})"
            key = f"{tag}, {layer}, {natural(v['rank'])}"
        op = "map" if v["kind"] == "mountedLayer" else "flatMap"
        statement = (f"({key}, {sent}) ∈ {left}.{op} ({lookup}) ∧\n    "
                     f"({key}, {seen}) ∈ {right}.{op} ({lookup}) ∧\n    {sent} ≠ {seen}")
    else:
        return ""
    return f"\ntheorem location : {statement} := by decide +kernel\n"


def program(approved, manifest_sha, verdict):
    proof = f"""import Delivered
import Used
import Fleet

namespace Window
open Fleet
set_option maxRecDepth 65536
set_option maxHeartbeats 96000000

def intent : Order := {literal(approved)}
def digest : Nat := {int(digest(manifest_sha), 16)}
abbrev delivery := Publication.sample
abbrev stamps := Publication.coverage
abbrev served := Replay.audit
abbrev mounts := Replay.bindings

abbrev Published := Ready intent digest delivery stamps served mounts
"""
    if verdict is None:
        proof += """
theorem accepted : Published :=
  ⟨Publication.bound, Replay.bound, by decide +kernel⟩

theorem tokens (i : Nat) (hi : i < delivery.numTokens) :
    ∃ s ∈ spans 0 served.launches, s.start ≤ i ∧ i < s.stop ∧
      ∃ u ∈ delivery.updates, u.version = s.call.version ∧ u.covers i ∧
        (∀ v ∈ delivery.updates, v.covers i → v = u) ∧
        ∀ j, s.start ≤ j → j < s.stop → u.covers j :=
  accepted.token hi

theorem launches {i : Nat} {u : KVCache.Launch} (ran : served.launches[i]? = some u) :
    ∃ f, mounts.forwards[i]? = some f ∧ f.request = u.request ∧ f.version = u.version ∧
      ∀ l ∈ f.layers, measured (u.version, l) ∈ stamps ∧
        (u.version, l.layer, l.shards) ∈ received delivery :=
  accepted.forward ran

theorem prompts {i : Nat} {u : KVCache.Launch} (ran : served.launches[i]? = some u) :
    intent.requests[i]? = some (slot u) :=
  accepted.owner ran

theorem allLayers (u : WeightSync.Release.Update) (hu : u ∈ delivery.updates)
    (l : WeightSync.Release.Layer) (hl : l ∈ delivery.layers) :
    ∃ f ∈ mounts.forwards, f.version = u.version ∧
      ∃ s ∈ f.layers, s.layer = l.id ∧ scalar s.dtype = l.dtype ∧ s.width = l.width ∧
        s.intermediate = delivery.world * l.blockRows ∧ measured (u.version, s) ∈ stamps := by
  obtain ⟨f, used, tag⟩ := accepted.active hu
  exact ⟨f, used, tag, accepted.layer hu hl used tag⟩
"""
    elif verdict["kind"] == "handoff":
        proof += """
theorem refuted : ¬ Published := fun h => Publication.memory h.handoff.valid
"""
    elif verdict["kind"] in ("physical", "forward"):
        proof += """
theorem refuted : ¬ Published := fun h => Replay.unbound h.serving
"""
    else:
        proof += """
theorem bothLocal : WeightSync.Release.Bound delivery stamps ∧ KVCache.Deployed served mounts :=
  ⟨Publication.bound, Replay.bound⟩
theorem disagree : ¬ Aligned intent digest delivery stamps served mounts := by decide +kernel
theorem refuted : ¬ Published := fun h => disagree h.aligned
"""
        proof += witness(verdict)
    proof += "\nend Window\n"
    return proof.encode()


def prove(output, approved, manifest_sha, verdict, modules, root):
    return replay(output, {**modules, "Joint": program(approved, manifest_sha, verdict)},
                  [root / "lean-weight-sync", root / "lean-kv-cache"])
