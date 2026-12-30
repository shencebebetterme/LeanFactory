import Iceberg.Upgrade

/-!
Project top-level Iceberg fields across a rename and a later re-use of a name.
A label is an ordinal in the capture's dictionary of column names. IDs are
the integers recorded in Iceberg and in Parquet, never column positions.
-/

namespace Iceberg.Evolution

open Iceberg.Upgrade

structure Field where
  id : Nat
  label : Nat
  optional : Bool
  deriving Inhabited, DecidableEq

structure Physical where
  id : Nat
  seq : Nat
  spec : Nat
  fields : List Field
  rows : List Row
  deriving Inhabited

def Unique (fields : List Field) : Prop :=
  (fields.map Field.id).Nodup ∧ (fields.map Field.label).Nodup

instance (fields : List Field) : Decidable (Unique fields) := by
  unfold Unique
  infer_instance

/-- Every required target ID must have a physical source in each file. -/
def Layout (target : List Field) (files : List Physical) : Prop :=
  Unique target ∧ (files.map Physical.id).Nodup ∧
    ∀ f ∈ files, Unique f.fields ∧
      (∀ c ∈ target, c.optional = true ∨ c.id ∈ f.fields.map Field.id) ∧
      ∀ r ∈ f.rows, r.length = f.fields.length

instance (target : List Field) (files : List Physical) : Decidable (Layout target files) := by
  unfold Layout
  infer_instance

/-- Three states: no source, a present null and a present non-null value. -/
def locate (key : Field → Nat) (fields : List Field) (r : Row) (c : Field) : Option Cell :=
  ((fields.map key).zip r).lookup (key c)

def align (key : Field → Nat) (fields : List Field) (r : Row) (target : List Field) : Row :=
  target.map fun c => (locate key fields r c).getD none

def project (key : Field → Nat) (target : List Field) (f : Physical) : File :=
  ⟨f.id, f.seq, ⟨f.spec, []⟩, f.rows.map (fun r => align key f.fields r target)⟩

def snapshot (key : Field → Nat) (target : List Field) (files : List Physical) (q : Query) :
    Snapshot := ⟨q, files.map (project key target), []⟩

theorem present {key : Field → Nat} {fields : List Field} {r : Row} {source target : Field}
    {v : Cell} (unique : (fields.map key).Nodup) (atSource : (source, v) ∈ fields.zip r)
    (same : key target = key source) : locate key fields r target = some v := by
  induction fields generalizing r with
  | nil => simp at atSource
  | cons c cs ih =>
    cases r with
    | nil => simp at atSource
    | cons x xs =>
      obtain ⟨fresh, rest⟩ := List.nodup_cons.mp unique
      rw [List.zip_cons_cons, List.mem_cons] at atSource
      rcases atSource with h | h
      · cases h
        simp [locate, same]
      · have ne : key target ≠ key c := by
          intro eq
          have mem : source ∈ cs := List.of_mem_zip h |>.1
          exact fresh (List.mem_map.mpr ⟨source, mem, same.symm.trans eq⟩)
        simpa [locate, List.lookup_cons, show (key target == key c) = false by simp [ne]] using ih rest h

theorem absent {key : Field → Nat} {fields : List Field} {target : Field}
    (missing : key target ∉ fields.map key) (r : Row) :
    locate key fields r target = none := by
  induction fields generalizing r with
  | nil => simp [locate]
  | cons c cs ih =>
    cases r with
    | nil => simp [locate]
    | cons x xs =>
      simp only [List.map_cons, List.mem_cons, not_or] at missing
      simpa [locate, missing.1] using ih missing.2 xs

/-- A valid physical row cannot turn a present null into an absent field. -/
theorem no_source_iff {target : List Field} {files : List Physical} {f : Physical} {r : Row}
    (ok : Layout target files) (file : f ∈ files) (row : r ∈ f.rows) (c : Field) :
    locate Field.id f.fields r c = none ↔ c.id ∉ f.fields.map Field.id := by
  constructor
  · intro noneFound occurs
    obtain ⟨source, inside, eq⟩ := List.mem_map.mp occurs
    have shape := ok.2.2 f file
    have all : (f.fields.zip r).map Prod.fst = f.fields :=
      List.map_fst_zip (Nat.le_of_eq (shape.2.2 r row).symm)
    rw [← all] at inside
    obtain ⟨⟨col, value⟩, pair, hcol⟩ := List.mem_map.mp inside
    change col = source at hcol
    subst col
    rw [present shape.1.1 pair eq.symm] at noneFound
    contradiction
  · exact fun h => absent h r

