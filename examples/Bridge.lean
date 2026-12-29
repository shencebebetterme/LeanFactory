import Handoff
import DeploymentAudit.Kernel
import Moe.Ranking
import DLPack.Layout
import ModelConversion.Meaning

/-!
Join four pinned libraries. The simplification from each four-lane dot product to
a three-score decision uses the same i16 clipping and tie order as the libraries.
-/
namespace Handoff
open DeploymentAudit

def scores (x y z : Int) : Moe.Score
  | 0 => x
  | 1 => y
  | 2 => z
  | _ => 0

theorem winner (x y z : Int) : Moe.top 3 1 (scores x y z) = [pick x y z] := by
  let s := scores x y z
  obtain ⟨i, e⟩ := List.length_eq_one_iff.mp (show (Moe.top 3 1 s).length = 1 from Moe.top_length 3 1 s)
  have hi : i ∈ Moe.top 3 1 s := by rw [e]; simp
  have limit := Moe.top_bound hi
  change Moe.top 3 1 s = _
  rw [e]
  by_cases h : i = pick x y z
  · rw [h]
  have hp : pick x y z ∈ Moe.rest 3 1 s := by
    apply Moe.rest_spec.mpr
    constructor
    · unfold pick
      repeat' first | split | omega
    · rw [e]
      simpa using Ne.symm h
  have prior := Moe.frontier hi hp
  have : i = 0 ∨ i = 1 ∨ i = 2 := by omega
  exfalso
  unfold Moe.Prior Moe.Before s at prior
  unfold pick at prior h
  rcases this with rfl | rfl | rfl
  all_goals
    by_cases hx : x ≥ y ∧ x ≥ z <;> by_cases hy : y ≥ z <;>
      simp [hx, hy, scores] at prior h <;> omega

def lanes (r : Row) (a b c d : Int) : List Lane :=
  [(r.a.val, a), (r.b.val, b), (r.c.val, c), (r.d.val, d)]

def project (r : Row) (f : List Lane → Int) : Moe.Score :=
  scores (f (lanes r 127 127 0 0)) (f (lanes r 64 64 1 0)) (f (lanes r 0 0 0 1))

def repaired (r : Row) : Moe.Score :=
  scores (run 0 (lanes r 64 64 0 0) + run 0 [(r.a.val, 63), (r.b.val, 63)])
    (run 0 (lanes r 64 64 1 0)) (run 0 (lanes r 0 0 0 1))

theorem wide_eq (r : Row) :
    project r (exactDot 0) = scores (wide r) (second r) r.d.val := by
  unfold project
  congr 1 <;> simp [exactDot, lanes, wide, second] <;> omega

theorem paired_eq (r : Row) :
    project r (run 0) = scores (clipped r) (second r) r.d.val := by
  unfold project
  congr 1 <;> simp [lanes, run, compensation, terms, product, sat, clipped, wide, second] <;> omega

theorem all_repaired (r : Row) : repaired r = project r (exactDot 0) := by
  rw [wide_eq]
  unfold repaired
  congr 1 <;> simp [lanes, run, compensation, terms, product, sat, wide, second] <;> omega

theorem failure_set (r : Row) :
    Moe.top 3 1 (project r (run 0)) ≠ Moe.top 3 1 (project r (exactDot 0)) ↔
      ∃ z, expand z = r ∧ ∀ w, expand w = r → w = z := by
  rw [paired_eq, wide_eq, winner, winner, ← exactly]
  simp [reference, paired]

open ModelConversion

/-- A DLPack view of the padded scale array. Offsets start at its first byte. -/
def scales (s : Shape) : DLPack.View :=
  ⟨[⟨s.experts, ↑(s.rowTiles * s.colTiles * 512)⟩, ⟨s.rowTiles, ↑(s.colTiles * 512)⟩,
    ⟨s.colTiles, 512⟩, ⟨32, 16⟩, ⟨4, 4⟩, ⟨4, 1⟩], 0, 1⟩

def coord {s : Shape} (p : s.DstBlock) : DLPack.Coord :=
  [p.1.val, p.2.1.val / 128, p.2.2.val / 4, p.2.1.val % 32,
   p.2.1.val / 32 % 4, p.2.2.val % 4]

theorem legal {s : Shape} (p : s.DstBlock) : DLPack.fits (scales s).axes (coord p) := by
  have hr : p.2.1.val < s.rowTiles * 128 := p.2.1.isLt
  have hc : p.2.2.val < s.colTiles * 4 := p.2.2.isLt
  simp [scales, DLPack.fits, coord]
  omega

theorem scale_address {s : Shape} (p : s.DstBlock) :
    (scales s).address (coord p) = ↑(s.targetScaleLayout.slot p).val := by
  have h : p.2.1.val % 128 / 32 = p.2.1.val / 32 % 4 := by omega
  simp [coord, scales, DLPack.View.address, DLPack.displacement, Shape.targetScaleLayout,
    Layout.axes, Layout.join, Layout.split, Layout.linear, tiled, tile, h, Int.add_mul]
  ac_rfl


theorem scale_inside {s : Shape} (p : s.DstBlock) :
    (scales s).Inside s.targetScales (coord p) := by
  unfold DLPack.View.Inside
  rw [scale_address]
  change 0 ≤ (↑(s.targetScaleLayout.slot p).val : Int) ∧
    ↑(s.targetScaleLayout.slot p).val + ↑(1 : Nat) ≤ (s.targetScales : Int)
  have h : (s.targetScaleLayout.slot p).val < s.targetScales := (s.targetScaleLayout.slot p).isLt
  omega

def scaleIndex {s : Shape} (p : s.DstBlock) : Fin s.targetScales :=
  ⟨((scales s).address (coord p)).toNat, by
    rw [scale_address, Int.toNat_natCast]
    exact (s.targetScaleLayout.slot p).isLt⟩

theorem read_scale {s : Shape} {a : Source s} {t : Target s} (h : audit a t = none)
    (x : s.SrcBlock) : t.scales.get (scaleIndex (s.live x)) = a.scale x := by
  rw [show scaleIndex (s.live x) = s.targetScaleLayout.slot (s.live x) by
       apply Fin.ext
       simp only [scaleIndex, scale_address, Int.toNat_natCast]]
  exact ((audit_iff _ _).mp h).2.scale x

/-- The repaired pairwise router selects the reference expert. For every
    row of that expert, the packed affine result and all scale reads agree
    with the checkpoint. Inputs are exact block vectors with integer lanes. -/
theorem end_to_end {w g : Nat} {a : Source ⟨3,w,g⟩} {t : Target ⟨3,w,g⟩}
    (ok : audit a t = none) (r : Row) (j : Fin (w * 2)) (v : ModelConversion.Vector) :
    ∃ e : Fin 3,
      Moe.top 3 1 (repaired r) = [e.val] ∧
      Moe.top 3 1 (project r (exactDot 0)) = [e.val] ∧
      t.affine ((Shape.mk 3 w g).liveBias (e,j)) v = a.affine (e,j) v ∧
      ∀ i : Fin g, t.scales.get (scaleIndex ((Shape.mk 3 w g).live (e,j,i))) = a.scale (e,j,i) := by
  rw [all_repaired, wide_eq, winner]
  have he : reference r < 3 := by
    unfold reference pick
    repeat' first | split | omega
  exact ⟨⟨reference r, he⟩, rfl, rfl, ((audit_iff _ _).mp ok).2.affine _ _, fun _ => read_scale ok _⟩

end Handoff

#print axioms Handoff.failure_set
#print axioms Handoff.legal
#print axioms Handoff.scale_inside
#print axioms Handoff.end_to_end
