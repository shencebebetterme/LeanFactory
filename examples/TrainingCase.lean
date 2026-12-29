import Training

/-!
A concrete instance with the logical matrix of the PEFT Conv1D example
and the three sample boundaries of the Transformers capture. The two-rank
layout, position probe and intentionally shifted copy are synthetic.
-/
namespace Training.Case
open Reshard

set_option maxHeartbeats 5000000

def weights : Lora.Stored 2 3 true :=
  fun a b => (#v[#v[1, 0], #v[2, -2], #v[-1, 4]] : Vector (Vector Rat 2) 3)[a][b]

def adapter : Lora.Adapter 2 3 2 where
  a := fun j k => (#v[#v[1, 0, -1], #v[2, 1, 0]] : Vector (Vector Rat 3) 2)[j][k]
  b := fun j k => (#v[#v[1, -2], #v[3, 1]] : Vector (Vector Rat 2) 2)[j][k]
  alpha := 3
  rule := .standard (by decide)

def candidate : Lora.Stored 2 3 true := fun a b =>
  (#v[#v[-7/2, 15/2], #v[-1, -1/2], #v[-5/2, -1/2]] : Vector (Vector Rat 2) 3)[a][b]

def bias : Lora.Vec 2 := fun j => (#v[1/2, -1] : Vector Rat 2)[j]

/-- The input in the PEFT record is the position-zero probe. -/
def encode (p : Nat) (_ : List Nat) : Lora.Vec 3 :=
  fun j => (#v[2, -1, p] : Vector Rat 3)[j]

def samples : Packing.Samples := [[11,12,13], [21], [31,32]]
def batch := Packing.plan samples

def chunk (a b height width : Nat) : Chunk 2 :=
  ⟨⟨"projection", #v[a,b], 0⟩, #v[height,width]⟩

def source := [chunk 0 0 1 3, chunk 1 0 1 3]
def left := chunk 0 0 2 2
def right := chunk 0 2 2 1
def correct := planRanks source [[left], [right]]

/-- Column two repeats column one. The destination indices and volumes are unchanged. -/
def shifted : List (Rank 2) :=
  [⟨[left], plan source [left]⟩,
   ⟨[right], (plan source [right]).map (fun item => {item with storage_offsets := #v[0,1]})⟩]

def checkpoint : Buffers 2 Rat := fun k q => cells (Lora.read candidate) (add k.offset q)
def initial : Buffers 2 Rat := fun _ _ => 0

theorem saved : Represents source checkpoint (cells (Lora.read candidate)) :=
  fun _ _ _ _ => rfl

theorem merged : Lora.accepts weights adapter candidate = true := by decide +kernel
theorem checked : checkRanks #v[2,3] source correct = true := by decide +kernel
theorem packed : Packing.check samples batch = true := by decide +kernel
theorem refused : checkRanks #v[2,3] source shifted = false := by decide +kernel

theorem writes_once : ∀ a : Fin 2, ∀ b : Fin 3,
    (writing (reads shifted) #v[a.val,b.val]).length = 1 := by decide +kernel

def predict (ranks : List (Rank 2)) : Lora.Vec 3 → Lora.Vec 2 :=
  Lora.forward (Lora.store true (restore ranks checkpoint initial)) bias

def logStep (acc : List (Int × Lora.Vec 2)) (target : Int) (score : Lora.Vec 2) :=
  acc ++ [(target,score)]

/-- Equality for the entire ordered sequence, including positions whose loss is masked. -/
theorem replay :
    (Packing.packedEvents batch).foldl (step encode (predict correct) logStep) [] =
    samples.foldl (fun state row => (Packing.independentEvents row).foldl
      (step encode (Lora.separate weights adapter bias) logStep) state) [] :=
  packed_resume merged checked saved packed initial bias encode logStep []

def first (ranks : List (Rank 2)) (p : Nat) : Rat := predict ranks (encode p []) 0

/-- Position zero passes the supplied test. Position one is supervised and catches the copy. -/
theorem silent_then_wrong :
    first correct 0 = -11/2 ∧ first shifted 0 = -11/2 ∧
    (Packing.packedEvent batch 1).target = 13 ∧
    first correct 1 = -8 ∧ first shifted 1 = -13/2 := by decide +kernel

/-- Both components agree on the actual first test vector. -/
theorem first_vector_agrees : predict correct (encode 0 [11]) = predict shifted (encode 0 [11]) := by
  apply funext
  decide +kernel

/-- Inspect all six events. Only one unmasked target has a different first output. -/
theorem changed_supervised_events :
    (Packing.packedEvents batch).filter (fun e =>
      decide (e.target ≠ Packing.ignoreId ∧
        predict correct (encode e.position e.tokens) 0 ≠
        predict shifted (encode e.position e.tokens) 0)) =
    [⟨1, [11,12], 13⟩] := by decide +kernel

end Training.Case