/-- Missing an ID can yield a null only for a column declared optional. -/
theorem missing_optional {target : List Field} {files : List Physical} {f : Physical} {c : Field}
    (ok : Layout target files) (file : f ∈ files) (field : c ∈ target)
    (missing : c.id ∉ f.fields.map Field.id) (r : Row) :
    c.optional = true ∧ align Field.id f.fields r [c] = [none] := by
  refine ⟨((ok.2.2 f file).2.1 c field).resolve_right missing, ?_⟩
  simp [align, absent missing]

/-- A non-null value stays with the renamed ID. In the very same physical
    row a name-only lookup places it in the fresh column instead. -/
theorem reused_name {fields : List Field} {r : Row} {old kept added : Field} {n : Int}
    (unique : Unique fields) (value : (old, some n) ∈ fields.zip r)
    (renamed : kept.id = old.id) (reused : added.label = old.label)
    (newId : added.id ∉ fields.map Field.id)
    (newName : kept.label ∉ fields.map Field.label) :
    align Field.id fields r [kept, added] = [some n, none] ∧
    align Field.label fields r [kept, added] = [none, some n] ∧
    align Field.id fields r [kept, added] ≠ align Field.label fields r [kept, added] := by
  have byId := present unique.1 value renamed
  have byName := present unique.2 value reused
  simp [align, byId, byName, absent newId, absent newName]

/-- Compose the column mapping with the existing exact bag checker. -/
theorem criterion {target : List Field} {files : List Physical} {s : Snapshot}
    (binding : snapshot Field.id target files s.query = s) (observed : List Row) :
    check s observed = true ↔
    ∀ y, observed.count y = multiplicity (snapshot Field.id target files s.query) y := by
  rw [binding]
  have spec : check s observed = true ↔ Valid s observed := ⟨sound, complete⟩
  rw [spec, Valid, List.perm_iff_count]
  simp only [answer_count]

def Origin (target : List Field) (files : List Physical) (q : Query) (y : Row) : Prop :=
  ∃ f ∈ files, ∃ (i : Nat) (r : Row), f.rows[i]? = some r ∧
    q.accepts (align Field.id f.fields r target) = true ∧
    q.view (align Field.id f.fields r target) = y

/-- Lift the original checker’s provenance theorem through the column mapping.
    Row offsets refer to the actual file before alignment or query filtering. -/
theorem identify {target : List Field} {files : List Physical} {q : Query} {observed : List Row}
    (valid : Valid (snapshot Field.id target files q) observed) (y : Row) :
    y ∈ observed ↔ Origin target files q y := by
  rw [Valid.identify valid]
  constructor
  · rintro ⟨logical, member, i, r, atPos, selected, _, eq⟩
    obtain ⟨f, hf, rfl⟩ := List.mem_map.mp member
    simp only [project, List.getElem?_map, Option.map_eq_some_iff] at atPos
    obtain ⟨source, raw, rfl⟩ := atPos
    exact ⟨f, hf, i, source, raw, List.all_eq_true.mpr selected, eq⟩
  · rintro ⟨f, hf, i, r, atPos, selected, eq⟩
    refine ⟨project Field.id target f, List.mem_map.mpr ⟨f, hf, rfl⟩,
      i, align Field.id f.fields r target, ?_, List.all_eq_true.mp selected, ?_, eq⟩
    · simp [project, atPos]
    · simp [snapshot]

theorem name_only_refutation {target : List Field} {files : List Physical} {q : Query}
    {observed : List Row} (physical : Valid (snapshot Field.label target files q) observed)
    (rejected : ¬ Valid (snapshot Field.id target files q) observed) :
    ¬ (snapshot Field.label target files q).answer.Perm (snapshot Field.id target files q).answer :=
  fun same => rejected (List.Perm.trans physical same)

end Iceberg.Evolution
