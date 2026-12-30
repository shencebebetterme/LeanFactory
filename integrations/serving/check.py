"""Compare logical producers across independent pools. Include both checks in one kernel replay."""
from pathlib import Path

from factory.acceptance.proof import replay
from factory.acceptance.protocol import natural
from integrations.fleet.check import program as physical
from integrations.vllm.check import BASE as VLLM, program as scheduled

BASE = Path(__file__).resolve().parent


def compare(owner, device, schedule, links):
    page = device["geometry"]["page"]
    if owner["model"] != schedule["model"] or page != schedule["blockSize"]:
        return dict(kind="geometry", model=owner["model"], schedulerModel=schedule["model"],
                    page=page, blockSize=schedule["blockSize"])
    launches = [x["event"] for x in device["steps"] if x["event"]["op"] == "run"]
    calls = [(w["version"], c) for w in schedule["windows"] for c in w["calls"]]
    if len(launches) != len(calls):
        return dict(kind="callCount", device=len(launches), scheduler=len(calls))
    for i, (ran, (tag, call)) in enumerate(zip(launches, calls, strict=True)):
        fields = dict(request=call["request"], version=tag, tokens=call["tokens"], past=call["past"], adapter=0)
        for name, expected in fields.items():
            if ran[name] != expected:
                return dict(kind="call", index=i, field=name, scheduler=expected, device=ran[name])
        if call["scheduled"] != len(ran["tokens"]) - ran["past"] or ran["past"] != len(call["hit"]) * page:
            return dict(kind="work", index=i)
    for link in links:
        i, j = link["call"], link["index"]
        ran = launches[i]
        earlier = [u for u in launches[:i] if u["request"] == link["writer"]]
        stop = (j+1) * page
        if not (len(earlier) == 1 and earlier[0]["version"] == ran["version"] == link["writerVersion"]
                and earlier[0]["past"] <= j * page and stop <= len(earlier[0]["tokens"])
                and stop <= ran["past"] and earlier[0]["tokens"][:stop] == ran["tokens"][:stop]
                and j < len(earlier[0]["table"]) and j < len(ran["table"])
                and earlier[0]["table"][j] == ran["table"][j]):
            return dict(kind="physicalWriter", **link)
        link["deviceBlock"], link["generation"] = ran["table"][j]
    return None


HEADER = """import Physical
import Scheduled
import Serving

namespace CrossCheck
set_option maxRecDepth 65536
set_option maxHeartbeats 96000000

abbrev Agreement := Serving.Aligned Window.intent Signoff.audit Window.served
abbrev Result := Serving.Certified Window.intent Signoff.intent Window.digest Window.delivery
  Window.stamps Signoff.audit Window.served Window.mounts
"""

POSITIVE = """
theorem accepted : Result := ⟨Window.accepted, Signoff.accepted, by decide +kernel⟩

theorem everyHit {pre post : List V1Prefix.Step} {s : V1Prefix.Step} {j id : Nat}
    (cut : Signoff.audit.steps = pre ++ s :: post) (used : s.call.hit[j]? = some id) :
    ∃ e, s.hits[j]? = some e ∧ e.block = id ∧ V1Prefix.Produced pre e ∧
      e.version = s.launch.version ∧ e.salt = s.call.salt ∧
      Serving.Contribution Window.served Window.mounts Window.delivery Window.stamps s pre.length j e :=
  accepted.observed cut used
"""


def joint(fleet_issue, native_issue, mismatch):
    code = HEADER
    if fleet_issue:
        code += "\ntheorem refuted : ¬ Result := fun h => Window.refuted h.device\n"
    elif native_issue:
        code += "\ntheorem refuted : ¬ Result := fun h => Signoff.refuted h.schedule\n"
    elif mismatch:
        code += """
theorem both : Window.Published ∧ Signoff.Approved := ⟨Window.accepted, Signoff.accepted⟩
theorem disagree : ¬ Agreement := by decide +kernel
theorem refuted : ¬ Result := fun h => disagree h.align
"""
        if mismatch["kind"] == "call" and mismatch["field"] != "adapter":
            i = natural(mismatch["index"])
            code += f"""
theorem location :
    (Signoff.audit.launches.map V1Prefix.Launch.slot)[{i}]? ≠
    (Window.served.launches.map Serving.slot)[{i}]? := by decide +kernel
"""
    else:
        code += POSITIVE
    return (code + "\nend CrossCheck\n").encode()


def prove(output, root, modules, owner, approved, archive, manifest, stats, files, findings):
    left, right, mismatch = findings
    sources = {
        **modules,
        "Prefix": (VLLM / "Prefix.lean").read_bytes(),
        "Serving": (BASE / "Serving.lean").read_bytes(),
        "Physical": physical(owner, manifest, left),
        "Scheduled": scheduled(approved, archive, manifest, stats, right, files),
        "Joint": joint(left, right, mismatch),
    }
    kernel = replay(output, sources, [root / "lean-weight-sync", root / "lean-kv-cache"])
    return kernel, ["proofs/" + name + ".lean" for name in sources]
