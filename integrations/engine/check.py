"""Closed Lean records. All variable fields are bounded integers, Booleans or digests."""
from __future__ import annotations

from pathlib import Path

from factory.acceptance.proof import replay
from factory.acceptance.protocol import digest
from integrations.vllm.check import BASE as PREFIX, hashed, program, record, rows

MODULES = ("Delivered", "Prefix", "Schedule", "Engine", "Joint")


def phase(p):
    def shard(x):
        return record(x["rank"], x["layer"], hashed(x["gateSha256"]), hashed(x["upSha256"]))

    return record(p["ids"], p["positions"], p["length"], p["table"], p["slots"], rows(p["shards"], shard),
                  rows(p["before"], hashed), rows(p["after"], hashed), hashed(p["scores"]), p["top"])


def run(r):
    return record(r["request"], r["version"], r["prompt"], r["cached"], r["schedule"], r["table"],
                  str(r["finished"]).lower(), str(r["capped"]).lower(), str(r["reason"] == "length").lower(),
                  r["output"], phase(r["prefill"]), phase(r["decode"]), rows(r["final"], hashed))


POSITIVE = """
theorem accepted : Certified :=
  ⟨Signoff.accepted, by decide +kernel, by decide +kernel, by decide +kernel⟩

theorem everyRelease {u : WeightSync.Release.Update} (hu : u ∈ deliveredWeights.updates) :
    ∃ w ∈ audit.windows, w.version = u.version ∧
      (w.calls.map Call.scheduled).sum = u.stop - u.start ∧
      w.calls.head?.map Call.past = some 0 ∧ (∃ c ∈ w.calls, 0 < c.past) ∧
      ∀ c ∈ w.calls, ∃ p ∈ samples, Matched w c p ∧
        p.live.prefill.shards = (delivered deliveredWeights u).shards ∧
        p.live.decode.shards = (delivered deliveredWeights u).shards := accepted.each hu

theorem everyReuse {pre post : List Step} {s : Step} {i b : Nat}
    (cut : audit.steps = pre ++ s :: post) (used : s.call.hit[i]? = some b) :
    ∃ e, s.hits[i]? = some e ∧ e.block = b ∧ Produced pre e ∧ e.version = s.launch.version ∧
      e.context = s.call.tokens.take ((i + 1) * s.bs) ∧ Payload samples s e :=
  accepted.hit cut used
"""


def witnesses(pairs, conflict):
    source = ""
    for i, (live, cold) in enumerate(pairs):
        changes = [f"p.live.{name} ≠ p.cold.{name}" for name in ("final", "output") if live[name] != cold[name]]
        changes += [f"p.live.{phase}.scores ≠ p.cold.{phase}.scores" for phase in ("prefill", "decode")
                    if live[phase]["scores"] != cold[phase]["scores"]]
        changes += [f"p.live.{phase}.shards ≠ p.cold.{phase}.shards" for phase in ("prefill", "decode")
                    if live[phase]["shards"] != cold[phase]["shards"]]
        if not changes:
            continue
        changes += [f"p.live.output = {live['output']}", f"p.cold.output = {cold['output']}"]
        source += f"""
theorem differs{i} :
    ∃ p ∈ samples, p.live.request = {live["request"]} ∧ p.live.version = {live["version"]} ∧
      {" ∧ ".join(changes)} := by decide +kernel
"""
    if conflict and conflict["kind"] == "staleHit" and conflict["writerVersion"] != conflict["version"]:
        for w, _ in pairs:
            for r, c in pairs:
                if (w["request"] == conflict["writer"] and w["version"] == conflict["writerVersion"]
                        and r["request"] == conflict["request"] and r["version"] == conflict["version"]
                        and r["table"][:1] == w["table"][:1] == [conflict["block"]]
                        and r["final"] == w["final"] == r["prefill"]["before"] != c["final"]):
                    return source + """
theorem stalePayload :
    ∃ w ∈ samples, ∃ r ∈ samples,
      w.live.request = Signoff.block.writer ∧ w.live.version = Signoff.block.version ∧
      r.live.request = Signoff.reader.call.request ∧ r.live.version = Signoff.reader.launch.version ∧
      w.live.table.head? = some Signoff.block.block ∧ r.live.table.head? = some Signoff.block.block ∧
      w.live.final = r.live.prefill.before ∧ w.live.final = r.live.final ∧
      r.live.final ≠ r.cold.final := by decide +kernel
"""
    return source


def joint(files, pairs, conflict, fault):
    source = f"""import Schedule
import Engine

-- live-sha256 {digest(files["live.json"]["sha256"])}
-- cold-sha256 {digest(files["cold.json"]["sha256"])}
namespace EndToEnd
open V1Prefix Generation Signoff
set_option maxRecDepth 65536
set_option maxHeartbeats 96000000
set_option synthInstance.maxSize 4096

def samples : List Sample := {rows(pairs, lambda p: record(run(p[0]), run(p[1])))}
abbrev Certified := Verified intent manifest deliveredWeights Publication.coverage audit samples
"""
    if conflict:
        source += "\ntheorem refuted : ¬ Certified := fun h => Signoff.refuted h.ready\n"
    elif fault:
        source += """
theorem scheduled : Signoff.Approved := Signoff.accepted

theorem disagreement :
    ¬ (Generation.Format audit samples ∧ Checked audit samples ∧ Retained audit samples) :=
  by decide +kernel

theorem refuted : ¬ Certified := fun h => disagreement ⟨h.shape, h.runs, h.cache⟩
"""
    else:
        source += POSITIVE
    return (source + witnesses(pairs, conflict) + "\nend EndToEnd\n").encode()


def prove(out, root, body, scheduler, *args):
    modules = dict(Delivered=body, Prefix=(PREFIX / "Prefix.lean").read_bytes(), Schedule=program(*scheduler),
                   Engine=Path(__file__).with_name("Engine.lean").read_bytes(), Joint=joint(*args))
    return replay(out, modules, [root / "lean-weight-sync"])
