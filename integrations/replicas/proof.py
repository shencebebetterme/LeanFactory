"""Prove complete layer coverage in the exact freshly proved batch."""
from pathlib import Path

from factory.acceptance.proof import replay
from factory.acceptance.protocol import atom, digest, label, natural, numeral, require, sha

LAW = Path(__file__).with_name("Replicas.lean")


def program(spec, pin, state, issue):
    names = ", ".join(str(numeral(label(name))) for name in spec["profiles"])
    first, last = map(natural, spec["versions"])
    body = f"""import Decision
import Replicas
namespace Deployment
open Acceptance Acceptance.Replicas SignOff
set_option maxRecDepth 64000
set_option maxHeartbeats 80000000

-- replicas-sha256 {digest(pin)}
def target : Order :=
  ⟨{numeral(atom(spec["model"]))}, {first}, {last}, {natural(spec["layers"])}, [{names}]⟩

"""
    if state != "accepted" and issue is None:
        body += """theorem denied : ¬ Approved target plan measurements :=
  fun h => SignOff.blocked h.1
"""
    elif issue:
        backend, pos = natural(issue["backend"]), natural(issue["index"])
        body += f"""theorem present : {backend} < measurements.length := by decide +kernel
theorem different : keyAt measurements {backend} {pos} ≠ target.keys[{pos}]? := by decide +kernel
theorem denied : ¬ Approved target plan measurements := gap present different
"""
    else:
        body += """theorem approved : Approved target plan measurements :=
  ⟨SignOff.result, (aligned_iff _ _).mp (by decide +kernel)⟩

theorem everyLayer (v i : Nat) (version : v = target.first ∨ v = target.last) (layer : i < target.layers) :
    ∃ w, ∀ o ∈ measurements, Fact.release target.model i v w ∈ o.facts :=
  approved.common v i version layer

theorem everyBackend (who : Nat) (mem : who ∈ target.labels) :
    ∃ o ∈ measurements, o.required.label = who ∧ o.status = .accepted ∧
      o.facts = reference measurements ∧ (o.facts.map key).Nodup :=
  approved.inEveryProfile who mem
"""
    return (body + "end Deployment\n").encode()


def prove(fresh, report, spec, pin, issue, output):
    # The files under fresh are generated inside this review. The caller's
    # input tree cannot nominate Lean source or provide an existing decision.
    modules = {}
    for name in ("Gate", "Decision"):
        file = name + ".lean"
        data = (fresh / "gate" / file).read_bytes()
        require(sha(data) == report["gate"]["sha256"][file], "fresh review proof changed")
        modules[name] = data
    modules["Replicas"] = LAW.read_bytes()
    modules["Match"] = program(spec, pin, report["status"], issue)
    return replay(output, modules)
