import Std

/-!
A three-expert router. A paired i16 intermediate changes top-1 on
exactly 1 / 65,536 of the four-byte input space. All statements are
about integer scores with the lowest expert ID winning ties.
-/
namespace Handoff

abbrev Byte := Fin 256

structure Row where
  a : Byte
  b : Byte
  c : Byte
  d : Byte
  deriving DecidableEq, Repr

def pick (x y z : Int) : Nat := if x ≥ y ∧ x ≥ z then 0 else if y ≥ z then 1 else 2

def wide (r : Row) : Int := (r.a.val + (r.b.val : Int)) * 127
def second (r : Row) : Int := (r.a.val + (r.b.val : Int)) * 64 + r.c.val
def clipped (r : Row) : Int := min 32767 (wide r)

def reference (r : Row) := pick (wide r) (second r) r.d.val
def paired (r : Row) := pick (clipped r) (second r) r.d.val

/-- Both partial scores fit in i16. The final addition is wide. -/
def splitScore (r : Row) :=
  let s : Int := r.a.val + r.b.val
  min 32767 (64*s) + min 32767 (63*s)

theorem recovered (r : Row) : splitScore r = wide r := by
  simp only [splitScore, wide]
  omega

theorem flip_iff (r : Row) :
    paired r ≠ reference r ↔
    (r.a.val + r.b.val = 509 ∧ 192 ≤ r.c.val) ∨
    (r.a.val + r.b.val = 510 ∧ 128 ≤ r.c.val) := by
  unfold paired reference pick clipped wide second
  repeat' first | split | omega

theorem direction (r : Row) (h : paired r ≠ reference r) :
    reference r = 0 ∧ paired r = 1 := by
  rw [flip_iff] at h
  unfold reference paired pick clipped wide second
  repeat' first | split | omega

/-- The first byte indexes 64 + 64 + 128 triples. The fourth byte is free. -/
def expand (z : Byte × Byte) : Row :=
  let i := z.1.val
  if h : i < 64 then ⟨254, 255, ⟨192+i, by omega⟩, z.2⟩
  else if h' : i < 128 then ⟨255, 254, ⟨128+i, by omega⟩, z.2⟩
  else ⟨255, 255, z.1, z.2⟩

def compress (r : Row) : Byte × Byte :=
  (if r.a.val = 254 then ⟨r.c.val - 192, by omega⟩
   else if r.b.val = 254 then ⟨r.c.val - 128, by omega⟩
   else r.c, r.d)

theorem expansion_flips (z : Byte × Byte) : paired (expand z) ≠ reference (expand z) := by
  rw [flip_iff]
  unfold expand
  dsimp
  repeat' split
  all_goals simp only <;> omega

theorem compress_expand (z : Byte × Byte) : compress (expand z) = z := by
  apply Prod.ext
  · apply Fin.ext
    unfold compress expand
    dsimp
    repeat' split
    all_goals simp_all <;> omega
  · unfold compress expand
    dsimp
    repeat' first | rfl | split

theorem expand_compress (r : Row) (h : paired r ≠ reference r) : expand (compress r) = r := by
  rw [flip_iff] at h
  rcases r with ⟨a,b,c,d⟩
  simp only at h
  unfold expand compress
  dsimp
  repeat' (split <;> try dsimp only)
  all_goals simp only [Row.mk.injEq, Fin.ext_iff, and_true] <;> omega

theorem exactly (r : Row) :
    paired r ≠ reference r ↔ ∃ z, expand z = r ∧ ∀ w, expand w = r → w = z := by
  constructor
  · intro h
    refine ⟨compress r, expand_compress r h, ?_⟩
    intro w hw
    rw [← hw, compress_expand]
  · rintro ⟨z, rfl, _⟩
    exact expansion_flips z

/-- A single finite index names each failure exactly once. -/
def failure (i : Fin 65536) : Row :=
  expand (⟨i.val / 256, by omega⟩, ⟨i.val % 256, by omega⟩)

def index (r : Row) : Fin 65536 :=
  ⟨(compress r).1.val * 256 + (compress r).2.val, by omega⟩

theorem failure_index (r : Row) (h : paired r ≠ reference r) : failure (index r) = r := by
  refine Eq.trans ?_ (expand_compress r h)
  unfold failure index
  apply congrArg expand
  apply Prod.ext <;> apply Fin.ext <;> simp only <;> omega

theorem index_failure (i : Fin 65536) : index (failure i) = i := by
  apply Fin.ext
  simp only [index, failure, compress_expand]
  omega

theorem enumerated (r : Row) :
    paired r ≠ reference r ↔ ∃ i : Fin 65536, failure i = r ∧ ∀ j, failure j = r → j = i := by
  constructor
  · intro h
    exact ⟨index r, failure_index r h, fun j hj => by rw [← hj, index_failure]⟩
  · rintro ⟨i, rfl, _⟩
    exact expansion_flips _

example : paired ⟨255,255,127,0⟩ = 0 := by decide
example : paired ⟨255,255,128,0⟩ = 1 := by decide
example : reference ⟨255,255,128,0⟩ = 0 := by decide

end Handoff

#print axioms Handoff.enumerated
#print axioms Handoff.recovered
#print axioms Handoff.direction
