"""Bind the fresh row theorems to every slot of the approved Iceberg manifest."""

from pathlib import Path

from factory.acceptance.proof import replay
from factory.acceptance.protocol import digest, natural, numeral, sha

from .formats import check_batch, decode, label, read, require

LAW = Path(__file__).with_name("Batch.lean")
STATES = {"accepted", "pending", "refuted"}


def stamp(binding):
    parts = [numeral(binding["tableUuid"]), natural(binding["snapshotId"])]
    parts += [int(digest(binding[name + "Sha256"]), 16) for name in ("metadata", "inventory", "query")]
    return "⟨" + ", ".join(map(str, parts)) + "⟩"


def reader(item):
    desc = label(item)
    return f'⟨{numeral(desc["engine"])}, {numeral(desc["version"])}⟩'


def request(item):
    return (f'⟨{numeral(item["id"])}, {stamp(item["binding"])}, '
            f'{reader(item["baseline"])}, {reader(item["candidate"])}⟩')


def measurement(doc, rows):
    return f'⟨{stamp(doc["binding"])}, {reader(doc)}, {rows}⟩'


def trial(index, check, finding):
    """Only numbers and fixed Lean syntax cross this boundary."""
    state = finding["status"]
    require(state in STATES and check.name == finding["id"], "unexpected query outcome")
    ns = f"Rows{index}"
    before = measurement(check.baseline, ns + ".observed0")
    after = "none"
    aligned = "trivial"
    if check.candidate is not None:
        after = "some " + measurement(check.candidate, ns + ".observed1")
        aligned = "⟨rfl, rfl⟩"
    order = request(dict(id=check.name, binding=check.snapshot["binding"],
                         baseline=check.baseline, candidate=check.expected))
    if state == "accepted":
        proof = f"⟨{ns}.result0, ⟨_, rfl, {ns}.result1⟩⟩"
    elif state == "pending":
        proof = f"⟨{ns}.result0, rfl⟩"
    elif not finding["baseline"]["accepted"]:
        proof = f"Or.inl {ns}.refuted0"
    else:
        proof = f"Or.inr ⟨_, rfl, {ns}.refuted1⟩"
    return f"""
def trial{index} : Trial :=
  ⟨{order}, {stamp(check.snapshot["binding"])}, {ns}.sample,
   {before}, {after}, .{state}⟩

theorem certified{index} : Certified trial{index} :=
  ⟨⟨rfl, rfl, rfl, {aligned}⟩, {proof}⟩
"""


def program(manifest, checks, report):
    state = report["status"]
    tasks = check_batch(decode(manifest))
    require(state in STATES and sha(manifest) == report["details"]["manifestSHA256"], "wrong batch or verdict")
    findings = report["details"]["checks"]
    require(len(tasks) == len(checks) == len(findings), "uncovered query")
    imports = "\n".join(f"import Rows{i}" for i in range(len(tasks)))
    requests = ",\n    ".join(map(request, tasks))
    trials = ", ".join(f"trial{i}" for i in range(len(checks)))
    head = f"""import Batch
{imports}
open Iceberg.Upgrade Iceberg.Batch
set_option maxRecDepth 65536
set_option maxHeartbeats 96000000
namespace ReaderApproval

-- batch-sha256 {sha(manifest)}
def plan : List Request :=
  [{requests}]
"""
    records = "".join(trial(i, c, f) for i, (c, f) in enumerate(zip(checks, findings, strict=True)))
    all_ok = "verifiedNil"
    for i in reversed(range(len(tasks))):
        all_ok = f"verifiedCons certified{i} ({all_ok})"
    decision = f"""
def runs := [{trials}]

theorem checked : Checked plan runs :=
  ⟨List.cons_ne_nil _ _, by decide +kernel, rfl, {all_ok}⟩

theorem once : (runs.map (fun t => t.request.name)).Nodup := checked.once
theorem disposition : decision runs = .{state} := by decide +kernel
"""
    if state == "accepted":
        decision += """
theorem approved : Approved plan runs := checked.exact.mp disposition

theorem everyReader (r : Request) (m : r ∈ plan) :
    ∃ t ∈ runs, t.request = r ∧ t.binding = r.binding ∧
      t.baseline.binding = r.binding ∧ t.baseline.reader = r.before ∧
      Valid t.frozen t.baseline.rows ∧ ∃ c, t.candidate = some c ∧
        c.binding = r.binding ∧ c.reader = r.after ∧ Valid t.frozen c.rows ∧
        t.baseline.rows.Perm c.rows := approved.everyReader r m
"""
    else:
        decision += """
theorem blocked : ¬ Approved plan runs := by
  intro h
  have eq := disposition.symm.trans (checked.exact.mpr h)
  contradiction
"""
        if state == "pending":
            decision += """
theorem missingReader :
    (∃ t ∈ runs, Valid t.frozen t.baseline.rows ∧ t.candidate = none) ∧
    ∀ t ∈ runs, ¬ Mismatch t := checked.waiting disposition
"""
        else:
            decision += """
theorem mismatch : ∃ t ∈ runs, Mismatch t := checked.refusal disposition
"""
    return (head + records + decision + "end ReaderApproval\n").encode()


def verify(repository, stage, manifest, checks, report):
    """Import only newly generated child modules, never material from a previous review."""
    modules = {"Batch": LAW.read_bytes()}
    for i, row in enumerate(report["details"]["checks"]):
        path = stage / "proofs" / (checks[i].name + ".lean")
        body = path.read_bytes()
        require(sha(body) == row["proofSHA256"] and body.count(b"namespace Replay\n") == 1
                and body.endswith(b"end Replay\n"), "the fresh reader proof has changed")
        name = f"Rows{i}"
        renamed = body.replace(b"namespace Replay\n", f"namespace {name}\n".encode())
        modules[name] = renamed.removesuffix(b"end Replay\n") + f"end {name}\n".encode()
    modules["Decision"] = program(manifest, checks, report)
    return replay(stage / "proofs/batch", modules, libraries=(repository,))
