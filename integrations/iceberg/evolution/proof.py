"""Bind raw physical IDs to the standard replay and check a generated proof in Lean."""

import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

from ..formats import digest, require

MAX_PROOF = 32 << 20
MAPPING = Path(__file__).with_name("Mapping.lean")


def libraries(repo):
    return {name: (repo / name).read_bytes() for name in
            ("lean-toolchain", "Iceberg/Positions.lean", "Iceberg/Upgrade.lean")}


def kernel(sources, certificate):
    """Compile trusted source copies. No prebuilt project oleans or customer Lean input."""
    with TemporaryDirectory(prefix="iceberg-evolution-") as tmp:
        root = Path(tmp)
        (root / "Iceberg").mkdir()
        for name, raw in sources.items():
            (root / name).write_bytes(raw)
        env = {k: v for k, v in os.environ.items() if k not in {"LEAN_PATH", "LEAN_SRC_PATH", "LEAN_SYSROOT"}}
        env.update(LEAN_PATH=tmp, LEAN_NUM_THREADS="4")
        for name in ("Iceberg/Positions", "Iceberg/Upgrade", "certificate"):
            final = name == "certificate"
            args = ["--stdin"] if final else ["-o", name + ".olean", name + ".lean"]
            proc = subprocess.run(["lean", "--trust=0", "-DwarningAsError=true", "-s128000", *args],
                                  input=certificate if final else b"", env=env, cwd=root,
                                  capture_output=True, timeout=900)
            require(proc.returncode == 0, f"kernel error in {name}: " +
                    (proc.stdout + proc.stderr).decode(errors="replace")[-2000:])


def witness_proof(witness, enc):
    if witness is None:
        return ""
    index, pos = witness["file"], witness["offset"]
    old, left, right = witness["physicalIndex"], witness["keptIndex"], witness["addedIndex"]
    n = enc.scalar(witness["keptName"], witness["byID"][0])
    return f"""
def exampleFile : Physical := sourceFiles[{index}]!
def exampleRow : Row := exampleFile.rows[{pos}]!
def original : Field := exampleFile.fields[{old}]!
def renamed : Field := target[{left}]!
def fresh : Field := target[{right}]!

theorem exampleExists :
    {index} < sourceFiles.length ∧ {pos} < exampleFile.rows.length ∧
    {old} < exampleFile.fields.length ∧ {left} < target.length ∧ {right} < target.length ∧
    original.id = {witness["keptID"]} ∧ fresh.id = {witness["newID"]} ∧ fresh.optional = true :=
  by decide +kernel

theorem swapped :
    align Field.id exampleFile.fields exampleRow [renamed, fresh] = [some ({n}), none] ∧
    align Field.label exampleFile.fields exampleRow [renamed, fresh] = [none, some ({n})] ∧
    align Field.id exampleFile.fields exampleRow [renamed, fresh] ≠
      align Field.label exampleFile.fields exampleRow [renamed, fresh] := by
  apply reused_name (old := original) <;> decide +kernel
"""


def generate(repo, snapshot, physical, summary, results, capture_digest, *, control):
    from accept import Encoding, issue, seq

    report, body = issue(snapshot, results)
    inv = snapshot["inventory"]
    target = inv["columns"]
    names = {c["id"]: c["name"] for c in target}
    types = {c["name"]: c["type"] for c in target}
    enc = Encoding(snapshot, results, types)
    all_names = set(names.values()) | {c["name"] for cols, _ in physical for c in cols}
    labels = {name: i for i, name in enumerate(sorted(all_names))}

    def descriptor(c):
        optional = "false" if c["required"] else "true"
        return f'⟨{c["id"]}, {labels[c["name"]]}, {optional}⟩'

    raw = []
    for i, (cols, rows) in enumerate(physical):
        # A query can project only newly added fields. Earlier files then
        # retain their physical row count with zero selected source columns.
        data = (enc.table([names[c["id"]] for c in cols], rows) if cols else
                f"List.replicate {len(rows)} []")
        raw.append(f'⟨{i}, {inv["files"][i]["seq"]}, {inv["specId"]}, {seq(map(descriptor, cols))}, {data}⟩')
    sources = libraries(repo)
    mapping = MAPPING.read_bytes()
    source = f"import Lean\n-- capture-sha256 {capture_digest}\n"
    for path, binary in {**sources, "Mapping.lean": mapping}.items():
        source += f"-- {path} sha256 {digest(binary)}\n"
    source += mapping.decode("utf-8") + "\n" + body
    source += f"""
open Iceberg.Evolution
namespace ColumnReplay

def target : List Field := {seq(map(descriptor, target))}
def sourceFiles : List Physical := {seq(raw)}
def stable : Snapshot := snapshot Field.id target sourceFiles Replay.sample.query

theorem layout : Layout target sourceFiles := by decide +kernel
theorem bound : stable = Replay.sample := by decide +kernel
theorem absentMeansOptional {{f : Physical}} {{r : Row}} {{c : Field}}
    (file : f ∈ sourceFiles) (row : r ∈ f.rows) (selected : c ∈ target)
    (missing : locate Field.id f.fields r c = none) :
    c.optional = true ∧ align Field.id f.fields r [c] = [none] :=
  missing_optional layout file selected ((no_source_iff layout file row c).mp missing) r
theorem exact (observed : List Row) :
    check Replay.sample observed = true ↔ ∀ y, observed.count y = multiplicity stable y :=
  criterion (target := target) (files := sourceFiles) bound observed
"""
    source += witness_proof(summary["nameReuse"], enc)
    audit = ["layout", "bound", "absentMeansOptional", "exact"]
    if summary["nameReuse"] is not None:
        audit.extend(["exampleExists", "swapped"])
    for i, measured in enumerate(report["engines"]):
        positive = measured["accepted"]
        sign, proof = ("", "result") if positive else ("¬ ", "refuted")
        source += f"""
theorem reader{i} : {sign}Valid stable Replay.observed{i} := by
  rw [bound]
  exact Replay.{proof}{i}
"""
        audit.append(f"reader{i}")
        if positive:
            source += f"""
theorem origin{i} (y : Row) :
    y ∈ Replay.observed{i} ↔ Origin target sourceFiles Replay.sample.query y :=
  Iceberg.Evolution.identify (target := target) (files := sourceFiles)
    (q := Replay.sample.query) reader{i} y
"""
            audit.append(f"origin{i}")
    if control:
        i = len(results) - 1
        source += f"""
def nameOnly : Snapshot := snapshot Field.label target sourceFiles Replay.sample.query
theorem followsNames : Valid nameOnly Replay.observed{i} :=
  sound (by decide +kernel)
"""
        audit.append("followsNames")
        if not report["engines"][i]["accepted"]:
            source += f"""
theorem namesChangeAnswer : ¬ nameOnly.answer.Perm stable.answer :=
  name_only_refutation (target := target) (files := sourceFiles) (q := Replay.sample.query)
    followsNames reader{i}
"""
            audit.append("namesChangeAnswer")
    quote = chr(96) * 2
    audited = seq(quote + k for k in audit)
    source += f"""
open Lean in
run_cmd do
  for name in {audited} do
    for ax in ← collectAxioms name do
      unless [{quote}propext, {quote}Classical.choice, {quote}Quot.sound].contains ax do
        throwError "unexpected axiom {{ax}} in {{name}}"

end ColumnReplay
"""
    proof = source.encode()
    require(len(proof) <= MAX_PROOF, "certificate exceeds the size limit")
    return report, proof, sources
