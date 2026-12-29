import Batch

/-!
An independent Lean description of the synthetic MXFP4 checkpoint.
The probes compute in the kernel from the nibble codes, E8M0 scales
and BF16 bias. No precomputed response table is assumed.
-/
namespace Fixture
open ModelConversion

abbrev shape : Shape := ⟨3,3,5⟩

def pair (p : shape.SrcBlock × Fin 16) : UInt8 :=
  let n := 2 * (p.1.1.val + 1) + 3 * p.1.2.1.val + p.1.2.2.val + 2 * p.2.val
  UInt8.ofNat (n % 16 + 16 * ((n + 1) % 16))

def scale (p : shape.SrcBlock) : UInt8 :=
  UInt8.ofNat (126 + (p.1.val + 2 * p.2.1.val + p.2.2.val) % 3)

def offset (p : shape.SrcBias × Fin 2) : UInt8 :=
  let b := 0x3e80 + 16 * (6 * p.1.1.val + p.1.2.val)
  UInt8.ofNat (if p.2.val = 0 then b else b / 256)

def source : Source shape :=
  ⟨shape.sourceBlockLayout.write pair, shape.sourceScaleLayout.write scale,
   shape.sourceBiasLayout.write offset⟩

theorem valid : source.Valid := by
  constructor
  · intro x hx
    have h := congrArg UInt8.toNat hx
    simp [Source.scale, source, scale] at h
    omega
  · intro x hx
    have he : x.1.val < 3 := x.1.isLt
    have hr : x.2.val < 6 := x.2.isLt
    simp [Source.biasExp, Source.offset, source, offset, exponent] at hx
    omega

theorem accepted : audit source source.pack = none := (pack_accepted source).mpr valid

def input : ModelConversion.Vector := fun g j => (↑((g * 32 + j.val) % 251) : Int) - 125
def response (e : Fin 3) := source.affine (e, 3) input

theorem weights (e : Fin 3) : source.weights (e,3) =
    fun g j => if h : g < 5 then
      weight (pair ((e,3,⟨g,h⟩),byteOf j)) (scale (e,3,⟨g,h⟩)) j
    else 0 := by
  funext g j
  simp only [Source.weights, Source.payload, Source.scale, source, Layout.read_write]

set_option maxRecDepth 8192
set_option maxHeartbeats 1800000

theorem probe0 : response 0 = 15627 * 2^128 := by
  simp only [response, Source.affine, weights]
  simp only [Source.offset, source, Layout.read_write]
  decide +kernel

theorem probe1 : response 1 = -23022 * 2^128 := by
  simp only [response, Source.affine, weights]
  simp only [Source.offset, source, Layout.read_write]
  decide +kernel

theorem probe2 : response 2 = -41186 * 2^128 := by
  simp only [response, Source.affine, weights]
  simp only [Source.offset, source, Layout.read_write]
  decide +kernel

/-- Each tick here is 1/32 in real units, or 2^128 model-conversion ticks. -/
def value : Nat → Int
  | 0 => 15627
  | 1 => -23022
  | 2 => -41186
  | _ => 0

theorem affine_table (e : Fin 3) :
    response e = value e.val * 2^128 := by
  have cases : e = 0 ∨ e = 1 ∨ e = 2 := by omega
  rcases cases with rfl | rfl | rfl
  · exact probe0
  · exact probe1
  · exact probe2

open Handoff

/-- The output changes on precisely the same inputs as the selected expert.
    The affine responses of experts 0 and 1 even have opposite signs. -/
theorem output_changes (r : Row) :
    value (paired r) ≠ value (reference r) ↔
    (r.a.val + r.b.val = 509 ∧ 192 ≤ r.c.val) ∨
    (r.a.val + r.b.val = 510 ∧ 128 ≤ r.c.val) := by
  rw [← flip_iff]
  constructor
  · exact fun h eq => h (congrArg value eq)
  · intro h
    rw [(direction r h).1, (direction r h).2]
    decide

/-- Sum the responses over any accepted physical grid, with unit gates. -/
theorem checked_output {cap : Nat} (t : Target shape) (ok : audit source t = none)
    (rows : List Row) (grid : Moe.Grid)
    (good : Moe.check 3 cap (selected rows) grid = true) :
    Moe.combine (targetValues t 3 (fun _ => input) (fun _ _ => 1)) grid rows.length =
      Moe.reference (fun _ e => value e * 2^128) (selected rows) := by
  have vals : targetValues t 3 (fun _ => input) (fun _ _ => 1) =
      fun _ e => value e * 2^128 := by
    funext i e
    simp only [targetValues, Int.one_mul]
    split
    · rename_i h
      rw [((audit_iff _ _).mp ok).2.affine]
      exact affine_table ⟨e,h⟩
    · rename_i h
      match e with
      | 0 | 1 | 2 => omega
      | n+3 => simp [value]
  rw [vals]
  simpa only [selected, List.length_map] using Moe.combine_eq good (fun _ e => value e * 2^128)

end Fixture
#print axioms Fixture.accepted
#print axioms Fixture.output_changes
#print axioms Fixture.checked_output
