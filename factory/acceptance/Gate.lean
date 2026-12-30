import Std

/-!
A review plan specifies an ordered set of required checks. Each freshly
verified observation supplies its input identity, local disposition and
typed facts. This module proves what follows from those observations.
The binding of bytes to numbers, the capture process and the local
verification of each observation are separate obligations.
-/
namespace Acceptance

inductive Family where
  | rollout | iceberg | credit
  deriving DecidableEq, BEq, ReflBEq, LawfulBEq

inductive Status where
  | accepted | refuted | pending
  deriving DecidableEq, BEq, ReflBEq, LawfulBEq

structure Requirement where
  label : Nat
  family : Family
  input : Nat
  deriving DecidableEq, BEq, ReflBEq, LawfulBEq

inductive Fact where
  | release (model layer version weights : Nat)
  | snapshot (table snapshotId query rows : Nat)
  | credit (domain nonce chain tx logIndex : Nat)

def Fact.family : Fact → Family
  | .release .. => .rollout
  | .snapshot .. => .iceberg
  | .credit .. => .credit

structure Observation where
  required : Requirement
  evidence : Nat
  status : Status
  facts : List Fact

structure Key where
  tag : Nat
  a : Nat
  b : Nat
  c : Nat
  deriving DecidableEq, BEq, ReflBEq, LawfulBEq

/-- A reusable observation must always give the same answer.
    A consumed resource cannot occur twice, even with identical contents. -/
structure Entry where
  key : Key
  value : Option Nat

def Fact.entries : Fact → List Entry
  | .release m l v w => [⟨⟨0, m, l, v⟩, some w⟩]
  | .snapshot t s q r => [⟨⟨1, t, s, q⟩, some r⟩]
  | .credit d n c t i => [⟨⟨2, d, n, 0⟩, none⟩, ⟨⟨3, c, t, i⟩, none⟩]

def Compatible (x y : Entry) : Prop :=
  x.key = y.key → x.value.isSome = true ∧ x.value = y.value

theorem symmetric {x y : Entry} (h : Compatible x y) : Compatible y x := by
  intro e
  obtain ⟨hs, eq⟩ := h e.symm
  exact ⟨eq ▸ hs, eq.symm⟩

private def before (x y : Entry) : Bool :=
  let k := x.key
  let l := y.key
  decide (k.tag < l.tag ∨ k.tag = l.tag ∧
    (k.a < l.a ∨ k.a = l.a ∧ (k.b < l.b ∨ k.b = l.b ∧ k.c ≤ l.c)))

private theorem ordered (x y z : Entry) :
    before x y → before y z → before x z := by
  simp only [before, decide_eq_true_eq]
  omega

private theorem total (x y : Entry) : (before x y || before y x) = true := by
  simp only [before, Bool.or_eq_true, decide_eq_true_eq]
  omega

private theorem between {x y z : Entry} (left : before x y) (right : before y z)
    (same : x.key = z.key) : x.key = y.key := by
  rcases x with ⟨⟨a, b, c, d⟩, _⟩
  rcases y with ⟨⟨e, f, g, h⟩, _⟩
  simp only [before, decide_eq_true_eq, ← same] at left right
  have e1 : a = e := by omega
  have e2 : b = f := by omega
  have e3 : c = g := by omega
  have e4 : d = h := by omega
  simp [e1, e2, e3, e4]

private def adjacent : List Entry → Bool
  | x :: y :: tail => (!(x.key == y.key) || (x.value.isSome && x.value == y.value)) &&
      adjacent (y :: tail)
  | _ => true

private theorem local_iff {x y : Entry} :
    (!(x.key == y.key) || (x.value.isSome && x.value == y.value)) = true ↔ Compatible x y := by
  unfold Compatible
  by_cases h : x.key = y.key <;> simp [h]

private theorem chain_iff : ∀ xs : List Entry,
    xs.Pairwise (fun x y => before x y = true) →
    (adjacent xs = true ↔ xs.Pairwise Compatible)
  | [], _ => by simp [adjacent]
  | [_], _ => by simp [adjacent]
  | x :: y :: tail, sorted => by
    have ⟨le, rest⟩ := List.pairwise_cons.mp sorted
    rw [adjacent, Bool.and_eq_true, local_iff, chain_iff (y :: tail) rest,
        List.pairwise_cons (a := x)]
    constructor
    · rintro ⟨pair, ok⟩
      refine ⟨?_, ok⟩
      intro z hz
      rcases List.mem_cons.mp hz with rfl | hz
      · exact pair
      · intro eq
        have same := between (le y (by simp)) ((List.pairwise_cons.mp rest).1 z hz) eq
        have ⟨good, val⟩ := pair same
        exact ⟨good, val.trans (((List.pairwise_cons.mp ok).1 z hz)
          (same.symm.trans eq)).2⟩
    · exact fun h => ⟨h.1 y (by simp), h.2⟩

