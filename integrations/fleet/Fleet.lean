import WeightSync.Release
import KVCache.Bindings

/-!
One serving replica. Positions in an update are the ordinals of *new*
token computations on that replica, excluding reused prefix tokens.
The physical cache monitor supplies the launch boundaries.
-/
namespace Fleet
open WeightSync.Release

structure Slot where
  request : Nat
  version : Nat
  adapter : Nat
  past : Nat
  total : Nat
  tokens : List Nat
  deriving DecidableEq

structure Order where
  model : Nat
  manifest : Nat
  requests : List Slot

def slot (u : KVCache.Launch) : Slot :=
  ⟨u.request, u.version, u.adapter, u.past, u.tokens.length, u.tokens⟩

def fresh (u : KVCache.Launch) := u.tokens.length - u.past

structure Span where
  start : Nat
  call : KVCache.Launch

def Span.stop (s : Span) := s.start + fresh s.call

def spans : Nat → List KVCache.Launch → List Span
  | _, [] => []
  | i, l :: ls => ⟨i, l⟩ :: spans (i + fresh l) ls

theorem token_has_call (calls : List KVCache.Launch) (start i : Nat)
    (low : start ≤ i) (high : i < start + (calls.map fresh).sum) :
    ∃ s ∈ spans start calls, s.start ≤ i ∧ i < s.stop := by
  induction calls generalizing start with
  | nil => simp at high; omega
  | cons u rest ih =>
    rw [spans]
    by_cases h : i < start + fresh u
    · exact ⟨_, List.mem_cons_self, low, h⟩
    · simp only [List.map_cons, List.sum_cons] at high
      obtain ⟨s, mem, cover⟩ := ih (start + fresh u) (by omega) (by omega)
      exact ⟨s, List.mem_cons_of_mem _ mem, cover⟩

def scalar : KVCache.Scalar → Scalar
  | .bf16 => .bf16
  | .f16 => .f16
  | .f32 => .f32

def measured (r : Nat × KVCache.LayerStamp) : Commitment :=
  let l := r.2
  ⟨r.1, l.layer, scalar l.dtype, l.width, l.intermediate, 2 * l.width * l.intermediate,
    l.gateSha256, l.upSha256, l.digest, l.digest⟩

abbrev Shards := Nat × Nat × List KVCache.RankStamp

def observed (r : Nat × KVCache.LayerStamp) : Shards := (r.1, r.2.layer, r.2.shards)

def received (t : Trace) : List Shards :=
  t.updates.flatMap fun u => t.layers.map fun l =>
    (u.version, l.id, u.workers.filterMap fun w =>
      (w.pairs.find? fun p => p.layer == l.id).map fun e =>
        ⟨w.rank, e.gate.targetDigest, e.up.targetDigest⟩)

abbrev Fits (t : Trace) (s : Span) : Prop :=
  s.start < s.stop ∧ s.stop ≤ t.numTokens ∧ ∃ u ∈ t.updates,
    u.version = s.call.version ∧ u.start ≤ s.start ∧ s.stop ≤ u.stop

abbrev Aligned (o : Order) (manifest : Nat) (t : Trace) (c : List Commitment)
    (a : KVCache.Audit) (b : KVCache.Bindings) : Prop :=
  o.manifest = manifest ∧ a.launches.map slot = o.requests ∧
  a.versions = t.updates.map Update.version ∧ b.world = t.world ∧
  b.coverage.map measured = c ∧ b.coverage.map observed = received t ∧
  (a.launches.map fresh).sum = t.numTokens ∧ ∀ s ∈ spans 0 a.launches, Fits t s

structure Ready (o : Order) (manifest : Nat) (t : Trace) (c : List Commitment)
    (a : KVCache.Audit) (b : KVCache.Bindings) : Prop where
  handoff : Bound t c
  serving : KVCache.Deployed a b
  aligned : Aligned o manifest t c a b

variable {o : Order} {m : Nat} {t : Trace} {cs : List Commitment}
  {a : KVCache.Audit} {b : KVCache.Bindings}


/-- Every non-reused token is covered by a physical call and belongs to
exactly one delivered update. The update cannot change inside a launch. -/
theorem Ready.token (h : Ready o m t cs a b) {i : Nat} (hi : i < t.numTokens) :
    ∃ s ∈ spans 0 a.launches, s.start ≤ i ∧ i < s.stop ∧
      ∃ u ∈ t.updates, u.version = s.call.version ∧ u.covers i ∧
        (∀ v ∈ t.updates, v.covers i → v = u) ∧
        ∀ j, s.start ≤ j → j < s.stop → u.covers j := by
  obtain ⟨_, _, _, _, _, _, size, fitted⟩ := h.aligned
  obtain ⟨s, hs, left, right⟩ := token_has_call a.launches 0 i (Nat.zero_le _) (by omega)
  obtain ⟨_, _, u, hu, version, start, stop⟩ := fitted s hs
  have cover : u.covers i := ⟨Nat.le_trans start left, Nat.lt_of_lt_of_le right stop⟩
  obtain ⟨v, _, _, _, only, _⟩ := h.handoff.valid.tokens i hi
  have eq := only u hu cover
  exact ⟨s, hs, left, right, u, hu, version, cover,
    fun w hw hit => (only w hw hit).trans eq.symm,
    fun _ l r => ⟨Nat.le_trans start l, Nat.lt_of_lt_of_le r stop⟩⟩

