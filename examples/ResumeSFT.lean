import Reshard.Dense
import Lora.Check
import Packing.SFT

/-! Link observations from the storage reader to a PEFT projection and an SFT window.
The exact result is conditional on a shared causal encoder. Raw runtime outputs
and the floating-point loss have an independent CPU comparison. -/
namespace ResumeSFT
open Reshard Reshard.Dense

/-- Finite binary32 interpreted as a rational. Signed zeros share a value.
    Raw storage checks still distinguish their bit patterns. -/
def decode32 (bits : Nat) : Option Rat :=
  let exp : Nat := (bits / 2^23) % 256
  let tail : Nat := bits % 2^23
  if bits ≥ 2^32 ∨ exp = 255 then none else
    let magnitude : Nat := if exp = 0 then tail else 2^23 + tail
    let sign : Int := if bits < 2^31 then 1 else -1
    some (mkRat (sign * (magnitude : Int) * (2 ^ (exp - 150) : Nat)) (2 ^ (150 - max exp 1)))

/-- Look up the value seen on the rank owning the requested logit and feature. -/
def readLocal (parts : List (Sample 2)) (p : Point 2) : Option Nat := do
  let s ← parts.find? fun s => decide (s.dest.Covers p)
  s.bits[RowMajor.number s.dest.sizes (sub p s.dest.key.offset)]?

variable {parts : List (Sample 2)} {file : Source 2} {world : Nat} {axis : Fin 2}

theorem readLocal_exact (ok : verify file (.shard axis) world parts = true)
    (p : Point 2) (hp : Inside file.shape p) :
    readLocal parts p = some (file.word p) := by
  unfold readLocal
  cases chosen : parts.find? (fun s => decide (s.dest.Covers p)) with
  | none =>
    obtain ⟨c, _, hc, hit⟩ := (verify_shards ok).owner hp
    obtain ⟨s, hs, rfl⟩ := List.mem_map.mp hc
    have no := List.find?_eq_none.mp chosen s hs
    simp only [decide_eq_true hit] at no
    exact False.elim (no trivial)
  | some s =>
    have sel := List.find?_some chosen
    have hit : s.dest.Covers p := of_decide_eq_true sel
    have localIn : Inside s.dest.sizes (sub p s.dest.key.offset) := by
      intro j
      have := hit j
      simp [sub, Chunk.stop] at this ⊢
      omega
    have globalAt : add s.dest.key.offset (sub p s.dest.key.offset) = p := by
      ext j hj
      have : s.dest.key.offset[j] ≤ p[j] := (hit ⟨j,hj⟩).1
      simp [add, sub]
      omega
    have equal := (verify_cell ok (List.mem_of_find?_eq_some chosen) localIn).1
    rw [globalAt] at equal
    exact equal

/-- Check every coordinate in logical output-by-input order.
    Binding the candidate closes the gap between two independently valid files. -/
