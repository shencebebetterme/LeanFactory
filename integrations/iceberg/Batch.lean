import Iceberg.Upgrade

/-!
Each approved query needs both named readers on the requested frozen inventory.
Missing evidence differs from a completed scan of zero rows. Concrete trials use
the per-reader proofs of Iceberg.Upgrade.Valid or its negation.
-/

namespace Iceberg.Batch
open Iceberg.Upgrade

structure Binding where
  table : Nat
  snapshotId : Nat
  metadata : Nat
  inventory : Nat
  query : Nat

structure Reader where
  engine : Nat
  version : Nat

structure Request where
  name : Nat
  binding : Binding
  before : Reader
  after : Reader

structure Reading where
  binding : Binding
  reader : Reader
  rows : List Row

inductive Outcome
  | accepted | pending | refuted
  deriving DecidableEq

structure Trial where
  request : Request
  binding : Binding
  frozen : Snapshot
  baseline : Reading
  candidate : Option Reading
  outcome : Outcome

def Aligned (t : Trial) : Prop :=
  t.binding = t.request.binding ∧ t.baseline.binding = t.binding ∧
  t.baseline.reader = t.request.before ∧
  match t.candidate with
  | none => True
  | some c => c.binding = t.binding ∧ c.reader = t.request.after

def Complete (t : Trial) : Prop :=
  Valid t.frozen t.baseline.rows ∧
  ∃ c, t.candidate = some c ∧ Valid t.frozen c.rows

def Mismatch (t : Trial) : Prop :=
  (¬ Valid t.frozen t.baseline.rows) ∨
  ∃ c, t.candidate = some c ∧ ¬ Valid t.frozen c.rows

def Certified (t : Trial) : Prop :=
  Aligned t ∧ match t.outcome with
  | .accepted => Complete t
  | .pending => Valid t.frozen t.baseline.rows ∧ t.candidate = none
  | .refuted => Mismatch t

structure Checked (plan : List Request) (xs : List Trial) : Prop where
  nonempty : plan ≠ []
  distinct : (plan.map Request.name).Nodup
  ordered : xs.map Trial.request = plan
  verified : ∀ t ∈ xs, Certified t

def decision (xs : List Trial) : Outcome :=
  if .refuted ∈ xs.map Trial.outcome then .refuted
  else if .pending ∈ xs.map Trial.outcome then .pending
  else .accepted

def Approved (plan : List Request) (xs : List Trial) : Prop :=
  Checked plan xs ∧ ∀ t ∈ xs, Complete t

variable {t : Trial} {xs : List Trial} {plan : List Request}

theorem Mismatch.incomplete (bad : Mismatch t) : ¬ Complete t := by
  rintro ⟨base, c, h, ok⟩
  rcases bad with wrong | ⟨d, j, wrong⟩
  · exact wrong base
  · cases Option.some.inj (j.symm.trans h)
    exact wrong ok

theorem missing (h : t.candidate = none) : ¬ Complete t := by
  rintro ⟨_, c, h', _⟩
  simp [h] at h'

theorem Certified.mismatch (h : Certified t) (v : t.outcome = .refuted) : Mismatch t := by
  simpa [v] using h.2

theorem Certified.absent (h : Certified t) (v : t.outcome = .pending) :
    Valid t.frozen t.baseline.rows ∧ t.candidate = none := by
  simpa [v] using h.2

theorem Certified.pass (h : Certified t) : t.outcome = .accepted ↔ Complete t := by
  constructor
  · intro e
    simpa [e] using h.2
  · intro ok
    cases e : t.outcome with
    | accepted => rfl
    | pending => exact (missing (h.absent e).2 ok).elim
    | refuted => exact ((h.mismatch e).incomplete ok).elim

theorem Certified.agreement (h : Certified t) (ok : Complete t) :
    ∃ c, t.candidate = some c ∧ c.binding = t.request.binding ∧ c.reader = t.request.after ∧
      Valid t.frozen c.rows ∧ t.baseline.rows.Perm c.rows := by
  obtain ⟨base, c, present, good⟩ := ok
  have bound : c.binding = t.binding ∧ c.reader = t.request.after := by
    simpa [present] using h.1.2.2.2
  exact ⟨c, present, bound.1.trans h.1.1, bound.2, good, base.compare good⟩

