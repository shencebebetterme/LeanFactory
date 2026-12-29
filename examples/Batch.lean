import Bridge
import Moe.Combine

/-!
# From independent pairings to an entire dispatch

The counterexample uses one lane order. Once repaired, the order may be
different in each dot product, and worker rows may contain padding or be
reordered in any way that passes the MoE grid checker.
-/

namespace Handoff
open DeploymentAudit

/-- Each dot product may use a different permutation. -/
structure Order where
  rearrange : List Lane → List Lane
  valid : ∀ xs, (rearrange xs).Perm xs

def Order.dot (o : Order) (xs : List Lane) : Int := run 0 (o.rearrange xs)

theorem Order.exact (o : Order) (xs : List Lane) (v : Valid xs) (c : Clean (xs.map Prod.snd)) :
    o.dot xs = exactDot 0 xs := scheduled v c (o.valid xs) _

def after (orders : Fin 4 → Order) (r : Row) : Moe.Score :=
  scores ((orders 0).dot (lanes r 64 64 0 0) + (orders 1).dot [(r.a.val,63), (r.b.val,63)])
    ((orders 2).dot (lanes r 64 64 1 0)) ((orders 3).dot (lanes r 0 0 0 1))

theorem independent_orders (orders : Fin 4 → Order) (r : Row) :
    after orders r = project r (exactDot 0) := by
  unfold after project
  rw [Order.exact, Order.exact, Order.exact, Order.exact]
  · congr 1
    simp [exactDot, lanes]
    omega
  all_goals
    simp [Valid, lanes, U8, S8, Clean, Bound]
    all_goals omega

def logits (f : Row → Moe.Score) (rows : List Row) : Moe.Matrix :=
  rows.map fun r => [f r 0, f r 1, f r 2]

def gold (r : Row) := project r (exactDot 0)

def selected (rows : List Row) : Moe.Selection := rows.map fun r => [reference r]

theorem route_eq (rows : List Row) :
    Moe.route 3 1 (logits gold rows) = selected rows := by
  simp only [Moe.route, logits, selected, List.map_map, Function.comp_def]
  apply List.map_congr_left
  intro r _
  rw [gold, wide_eq]
  have same : Moe.lookup [wide r, second r, r.d.val] =
      scores (wide r) (second r) r.d.val := by
    funext i
    match i with
    | 0 | 1 | 2 | _ + 3 => rfl
  change Moe.top 3 1 (Moe.lookup [wide r, second r, r.d.val]) = _
  rw [same]
  exact winner (wide r) (second r) r.d.val

open ModelConversion

/-- Arbitrary integer gates are fixed across the comparison. Inputs can
    differ between tokens. Values are in model-conversion ticks (2⁻¹³³). -/
def sourceValues {w g : Nat} (a : Source ⟨3,w,g⟩) (j : Fin (w * 2))
    (v : Nat → ModelConversion.Vector) (gate : Moe.Value) : Moe.Value := fun i e =>
  if h : e < 3 then gate i e * a.affine (⟨e,h⟩,j) (v i) else 0

def targetValues {w g : Nat} (t : Target ⟨3,w,g⟩) (j : Fin (w * 2))
    (v : Nat → ModelConversion.Vector) (gate : Moe.Value) : Moe.Value := fun i e =>
  if h : e < 3 then
    gate i e * t.affine ((Shape.mk 3 w g).liveBias (⟨e,h⟩,j)) (v i)
  else 0

theorem batch_consistent {w g cap : Nat} {a : Source ⟨3,w,g⟩} {t : Target ⟨3,w,g⟩}
    (ok : audit a t = none) (j : Fin (w * 2)) (v : Nat → ModelConversion.Vector)
    (gate : Moe.Value) (orders : Row → Fin 4 → Order) (rows : List Row) (grid : Moe.Grid)
    (valid : Moe.check 3 cap (Moe.route 3 1 (logits (fun r => after (orders r) r) rows)) grid = true) :
    Moe.combine (targetValues t j v gate) grid rows.length =
      Moe.reference (sourceValues a j v gate) (selected rows) := by
  have heq : targetValues t j v gate = sourceValues a j v gate := by
    funext i e
    simp only [targetValues, sourceValues]
    split
    · rw [((audit_iff _ _).mp ok).2.affine]
    · rfl
  have same : (fun r => after (orders r) r) = gold := funext fun r => independent_orders _ r
  rw [same, route_eq] at valid
  rw [heq]
  simpa only [selected, List.length_map] using Moe.combine_eq valid (sourceValues a j v gate)

end Handoff

#print axioms Handoff.independent_orders
#print axioms Handoff.batch_consistent