/- The library sort uses well-founded recursion. This structurally recursive
   implementation reduces directly in the kernel on concrete batches. -/
private def combine : Nat → List Entry → List Entry → List Entry
  | 0, a, b => a ++ b
  | _+1, [], b => b
  | _+1, a, [] => a
  | n+1, x :: a, y :: b =>
    if before x y then x :: combine n a (y :: b)
    else y :: combine n (x :: a) b

private theorem combine_eq (n : Nat) (a b : List Entry) (h : a.length + b.length ≤ n) :
    combine n a b = a.merge b before := by
  induction n generalizing a b with
  | zero =>
    have : a = [] := List.eq_nil_of_length_eq_zero (by omega)
    simp [this, combine]
  | succ n ih =>
    match a, b with
    | [], b => simp [combine]
    | _ :: a, [] => simp [combine]
    | x :: a, y :: b =>
      rw [combine, List.merge]
      simp only [List.length_cons] at h
      split <;> congr 1 <;> apply ih <;> simp only [List.length_cons] <;> omega

private def sort : Nat → List Entry → List Entry
  | 0, xs => xs
  | _+1, [] => []
  | _+1, [x] => [x]
  | n+1, x :: y :: xs =>
    let ys := x :: y :: xs
    let k := (ys.length + 1) / 2
    combine ys.length (sort n (ys.take k)) (sort n (ys.drop k))

private theorem sort_eq (n : Nat) (xs : List Entry) (h : xs.length ≤ n) :
    sort n xs = xs.mergeSort before := by
  induction n generalizing xs with
  | zero =>
    have : xs = [] := List.eq_nil_of_length_eq_zero (by omega)
    simp [this, sort]
  | succ n ih =>
    match xs with
    | [] => simp [sort]
    | [x] => simp [sort]
    | x :: y :: xs =>
      let ys := x :: y :: xs
      let k := (ys.length + 1) / 2
      have big : 2 ≤ ys.length := by simp [ys]
      have bound : ys.length ≤ n+1 := h
      have lower : (ys.drop k).length ≤ (ys.take k).length := by
        simp only [k, List.length_drop, List.length_take]; omega
      have upper : (ys.take k).length ≤ (ys.drop k).length + 1 := by
        simp only [k, List.length_drop, List.length_take]; omega
      have cut := List.mergeSort_append (le := before) _ _ lower upper
      rw [List.take_append_drop] at cut
      rw [sort]
      change combine ys.length (sort n (ys.take k)) (sort n (ys.drop k)) = ys.mergeSort before
      rw [ih _ (by simp only [List.length_take, k]; omega),
          ih _ (by simp only [List.length_drop, k]; omega), combine_eq, cut]
      simp only [List.length_mergeSort, List.length_take, List.length_drop]
      omega

/-- Sorting and checking adjacent entries implements the full all-pairs
    condition, including distant duplicates and ties on every key field. -/
def consistent (xs : List Entry) : Bool := adjacent (sort xs.length xs)

theorem consistent_iff (xs : List Entry) :
    consistent xs = true ↔ xs.Pairwise Compatible := by
  unfold consistent
  rw [sort_eq _ _ (Nat.le_refl _), chain_iff _ (List.pairwise_mergeSort ordered total xs)]
  exact (List.mergeSort_perm xs before).pairwise_iff symmetric

def entries (obs : List Observation) : List Entry :=
  obs.flatMap fun o => o.facts.flatMap Fact.entries

def Complete (plan : List Requirement) (obs : List Observation) : Prop :=
  plan ≠ [] ∧ (plan.map Requirement.label).Nodup ∧
  obs.map Observation.required = plan ∧
  ∀ o ∈ obs, o.status = .accepted ∧ o.facts ≠ [] ∧
    ∀ f ∈ o.facts, f.family = o.required.family

def Safe (plan : List Requirement) (obs : List Observation) : Prop :=
  Complete plan obs ∧ (entries obs).Pairwise Compatible

def Closed (o : Observation) : Bool :=
  o.status == .accepted && !o.facts.isEmpty && o.facts.all (·.family == o.required.family)

def allow (plan : List Requirement) (obs : List Observation) : Bool :=
  !plan.isEmpty && decide (plan.map Requirement.label).Nodup &&
    obs.map Observation.required == plan && obs.all Closed && consistent (entries obs)

theorem allow_iff (plan : List Requirement) (obs : List Observation) :
    allow plan obs = true ↔ Safe plan obs := by
  simp only [allow, Closed, Safe, Complete, Bool.and_eq_true, Bool.not_eq_true',
    List.isEmpty_eq_false_iff, decide_eq_true_eq, beq_iff_eq, List.all_eq_true,
    consistent_iff, and_assoc]

