import ScanCases

/-!
Join the two decoded input columns. A common timestamp file and predicate
are enough. No selected row, fitted mask, counter or output is shared as
an assumption. Arrow supplies the independently recorded nested column.
-/
namespace Scan

open Arrow.Nested

abbrev FileRun := Parquet.Multi.Trace

def SameInput (p : FileRun) (a : Trace) : Prop :=
  a.groups.map (List.map (Option.map Int.ofNat)) = p.groups.map Parquet.Multi.Chunk.values ∧
  Int.ofNat a.query.beforeUs = p.query.beforeUs ∧ Int.ofNat a.query.atUs = p.query.atUs

/-- Nonnegative microseconds and SQL WHERE, including null. -/
theorem agrees (q : Parquet.Multi.Query) (s : Query)
    (early : Int.ofNat s.beforeUs = q.beforeUs) (time : Int.ofNat s.atUs = q.atUs)
    (ts : Stamp) :
    (s.eval ts == some true) =
      Parquet.selected q.predicate (ts.map Int.ofNat) := by
  cases ts with
  | none => rfl
  | some t =>
    have before : Int.ofNat t < q.beforeUs ↔ t < s.beforeUs := by
      rw [← early]
      exact Int.ofNat_lt
    have atTime : Int.ofNat t % 86400000000 = q.atUs ↔ t % 86400000000 = s.atUs := by
      rw [← time]
      change (Int.ofNat (t % 86400000000) = Int.ofNat s.atUs) ↔ _
      exact Int.ofNat_inj
    by_cases h : t < s.beforeUs <;> by_cases k : t % 86400000000 = s.atUs <;>
      simp only [Query.eval, Parquet.selected, Parquet.Multi.Query.predicate, Parquet.Multi.Query.raw,
        Parquet.Multi.Query.time, Parquet.eval, Parquet.combine, Parquet.test, Parquet.applyView,
        Option.map_some, before, atTime, h, k] <;> decide

theorem reference_ids {p : FileRun} {a : Trace}
    (same : SameInput p a) (writes : Writeback a) :
    a.selected.map Origin.file = p.expected := by
  rw [writes.file_filter, Parquet.Multi.Trace.expected, Parquet.Multi.Trace.reference,
    Parquet.Multi.select, Parquet.Multi.number, List.flatMap_def, ← same.1, ← List.map_flatten,
    List.zipIdx_map]
  simp only [List.filter_map, List.map_map, Function.comp_def, Prod.map, Prod.swap, id_eq]
  congr 1
  apply List.filter_congr
  exact fun x _ => agrees _ _ same.2.1 same.2.2 x.1

def address (o : Owner) := (o.1.file, o.2)

/-- Keep rows with empty or null lists in the parent stream, while giving a
    bidirectional lookup rule for each individual child, including nulls. -/
structure Joined (p : FileRun) (a : Trace) : Prop where
  parents : a.selected.map Origin.file = p.hits
  unique : (a.owners.map address).Nodup
  lookup : ∀ i k x,
    (∃ o : Origin, o.file = i ∧ ((o, k), x) ∈ a.delivered) ↔
    i ∈ p.hits ∧ ∃ children,
      (a.source.flatMap Chunk.logical)[i]? = some (some children) ∧ children[k]? = some x

theorem join {p : FileRun} {a : Trace} (same : SameInput p a)
    (scan : p.accept = true) (arrow : a.check = true) : Joined p a := by
  have h := sound arrow
  have ids := (reference_ids same h).trans (Parquet.Multi.sound scan).1.symm
  refine ⟨ids, ?_, ?_⟩
  · rw [List.Nodup, List.pairwise_map]
    apply h.order.imp
    intro x y order eq
    obtain ⟨r, s⟩ := Prod.mk.inj eq
    rcases order with strict | ⟨_, strict⟩
    · exact (Nat.ne_of_lt strict) r
    · exact (Nat.ne_of_lt strict) s
  · intro i k x
    rw [← ids]
    constructor
    · rintro ⟨o, rfl, mem⟩
      obtain ⟨_, _, children, _, _, _, _, _, row, slot⟩ := (h.origin _ _ _).mp mem
      exact ⟨List.mem_map_of_mem (h.owner_selected (List.of_mem_zip mem).1), children, row, slot⟩
    · rintro ⟨hit, children, row, slot⟩
      rw [h.selected_files] at hit
      obtain ⟨⟨o, y⟩, found, rfl⟩ := List.mem_map.mp hit
      obtain ⟨xs, ts, chunk, stamp, pos, early, time, _⟩ :=
        (mem_reference _ _ _ _ _).mp found
      exact ⟨o, rfl, (h.origin _ _ _).mpr ⟨xs, ts, children, chunk, stamp, pos, early, time, row, slot⟩⟩

/- Six fresh certificates, two aligned queries, two independent faults. -/
abbrev good := ScanGood.GroupReplay.sample
abbrev alt := ScanAlt.GroupReplay.sample
abbrev lost := ScanFault.GroupReplay.sample
abbrev first := ArrowGood.NestedReplay.sample
abbrev second := ArrowAlt.NestedReplay.sample
abbrev redirected := ArrowFault.NestedReplay.sample

theorem first_query : Joined good first :=
  join (by unfold SameInput; decide +kernel)
    ScanGood.GroupReplay.checked ArrowGood.NestedReplay.checked

theorem second_query : Joined alt second :=
  join (by unfold SameInput; decide +kernel)
    ScanAlt.GroupReplay.checked ArrowAlt.NestedReplay.checked

/-- The two sides can both pass and name the same file while the queries differ. -/
theorem crossed :
    good.accept = true ∧ second.check = true ∧
    second.groups = first.groups ∧ ¬SameInput good second ∧ ¬Joined good second := by
  refine ⟨ScanGood.GroupReplay.checked, ArrowAlt.NestedReplay.checked, rfl, ?_, ?_⟩
  · unfold SameInput
    decide +kernel
  · exact fun h => absurd h.parents (by decide +kernel)

/-- Same query and scan counts, but the observed pruning loses row 3. -/
theorem pruned :
    SameInput lost first ∧ lost.leaf = good.leaf ∧
    3 ∈ first.selected.map Origin.file ∧ 3 ∉ lost.hits ∧ ¬Joined lost first := by
  have same : SameInput lost first := by unfold SameInput; decide +kernel
  refine ⟨same, ?_, ?_, ?_, ?_⟩
  · decide +kernel
  · decide +kernel
  · decide +kernel
  · intro h
    exact ScanFault.GroupReplay.lostRows
      (h.parents.symm.trans (reference_ids same ArrowGood.NestedReplay.result))

/-- Every payload and parent row survives, but the flattened writes repeat
    row 3's addresses instead of addressing the four children of row 16. -/
theorem wrong_parent :
    SameInput good redirected ∧ redirected.selected.map Origin.file = good.hits ∧
    redirected.written = first.written ∧
    redirected.owners.map address =
      [(3, 0), (3, 1), (3, 2), (3, 3), (3, 0), (3, 1), (3, 2), (3, 3)] ∧
    ¬Joined good redirected := by
  refine ⟨?_, first_query.parents, rfl, ?_, ?_⟩
  · unfold SameInput
    decide +kernel
  · decide +kernel
  · exact fun h => absurd h.unique (by decide +kernel)

end Scan
