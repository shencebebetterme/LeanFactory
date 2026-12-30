import Gate

/-!
Consistency of the keys present in a batch alone permits disjoint layer sets.
A rollout across backends must measure every expected key in every required
backend. The reference is derived from the first fresh observation and checked
against the owner's model, version pair, layer count and backend list.
-/
namespace Acceptance.Replicas

deriving instance DecidableEq for Acceptance.Fact

structure Order where
  model : Nat
  first : Nat
  last : Nat
  layers : Nat
  labels : List Nat

def Order.keys (d : Order) : List Key :=
  [d.first, d.last].flatMap fun v =>
    (List.range d.layers).map fun i => ⟨0, d.model, i, v⟩

def key : Fact → Key
  | .release m i v _ => ⟨0, m, i, v⟩
  | _ => ⟨1, 0, 0, 0⟩

def reference (xs : List Observation) : List Fact :=
  match xs with
  | [] => []
  | x :: _ => x.facts

structure Aligned (d : Order) (xs : List Observation) : Prop where
  multiple : 2 ≤ d.labels.length
  increasing : d.first < d.last
  nonempty : 0 < d.layers
  labels : xs.map (fun o => o.required.label) = d.labels
  full : (reference xs).map key = d.keys
  unique : d.keys.Nodup
  same : ∀ o ∈ xs, o.facts = reference xs

def aligned (d : Order) (xs : List Observation) : Bool :=
  decide (2 ≤ d.labels.length) && decide (d.first < d.last) && decide (0 < d.layers) &&
    decide (xs.map (fun o => o.required.label) = d.labels) &&
    decide ((reference xs).map key = d.keys) && decide d.keys.Nodup &&
    xs.all (fun o => decide (o.facts = reference xs))

theorem aligned_iff (d : Order) (xs : List Observation) :
    aligned d xs = true ↔ Aligned d xs := by
  simp only [aligned, Bool.and_eq_true, decide_eq_true_eq, List.all_eq_true]
  exact ⟨fun ⟨⟨⟨⟨⟨⟨m, i⟩, n⟩, l⟩, f⟩, u⟩, s⟩ => ⟨m, i, n, l, f, u, s⟩,
    fun h => ⟨⟨⟨⟨⟨⟨h.multiple, h.increasing⟩, h.nonempty⟩, h.labels⟩, h.full⟩,
      h.unique⟩, h.same⟩⟩

def Approved (d : Order) (plan : List Requirement) (xs : List Observation) : Prop :=
  Safe plan xs ∧ Aligned d xs

variable {d : Order} {plan : List Requirement} {xs : List Observation}

theorem Approved.common (h : Approved d plan xs) (v i : Nat)
    (version : v = d.first ∨ v = d.last) (layer : i < d.layers) :
    ∃ w, ∀ o ∈ xs, Fact.release d.model i v w ∈ o.facts := by
  have mem : (⟨0, d.model, i, v⟩ : Key) ∈ (reference xs).map key := by
    rw [h.2.full]
    apply List.mem_flatMap.mpr
    exact ⟨v, by simp [version], List.mem_map.mpr ⟨i, List.mem_range.mpr layer, rfl⟩⟩
  obtain ⟨f, hf, eq⟩ := List.mem_map.mp mem
  cases f with
  | release m j v' w =>
    simp only [key, Key.mk.injEq, true_and] at eq
    obtain ⟨rfl, rfl, rfl⟩ := eq
    exact ⟨w, fun o ho => (h.2.same o ho).symm ▸ hf⟩
  | _ => simp [key] at eq

theorem Approved.inEveryProfile (h : Approved d plan xs)
    (who : Nat) (member : who ∈ d.labels) :
    ∃ o ∈ xs, o.required.label = who ∧ o.status = .accepted ∧
      o.facts = reference xs ∧ (o.facts.map key).Nodup := by
  rw [← h.2.labels] at member
  obtain ⟨o, ho, eq⟩ := List.mem_map.mp member
  refine ⟨o, ho, eq, (h.1.1.2.2.2 o ho).1, h.2.same o ho, ?_⟩
  rw [h.2.same o ho, h.2.full]
  exact h.2.unique

theorem mismatch (bad : aligned d xs = false) : ¬ Approved d plan xs := by
  intro h
  have good := (aligned_iff _ _).mpr h.2
  simp [good] at bad

/-- A missing key counts as a gap, including the first missing trailing layer. -/
def keyAt (xs : List Observation) (backend index : Nat) : Option Key :=
  ((xs[backend]?.map (fun o => o.facts.map key)).getD [])[index]?

theorem gap {backend index : Nat} (valid : backend < xs.length)
    (bad : keyAt xs backend index ≠ d.keys[index]?) : ¬ Approved d plan xs := by
  intro h
  apply bad
  simp only [keyAt, List.getElem?_eq_getElem valid, Option.map_some, Option.getD_some,
    h.2.same xs[backend] (List.getElem_mem valid), h.2.full]

end Acceptance.Replicas