/-- Both full logical projections and the physical shard digests measured
at this forward must occur in the trainer-to-worker delivery evidence. -/
theorem Ready.forward (h : Ready o m t cs a b) {i : Nat} {u : KVCache.Launch}
    (ran : a.launches[i]? = some u) :
    ∃ f, b.forwards[i]? = some f ∧ f.request = u.request ∧ f.version = u.version ∧
      ∀ l ∈ f.layers, measured (u.version, l) ∈ cs ∧
        (u.version, l.layer, l.shards) ∈ received t := by
  obtain ⟨f, position, req, version, _⟩ := h.serving.reads ran
  refine ⟨f, position, req, version, ?_⟩
  intro layer member
  have used := h.serving.committed (List.mem_iff_getElem?.mpr ⟨i, position⟩) member
  rw [version] at used
  obtain ⟨_, _, _, _, full, shards, _⟩ := h.aligned
  rw [← full, ← shards]
  exact ⟨List.mem_map_of_mem used, List.mem_map_of_mem (f := observed) used⟩

theorem Ready.owner (h : Ready o m t cs a b) {i : Nat} {u : KVCache.Launch}
    (ran : a.launches[i]? = some u) :
    o.requests[i]? = some (slot u) := by
  rw [← h.aligned.2.1, List.getElem?_map, ran]
  rfl

private theorem within {n lower start : Nat} {xs : List Update} (h : ordered n lower start xs) :
    start ≤ n ∧ ∀ u ∈ xs, u.stop ≤ n := by
  induction xs generalizing lower start with
  | nil => simp_all [ordered]
  | cons u us ih =>
    rw [ordered, Bool.and_eq_true, decide_eq_true_eq] at h
    have tail := ih h.2
    refine ⟨by omega, ?_⟩
    intro v hv
    rcases List.mem_cons.mp hv with rfl | mem
    · exact tail.1
    exact tail.2 v mem

private theorem launched {s : Span} {start : Nat} {calls : List KVCache.Launch}
    (hs : s ∈ spans start calls) : s.call ∈ calls := by
  induction calls generalizing start with
  | nil => simp [spans] at hs
  | cons u us ih =>
    rw [spans, List.mem_cons] at hs
    rcases hs with rfl | rest
    · exact List.mem_cons_self
    exact List.mem_cons_of_mem u (ih rest)

/-- No interval of delivered weights can disappear from the consumer log. -/
theorem Ready.active (h : Ready o m t cs a b) {u : Update} (hu : u ∈ t.updates) :
    ∃ f ∈ b.forwards, f.version = u.version := by
  have line := h.handoff.valid.timeline
  have lt := (member_bounds line u hu).2.1
  have hi := Nat.lt_of_lt_of_le lt ((within line).2 u hu)
  obtain ⟨s, hs, _, _, v, _, eq, _, only, _⟩ := h.token hi
  obtain ⟨i, seen⟩ := List.mem_iff_getElem?.mp (launched hs)
  obtain ⟨f, mem, _, rev, _⟩ := h.serving.reads seen
  have id := only u hu ⟨Nat.le_refl _, lt⟩
  exact ⟨f, List.mem_iff_getElem?.mpr ⟨i, mem⟩, rev.trans (eq.symm.trans (congrArg Update.version id.symm))⟩


/-- Every selected trainer layer was read back at every forward under that
version. The committed identity includes both digests and the full shape. -/
theorem Ready.layer (h : Ready o m t cs a b) {u : Update} (hu : u ∈ t.updates)
    {l : Layer} (hl : l ∈ t.layers) {f : KVCache.Forward}
    (mem : f ∈ b.forwards) (tag : f.version = u.version) :
    ∃ s ∈ f.layers, s.layer = l.id ∧ scalar s.dtype = l.dtype ∧ s.width = l.width ∧
      s.intermediate = t.world * l.blockRows ∧ measured (u.version, s) ∈ cs := by
  obtain ⟨c, hc, hv, id, dtype, width, rows, _⟩ := h.handoff.identifies hu hl
  have link := h.aligned.2.2.2.2.1
  have contained := hc
  rw [← link] at contained
  obtain ⟨pair, inSet, rfl⟩ := List.mem_map.mp contained
  obtain ⟨x, hx, pairMem⟩ := List.mem_flatMap.mp inSet
  obtain ⟨s, hs, rfl⟩ := List.mem_map.mp pairMem
  obtain ⟨y, hy, vy, ly⟩ := h.serving.forward mem
  have vx : x.version = u.version := hv
  have eq : x.version = y.version := vx.trans (vy.trans tag).symm
  obtain ⟨i, hi, rfl⟩ := List.mem_iff_getElem.mp hx
  obtain ⟨j, hj, rfl⟩ := List.mem_iff_getElem.mp hy
  have ij : i = j := h.serving.2.2.1.eq_of_getElem_eq
    (by simpa using hi) (by simpa using hj) (by simpa using eq)
  subst j
  rw [vx] at hc
  exact ⟨s, ly ▸ hs, id, dtype, width, rows, hc⟩

end Fleet
