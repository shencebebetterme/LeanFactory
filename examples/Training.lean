import Lora.Merge
import Packing.Equivalence
import Reshard.Distributed

/-!
An exact linear projection at a training-data boundary. A checked PEFT
candidate is saved as a logical [output,input] tensor. We reconstruct the
matrix from the actual destination buffers of the DCP plan. The input
encoder sees only a causal prefix and a relative position, never a label.
-/
namespace Training
open Reshard
variable {o i r : Nat} {fan : Bool}

/-- Interpret checkpoint cells in logical coordinates after undoing storage transposition. -/
def cells (w : Lora.Mat o i) (p : Point 2) : Rat :=
  if ho : p[0] < o then
    if hi : p[1] < i then w ⟨p[0], ho⟩ ⟨p[1], hi⟩ else 0
  else 0

/-- Gather the sole owner of each weight. The default is unreachable for checked layouts. -/
def gather (cs : List (Chunk 2)) (data : Buffers 2 Rat) : Lora.Mat o i :=
  fun a b =>
    let p := #v[a.val, b.val]
    match owners cs p with
    | [c] => data c.key (sub p c.key.offset)
    | _ => 0

theorem gather_eq {cs : List (Chunk 2)} {data : Buffers 2 Rat} {w : Lora.Mat o i}
    (part : Partition #v[o, i] cs) (correct : Represents cs data (cells w)) :
    gather cs data = w := by
  funext a b
  let p := #v[a.val, b.val]
  have inside : Inside #v[o, i] p := by
    intro j
    match j with
    | ⟨0, _⟩ => exact a.isLt
    | ⟨1, _⟩ => exact b.isLt
  obtain ⟨c, one, mem, hit⟩ := part.owner inside
  have offset : Inside c.sizes (sub p c.key.offset) := by
    intro j
    have h := hit j
    simp [sub, Chunk.stop] at h ⊢
    omega
  have coord : add c.key.offset (sub p c.key.offset) = p := by
    ext j hj
    have h := hit ⟨j, hj⟩
    simp [add, sub] at h ⊢
    omega
  change (match owners cs p with
          | [ch] => data ch.key (sub p ch.key.offset)
          | _ => 0) = w a b
  rw [one]
  simp only [correct _ mem _ offset, coord]
  simp [cells, p, a.isLt, b.isLt]

def restore (ranks : List (Rank 2)) (saved initial : Buffers 2 Rat) : Lora.Mat o i :=
  gather (targets ranks) (execute (reads ranks) saved initial)

variable {src : List (Chunk 2)} {ranks : List (Rank 2)} {data : Buffers 2 Rat}

theorem restored_eq {w : Lora.Mat o i}
    (checked : checkRanks #v[o,i] src ranks = true)
    (stored : Represents src data (cells w)) (initial : Buffers 2 Rat) :
    restore ranks data initial = w :=
  gather_eq (checkRanks_valid checked).destinations (checkRanks_reassembles checked stored initial)

/-- The loader may reshape the partition and the stored matrix may be transposed.
The two layout changes are checked independently of any test activation. -/
theorem resume {w candidate : Lora.Stored o i fan} {d : Lora.Adapter o i r}
    (mergeOk : Lora.accepts w d candidate = true)
    (copyOk : checkRanks #v[o,i] src ranks = true)
    (stored : Represents src data (cells (Lora.read candidate)))
    (initial : Buffers 2 Rat) (bias : Lora.Vec o) :
    Lora.forward (Lora.store fan (restore ranks data initial)) bias = Lora.separate w d bias := by
  rw [restored_eq copyOk stored, Lora.store_read]
  exact funext ((Lora.accepts_iff_all_inputs w d candidate bias).mp mergeOk)

def step {α : Type} (encode : Nat → List Nat → Lora.Vec i) (score : Lora.Vec i → Lora.Vec o)
    (consume : α → Int → Lora.Vec o → α) (state : α) (e : Packing.Event) : α :=
  consume state e.target (score (encode e.position e.tokens))

/-- Any deterministic fold over shifted targets and projection outputs sees
precisely the same ordered stream. This includes ignored targets. -/
theorem packed_resume {α : Type} {rows : Packing.Samples} {t : Packing.Trace}
    {w candidate : Lora.Stored o i fan} {d : Lora.Adapter o i r}
    (mergeOk : Lora.accepts w d candidate = true)
    (copyOk : checkRanks #v[o,i] src ranks = true)
    (stored : Represents src data (cells (Lora.read candidate)))
    (batchOk : Packing.check rows t = true)
    (initial : Buffers 2 Rat) (bias : Lora.Vec o)
    (encode : Nat → List Nat → Lora.Vec i) (consume : α → Int → Lora.Vec o → α) (init : α) :
    (Packing.packedEvents t).foldl
      (step encode (Lora.forward (Lora.store fan (restore ranks data initial)) bias) consume) init =
    rows.foldl (fun state row => (Packing.independentEvents row).foldl
      (step encode (Lora.separate w d bias) consume) state) init := by
  rw [resume mergeOk copyOk stored]
  exact Packing.fold_equivalence _ _ batchOk

end Training
