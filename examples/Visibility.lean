import VisibilityRecords

/- When can a page hide an invalid Iceberg scan? Re-slice two *fixed*
   ordered observations. Changing a limit at an engine can change its plan,
   so this result makes no assumption about a future optimizer. -/
namespace Visibility

open Iceberg

/-- Number of equal elements before the first mismatch or exhaustion. -/
def shared {α : Type} [DecidableEq α] : List α → List α → Nat
  | x :: xs, y :: ys => if x = y then (shared xs ys).succ else 0
  | _, _ => 0

theorem same_prefix {α : Type} [DecidableEq α] (xs ys : List α) (n : Nat) :
    xs.take n = ys.take n ↔ xs = ys ∨ n ≤ shared xs ys := by
  induction xs generalizing ys n with
  | nil => cases ys <;> cases n <;> simp [shared]
  | cons x xs ih =>
    cases ys with
    | nil => cases n <;> simp [shared]
    | cons y ys =>
      by_cases h : x = y
      · subst y
        cases n <;> simp [shared, ih]
      · cases n <;> simp [shared, h]

/-- Exact blind spot of any row projection, including one that drops all
    differing fields. The right edge can extend to every page size. -/
theorem hidden_iff {α β : Type} [DecidableEq α] [DecidableEq β]
    (project : α → β) (xs ys : List α) (n : Nat) :
    (xs.take n ≠ ys.take n ∧ (xs.take n).map project = (ys.take n).map project) ↔
    xs ≠ ys ∧ shared xs ys < n ∧
      (xs.map project = ys.map project ∨ n ≤ shared (xs.map project) (ys.map project)) := by
  simp only [List.map_take, ne_eq, same_prefix, not_or, Nat.not_le, and_assoc]

/-- A page that agrees on *every field* can coexist with a known omitted
    deletion, even at nonzero length. No choice of projected fields helps. -/
theorem first_row :
    Valid First.Compare.old ∧ ¬ Valid First.Compare.newRun ∧
    First.Compare.old.limit = 1 ∧ First.Compare.old.page = First.Compare.newRun.page ∧
    ¬ First.Compare.old.outcome.Perm First.Compare.newRun.outcome := by
  have obs := First.Compare.observations
  refine ⟨First.Before.Replay.result, First.After.Replay.refuted, by decide +kernel,
    beq_iff_eq.mp obs.2.1, ?_⟩
  intro same
  exact Bool.false_ne_true (obs.1.symm.trans (List.isPerm_iff.mpr same))

/-- All four lists used below are the recorded physical-order outcomes.
    For each query the tasks reproduce the observed rows, while the
    independent reference agrees with the full snapshot answer. -/
theorem ordered_sources :
    First.Compare.old.outcome = First.Compare.old.answer ∧
    First.Compare.newRun.outcome =
      First.Compare.newRun.planned.filter First.Compare.newRun.suffix ∧
    Ties.Compare.old.outcome = Ties.Compare.old.answer ∧
    Ties.Compare.newRun.outcome =
      Ties.Compare.newRun.planned.filter Ties.Compare.newRun.suffix := by
  decide +kernel

def Agreement (a b : Trace) (n : Nat) (rows values : Nat) : Prop :=
  (a.outcome.take n = b.outcome.take n ↔ n ≤ rows) ∧
  ((a.outcome.take n).map Row.key = (b.outcome.take n).map Row.key ↔ n ≤ rows) ∧
  ((a.outcome.take n).map Row.amount = (b.outcome.take n).map Row.amount ↔ n ≤ values)

theorem bounds {a b : Trace} {rows values : Nat}
    (different : a.outcome ≠ b.outcome)
    (keys : a.outcome.map Row.key ≠ b.outcome.map Row.key)
    (unequal : a.outcome.map Row.amount ≠ b.outcome.map Row.amount)
    (r : shared a.outcome b.outcome = rows)
    (k : shared (a.outcome.map Row.key) (b.outcome.map Row.key) = rows)
    (v : shared (a.outcome.map Row.amount) (b.outcome.map Row.amount) = values) (n : Nat) :
    Agreement a b n rows values := by
  simp only [Agreement, List.map_take, same_prefix, different, keys, unequal, r, k, v, false_or, and_self]

/-- amount ≥ 0. The first physical row is right. From page lengths two
    through three, only the amount sequence still agrees. -/
theorem low_threshold (n : Nat) :
    Agreement First.Compare.old First.Compare.newRun n 1 3 :=
  by apply bounds <;> decide +kernel

/-- amount ≥ 7. Even a single row reveals the wrong physical key, but
    the sequence of equal amounts cannot reveal it until length four. -/
theorem repeated_eights (n : Nat) :
    Agreement Ties.Compare.old Ties.Compare.newRun n 0 3 :=
  by apply bounds <;> decide +kernel

end Visibility