theorem required {plan : List Requirement} {obs : List Observation} (ok : allow plan obs)
    {r : Requirement} (member : r ∈ plan) :
    ∃ o ∈ obs, o.required = r ∧ o.status = .accepted ∧ o.facts ≠ [] ∧
      ∀ f ∈ o.facts, f.family = r.family := by
  obtain ⟨⟨_, _, eq, all⟩, _⟩ := (allow_iff _ _).mp ok
  obtain ⟨o, added, rfl⟩ := List.mem_map.mp (eq.symm ▸ member : r ∈ obs.map Observation.required)
  exact ⟨o, added, rfl, all o added⟩

theorem exact_once {plan : List Requirement} {obs : List Observation} (ok : allow plan obs) :
    (obs.map (fun o => o.required.label)).Nodup := by
  have h := ((allow_iff _ _).mp ok).1
  have no := h.2.1
  rw [← h.2.2.1, List.map_map] at no
  exact no

theorem rejected {plan : List Requirement} {obs : List Observation} (no : allow plan obs = false) :
    ¬ Safe plan obs := by
  rw [← allow_iff, no]
  simp

theorem incompatible {plan : List Requirement} {obs : List Observation} {x y : Entry}
    (both : [x, y].Sublist (entries obs)) (bad : ¬ Compatible x y) :
    ¬ Safe plan obs := by
  intro ok
  exact bad (List.pairwise_iff_forall_sublist.mp ok.2 both)

theorem unique_credit {plan : List Requirement} {obs : List Observation} (ok : Safe plan obs)
    {k : Key} {v : Option Nat} :
    ¬ [⟨k, none⟩, ⟨k, v⟩].Sublist (entries obs) := by
  intro h
  exact Bool.noConfusion ((List.pairwise_iff_forall_sublist.mp ok.2 h) rfl).1

theorem immutable {plan : List Requirement} {obs : List Observation} (ok : Safe plan obs)
    {k : Key} {a b : Nat} (both : [⟨k, some a⟩, ⟨k, some b⟩].Sublist (entries obs)) :
    a = b :=
  Option.some.inj ((List.pairwise_iff_forall_sublist.mp ok.2 both) rfl).2

/-- If one more tranche is appended, all cross-tranche uses are checked.
    This also detects reuse when each tranche is acceptable on its own. -/
theorem append_iff {a b : List Observation} :
    consistent (entries (a ++ b)) = true ↔
      consistent (entries a) = true ∧ consistent (entries b) = true ∧
        ∀ x ∈ entries a, ∀ y ∈ entries b, Compatible x y := by
  simp only [consistent_iff, entries, List.flatMap_append, List.pairwise_append]

def Violation (obs : List Observation) : Prop :=
  (∃ o ∈ obs, o.status = .refuted) ∨ ¬ (entries obs).Pairwise Compatible

def Waiting (plan : List Requirement) (obs : List Observation) : Prop :=
  ¬ Safe plan obs ∧ ¬ Violation obs ∧ ∃ o ∈ obs, o.status = .pending

def violation (obs : List Observation) : Bool :=
  obs.any (·.status == .refuted) || !(consistent (entries obs))

theorem violation_iff (obs : List Observation) :
    violation obs = true ↔ Violation obs := by
  simp only [violation, Violation, Bool.or_eq_true, List.any_eq_true, beq_iff_eq,
    ← consistent_iff]
  cases consistent (entries obs) <;> simp

theorem violation_blocks {plan : List Requirement} {obs : List Observation}
    (bad : Violation obs) : ¬ Safe plan obs := by
  rintro ⟨⟨_, _, _, all⟩, compatible⟩
  rcases bad with ⟨o, mem, fault⟩ | conflict
  · rw [(all o mem).1] at fault
    contradiction
  · exact conflict compatible

theorem waiting {plan : List Requirement} {obs : List Observation}
    (incomplete : obs.any (·.status == .pending) = true)
    (clean : violation obs = false) : Waiting plan obs := by
  simp only [List.any_eq_true, beq_iff_eq] at incomplete
  have h : ¬ Violation obs := by simp [← violation_iff, clean]
  refine ⟨?_, h, incomplete⟩
  rintro ⟨⟨_, _, _, all⟩, _⟩
  obtain ⟨o, mem, missing⟩ := incomplete
  rw [(all o mem).1] at missing
  contradiction

/-- The two reported offsets really are incompatible occurrences. -/
def clash (obs : List Observation) (i j : Nat) : Bool :=
  let xs := entries obs
  if h : i < j ∧ j < xs.length then
    let x := xs[i]'(Nat.lt_trans h.1 h.2)
    let y := xs[j]'h.2
    !(!(x.key == y.key) || (x.value.isSome && x.value == y.value))
  else false

theorem clash_is_violation {obs : List Observation} {i j : Nat}
    (h : clash obs i j) : Violation obs := by
  refine Or.inr ?_
  intro all
  simp only [clash] at h
  split at h
  next p =>
    have rel := List.pairwise_iff_getElem.mp all i j (Nat.lt_trans p.1 p.2) p.2 p.1
    simp [local_iff.mpr rel] at h
  contradiction

end Acceptance