theorem Checked.covers (h : Checked plan xs) {r : Request} (mem : r ∈ plan) :
    ∃ t ∈ xs, t.request = r :=
  List.mem_map.mp (h.ordered.symm ▸ mem : r ∈ xs.map Trial.request)

theorem Checked.once (h : Checked plan xs) : (xs.map (fun t => t.request.name)).Nodup := by
  simpa [List.map_map, Function.comp_def] using
    (h.ordered.symm ▸ h.distinct : ((xs.map Trial.request).map Request.name).Nodup)

theorem Checked.refusal (h : Checked plan xs) (state : decision xs = .refuted) :
    ∃ t ∈ xs, Mismatch t := by
  have hit : Outcome.refuted ∈ xs.map Trial.outcome := by
    unfold decision at state
    split at state
    · assumption
    · split at state <;> contradiction
  obtain ⟨t, mem, e⟩ := List.mem_map.mp hit
  exact ⟨t, mem, (h.verified t mem).mismatch e⟩

theorem Checked.waiting (h : Checked plan xs) (state : decision xs = .pending) :
    (∃ t ∈ xs, Valid t.frozen t.baseline.rows ∧ t.candidate = none) ∧
    ∀ t ∈ xs, ¬ Mismatch t := by
  unfold decision at state
  split at state
  · contradiction
  · rename_i noneBad
    split at state
    · rename_i hit
      obtain ⟨a, mem, e⟩ := List.mem_map.mp hit
      refine ⟨⟨a, mem, (h.verified a mem).absent e⟩, ?_⟩
      intro t member bad
      have cert := h.verified t member
      cases e : t.outcome with
      | accepted => exact bad.incomplete (cert.pass.mp e)
      | refuted => exact noneBad (List.mem_map.mpr ⟨t, member, e⟩)
      | pending =>
        obtain ⟨base, absent⟩ := cert.absent e
        rcases bad with wrong | ⟨c, someC, _⟩
        · exact wrong base
        · simp [absent] at someC
    · contradiction

theorem Checked.exact (h : Checked plan xs) :
    decision xs = .accepted ↔ Approved plan xs := by
  constructor
  · intro ok
    refine ⟨h, fun t m => (h.verified t m).pass.mp ?_⟩
    unfold decision at ok
    split at ok
    · contradiction
    · rename_i nr
      split at ok
      · contradiction
      · rename_i np
        cases e : t.outcome with
        | accepted => rfl
        | pending => exact (np (List.mem_map.mpr ⟨t, m, e⟩)).elim
        | refuted => exact (nr (List.mem_map.mpr ⟨t, m, e⟩)).elim
  · intro ok
    cases e : decision xs with
    | accepted => rfl
    | pending =>
      obtain ⟨t, m, _, absent⟩ := (h.waiting e).1
      exact (missing absent (ok.2 t m)).elim
    | refuted =>
      obtain ⟨t, m, bad⟩ := h.refusal e
      exact (bad.incomplete (ok.2 t m)).elim

theorem Approved.everyReader (ok : Approved plan xs) (r : Request) (m : r ∈ plan) :
    ∃ t ∈ xs, t.request = r ∧ t.binding = r.binding ∧
      t.baseline.binding = r.binding ∧ t.baseline.reader = r.before ∧
      Valid t.frozen t.baseline.rows ∧ ∃ c, t.candidate = some c ∧
        c.binding = r.binding ∧ c.reader = r.after ∧ Valid t.frozen c.rows ∧
        t.baseline.rows.Perm c.rows := by
  obtain ⟨t, mem, rfl⟩ := ok.1.covers m
  have cert := ok.1.verified t mem
  have all := ok.2 t mem
  exact ⟨t, mem, rfl, cert.1.1, cert.1.2.1.trans cert.1.1, cert.1.2.2.1, all.1, cert.agreement all⟩

theorem verifiedNil : ∀ t ∈ ([] : List Trial), Certified t := by simp

theorem verifiedCons (x : Certified t) (more : ∀ a ∈ xs, Certified a) :
    ∀ a ∈ t :: xs, Certified a := by
  intro a mem
  rcases List.mem_cons.mp mem with rfl | rest
  · exact x
  · exact more a rest

end Iceberg.Batch