def binds (model : Lora.Case) (file : Source 2) : Bool :=
  decide (file.shape = #v[model.o, model.i] ∧ file.dtype = "F32" ∧ file.width = 4 ∧
    ∀ a : Fin model.o, ∀ b : Fin model.i,
      decode32 (file.word #v[a.val, b.val]) = some (Lora.read model.candidate a b))

def restored (model : Lora.Case) (parts : List (Sample 2)) : Lora.Mat model.o model.i :=
  fun a b => ((readLocal parts #v[a.val,b.val]).bind decode32).getD 0

variable {model : Lora.Case}

theorem restored_eq (ok : verify file (.shard axis) world parts = true)
    (bound : binds model file = true) :
    restored model parts = Lora.read model.candidate := by
  obtain ⟨shape, _, _, values⟩ := of_decide_eq_true bound
  funext a b
  have inside : Inside file.shape #v[a.val,b.val] := by
    rw [shape]
    intro j
    match j with
    | ⟨0, _⟩ => exact a.isLt
    | ⟨1, _⟩ => exact b.isLt
  simp [restored, readLocal_exact ok _ inside, values a b]

def logits (m : Lora.Case) (shards : List (Sample 2)) : Lora.Vec m.i → Lora.Vec m.o :=
  Lora.forward (Lora.store m.fan (restored m shards)) m.bias

theorem restored_projection (ok : verify file (.shard axis) world parts = true)
    (bound : binds model file = true) (merge : model.valid = true) :
    logits model parts = Lora.separate model.base model.adapter model.bias := by
  unfold logits
  rw [restored_eq ok bound, Lora.store_read]
  exact funext ((Lora.Case.valid_iff model).mp merge).2.1

/-- A finite mismatching word gives a reproducible *input* counterexample.
    Which rank holds the word and where the local segment starts are immaterial. -/
theorem basis_witness (ok : verify file (.shard axis) world parts = true)
    (merge : model.valid = true) (a : Fin model.o) (b : Fin model.i)
    (shape : file.shape = #v[model.o, model.i]) {actual : Rat}
    (value : decode32 (file.word #v[a.val, b.val]) = some actual)
    (diff : actual ≠ Lora.read model.candidate a b) :
    logits model parts (Lora.basis b) a ≠
      Lora.separate model.base model.adapter model.bias (Lora.basis b) a := by
  have inside : Inside file.shape #v[a.val,b.val] := by
    rw [shape]
    intro j
    match j with
    | ⟨0, _⟩ => exact a.isLt
    | ⟨1, _⟩ => exact b.isLt
  rw [← ((Lora.Case.valid_iff model).mp merge).2.1]
  simp only [logits, Lora.forward, Lora.read_store, Lora.apply_basis, restored,
    readLocal_exact ok _ inside, Option.bind_some, value, Option.getD_some]
  exact fun equal => diff (Rat.add_right_cancel _ equal)

/-- Score only the local prefix, position and next-token target. -/
def score {i o : Nat} (encode : Nat → List Nat → Lora.Vec i)
    (cost : Int → Lora.Vec o → Rat) (head : Lora.Vec i → Lora.Vec o)
    (event : Packing.Event) : Rat :=
  cost event.target (head (encode event.position event.tokens))

open Packing.SFT in
def accept (m : Lora.Case) (f : Source 2) (a : Fin 2) (n : Nat)
    (shards : List (Sample 2)) (src : Packing.SFT.Source) (t : Trace) : Bool :=
  m.valid && verify f (.shard a) n shards && binds m f && check src t

variable {src : Packing.SFT.Source} {t : Packing.SFT.Trace}

/-- Every exact prefix encoder and cost shared between executions give the
same objective under a verified restart, including an empty loss window. -/
theorem recovered_sft (ok : accept model file axis world parts src t = true)
    (encode : Nat → List Nat → Lora.Vec model.i)
    (cost : Int → Lora.Vec model.o → Rat) :
    let step := score encode cost (logits model parts)
    let baseline := score encode cost (Lora.separate model.base model.adapter model.bias)
    Packing.SFT.objective step t = Packing.SFT.independentMean baseline src.samples ∧
    Packing.SFT.accumulated step src t = Packing.SFT.independentMean baseline src.samples := by
  simp only [accept, Bool.and_eq_true] at ok
  obtain ⟨⟨⟨merged, copied⟩, linked⟩, packed⟩ := ok
  dsimp only
  rw [restored_projection copied linked merged, Packing.SFT.accumulation_equivalence _ packed,
    Packing.SFT.objective_equivalence _ packed]
  exact ⟨rfl, rfl⟩

/-- A second test case supplies both TRL and Gloo observations. The equality
    holds separately for each rational loss or gradient contribution. -/
theorem recovered_ddp (linked : accept model file axis world parts src t = true)
    {w : Packing.Accumulation.Window} {o : Packing.Accumulation.Observation}
    (window : Packing.SFT.checkWindow src t w o = true)
    (encode : Nat → List Nat → Lora.Vec model.i)
    (cost : Int → Lora.Vec model.o → Rat) :
    Packing.Accumulation.distributed w o
      (Packing.SFT.contribution src t w (score encode cost (logits model parts))) =
    Packing.SFT.independentMean
      (score encode cost (Lora.separate model.base model.adapter model.bias)) src.samples := by
  simp only [accept, Bool.and_eq_true] at linked
  obtain ⟨⟨⟨merged, copied⟩, bound⟩, _⟩ := linked
  rw [restored_projection copied bound merged, Packing.SFT.distributed_equivalence _ window]

example : decode32 0x80000000 = some 0 ∧ decode32 0x3f800000 = some 1 ∧
    decode32 0xbf000000 = some (-1/2) ∧ decode32 1 = some (mkRat 1 (2^149)) ∧
    decode32 0x7fc00000 = none ∧ decode32 (2^32) = none := by decide +kernel

end ResumeSFT
