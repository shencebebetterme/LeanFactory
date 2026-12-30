import WeightSync.Release

/-!
A serialized V1 prefix-cache schedule. There is one full-attention group,
one request per step and a release before the next scheduling decision.
The observations are ledger entries at scheduling time. They do not assert
that an attention kernel ran or that a worker wrote any KV payload.
-/
namespace V1Prefix
open WeightSync.Release

structure Slot where
  request : Nat
  version : Nat
  tokens : List Nat
  past : Nat
  deriving DecidableEq

structure Profile where
  model : Nat
  manifest : Nat
  blockSize : Nat
  numBlocks : Nat
  deriving DecidableEq

structure Order where
  profile : Profile
  requests : List Slot

structure Shard where
  rank : Nat
  layer : Nat
  gate : Nat
  up : Nat
  deriving DecidableEq

structure Call where
  request : Nat
  tokens : List Nat
  salt : Option Nat
  keys : List Nat
  reset : Bool
  cleared : Bool
  past : Nat
  scheduled : Nat
  hit : List Nat
  allocated : List Nat
  table : List Nat
  runningFree : List Nat
  runningRefs : List Nat
  releasedFree : List Nat
  releasedRefs : List Nat
  removed : List Nat
  stored : List Nat
  storedTokens : List Nat
  parent : Option Nat
  indexed : List (Option Nat)

structure Window where
  version : Nat
  shards : List Shard
  calls : List Call

structure Audit where
  profile : Profile
  initialFree : List Nat
  windows : List Window

structure Launch where
  version : Nat
  call : Call

def Audit.launches (s : Audit) := s.windows.flatMap fun w =>
  w.calls.map fun c => Launch.mk w.version c

def Launch.slot (l : Launch) : Slot :=
  ⟨l.call.request, l.version, l.call.tokens, l.call.past⟩

/-- A full block retains its original request and causal token prefix even
    after that request is released and other requests touch the block. -/
structure Cell where
  block : Nat
  key : Nat
  writer : Nat
  version : Nat
  salt : Option Nat
  context : List Nat
  deriving DecidableEq

structure Pool where
  free : List Nat
  cells : List Cell
  domains : List (Option Nat × Nat)

structure Step where
  profile : Profile
  before : Pool
  launch : Launch

def lookup (cells : List Cell) : List Nat → List Cell
  | [] => []
  | k :: ks =>
    match cells.find? (fun e => e.key == k) with
    | none => []
    | some e => e :: lookup cells ks

namespace Step

def call (s : Step) := s.launch.call
def bs (s : Step) := s.profile.blockSize

def live (s : Step) : List Cell := if s.call.reset then [] else s.before.cells
def domains (s : Step) : List (Option Nat × Nat) := if s.call.reset then [] else s.before.domains

/-- V1 must schedule at least the last token. The deepest eligible hit is a
    whole block strictly inside the prompt. Stop at the first absent key. -/
def hits (s : Step) := lookup s.live
  (s.call.keys.take ((s.call.tokens.length - 1) / s.bs))

def touched (s : Step) := s.hits.map Cell.block
def available (s : Step) := s.before.free.filter fun b => !s.touched.contains b
def required (s : Step) := (s.call.tokens.length + s.bs - 1) / s.bs - s.hits.length
def taken (s : Step) := s.available.take s.required
def assigned (s : Step) := s.touched ++ s.taken
def unused (s : Step) := s.available.drop s.required
def keys (s : Step) := s.call.keys.drop s.hits.length
def cached (s : Step) := s.hits.length * s.bs

def indexed (cells : List Cell) (b : Nat) :=
  (cells.find? fun x => x.block == b).map Cell.key

def inserted (s : Step) : List Cell :=
  ((s.taken.zip s.keys).zipIdx).map fun p =>
    ⟨p.1.1, p.1.2, s.call.request, s.launch.version, s.call.salt,
     s.call.tokens.take ((s.hits.length + p.2 + 1) * s.bs)⟩

def next (s : Step) : Pool :=
  ⟨s.unused ++ s.assigned.reverse,
   (s.live.filter fun e => !s.taken.contains e.block) ++ s.inserted,
   (s.call.salt, s.launch.version) :: s.domains⟩

abbrev Exact (s : Step) : Prop :=
  0 < s.call.tokens.length ∧ s.call.reset = s.call.cleared ∧
  s.call.keys.length = s.call.tokens.length / s.bs ∧
  s.call.hit = s.touched ∧ s.call.allocated = s.taken ∧
  s.call.table = s.assigned ∧ s.assigned.Nodup ∧ s.taken.length = s.required ∧
  s.call.past = s.cached ∧ s.call.scheduled = s.call.tokens.length - s.cached ∧
  s.call.runningFree = s.unused ∧ s.call.runningRefs = List.replicate s.assigned.length 1 ∧
  s.call.releasedFree = s.next.free ∧ s.call.releasedRefs = List.replicate s.assigned.length 0 ∧
  s.call.removed = s.taken.filterMap (indexed s.live) ∧ s.call.stored = s.keys ∧
  s.call.storedTokens = (s.call.tokens.drop s.cached).take (s.keys.length * s.bs) ∧
  s.call.parent = (if s.keys.isEmpty || s.hits.isEmpty then none else s.call.keys[s.hits.length-1]?) ∧
  s.call.indexed = (List.range' 1 (s.profile.numBlocks - 1)).map (indexed s.next.cells)

abbrev SafeHits (s : Step) :=
  ∀ p ∈ s.hits.zipIdx,
    p.1.version = s.launch.version ∧ p.1.salt = s.call.salt ∧
    p.1.context = s.call.tokens.take ((p.2 + 1) * s.bs)

/-- Also guard a missed reset when the particular prompts happen to miss. -/
abbrev Isolated (s : Step) :=
  ∀ p ∈ s.domains, p.1 = s.call.salt → p.2 = s.launch.version

end Step

def walk (p : Profile) : Pool → List Launch → List Step
  | _, [] => []
  | old, l :: ls =>
    let step : Step := ⟨p, old, l⟩
    step :: walk p step.next ls

def Audit.steps (a : Audit) :=
  walk a.profile ⟨a.initialFree, [], []⟩ a.launches

abbrev Native (a : Audit) : Prop :=
  0 < a.profile.blockSize ∧ 1 < a.profile.numBlocks ∧
  a.initialFree = List.range' 1 (a.profile.numBlocks - 1) ∧
  ∀ s ∈ a.steps, s.Exact

abbrev Safe (a : Audit) : Prop := ∀ s ∈ a.steps, s.SafeHits
abbrev Separate (a : Audit) : Prop := ∀ s ∈ a.steps, s.Isolated

structure Receipt where
  version : Nat
  fresh : Nat
  shards : List Shard
  deriving DecidableEq

def delivered (t : Trace) (u : Update) : Receipt :=
  ⟨u.version, u.stop - u.start, t.layers.flatMap fun l =>
    u.workers.filterMap fun w =>
      (w.pairs.find? (fun p => p.layer == l.id)).map fun e =>
        ⟨w.rank, l.id, e.gate.targetDigest, e.up.targetDigest⟩⟩

def opened (w : Window) : Receipt :=
  ⟨w.version, (w.calls.map Call.scheduled).sum, w.shards⟩

abbrev Aligned (o : Order) (manifest : Nat) (t : Trace) (a : Audit) :=
  o.profile = a.profile ∧ o.profile.manifest = manifest ∧
  a.launches.map Launch.slot = o.requests ∧ (o.requests.map Slot.request).Nodup ∧
  2 ≤ a.windows.length ∧ t.updates.map (delivered t) = a.windows.map opened ∧
  ∀ w ∈ a.windows, (w.calls.head?.map Call.past = some 0 ∧ w.calls.any (fun c => 0 < c.past))

structure Ready (o : Order) (manifest : Nat) (t : Trace) (cs : List Commitment) (a : Audit) : Prop where
  weights : Bound t cs
  native : Native a
  safe : Safe a
  separate : Separate a
  link : Aligned o manifest t a

theorem lookup_member {cells : List Cell} {keys : List Nat} {e : Cell}
    (mem : e ∈ lookup cells keys) : e ∈ cells := by
  induction keys with
  | nil => contradiction
  | cons k ks ih =>
    rw [lookup] at mem
    split at mem
    · contradiction
    · rename_i q found
      rcases List.mem_cons.mp mem with rfl | rest
      · exact List.mem_of_find?_eq_some found
      · exact ih rest

abbrev Kept (e : Cell) (s : Step) := s.call.reset = false ∧ e.block ∉ s.taken

theorem retained {s : Step} {e : Cell} (mem : e ∈ s.next.cells) :
    e ∈ s.inserted ∨ (e ∈ s.before.cells ∧ Kept e s) := by
  rw [Step.next] at mem
  rcases List.mem_append.mp mem with old | new
  · obtain ⟨live, free⟩ := List.mem_filter.mp old
    simp only [Step.live] at live
    split at live
    · contradiction
    · rename_i cold
      exact Or.inr ⟨live, by simpa using cold, by simpa using free⟩
  · exact Or.inl new

/-- The only ways to obtain an entry are to carry it from the initial
    state or to insert it in this very history with no intervening reuse
    of the same physical address. -/
theorem origin {p : Profile} {start : Pool} {calls : List Launch}
    {pre post : List Step} {s : Step} {e : Cell}
    (cut : walk p start calls = pre ++ s :: post) (mem : e ∈ s.before.cells) :
    (∃ front writer rest, pre = front ++ writer :: rest ∧ e ∈ writer.inserted ∧
      ∀ x ∈ rest, Kept e x) ∨
    (e ∈ start.cells ∧ ∀ x ∈ pre, Kept e x) := by
  induction calls generalizing start pre with
  | nil => simp [walk] at cut
  | cons c cs ih =>
    rw [walk] at cut
    cases pre with
    | nil =>
      obtain ⟨rfl, _⟩ := List.cons.inj cut
      exact Or.inr ⟨mem, by simp⟩
    | cons step ss =>
      obtain ⟨rfl, after⟩ := List.cons.inj cut
      rcases ih after with ⟨front, writer, rest, eq, made, held⟩ | ⟨previous, kept⟩
      · exact Or.inl ⟨_ :: front, writer, rest, by rw [eq]; rfl, made, held⟩
      · rcases retained previous with made | ⟨prior, clear⟩
        · exact Or.inl ⟨[], _, ss, rfl, made, kept⟩
        · refine Or.inr ⟨prior, ?_⟩
          intro x hx
          rcases List.mem_cons.mp hx with rfl | old
          · exact clear
          · exact kept x old

theorem assigned_word {s : Step} {e : Cell} (h : s.Exact) (seen : e ∈ s.inserted) :
    e.writer = s.call.request ∧ e.version = s.launch.version ∧ e.salt = s.call.salt ∧
    e.block ∈ s.call.allocated ∧ e.key ∈ s.call.stored := by
  obtain ⟨_, _, _, _, allocated, _, _, _, _, _, _, _, _, _, _, stored, _⟩ := h
  obtain ⟨⟨⟨b, k⟩, i⟩, atPos, rfl⟩ := List.mem_map.mp seen
  have both : (b, k) ∈ s.taken.zip s.keys :=
    List.mem_iff_getElem?.mpr ⟨i, List.mem_zipIdx_iff_getElem?.mp atPos⟩
  rw [allocated, stored]
  exact ⟨rfl, rfl, rfl, List.of_mem_zip both⟩

def Produced (pre : List Step) (e : Cell) :=
  ∃ front writer rest, pre = front ++ writer :: rest ∧
    e.writer = writer.call.request ∧ e.version = writer.launch.version ∧
    e.salt = writer.call.salt ∧ e.block ∈ writer.call.allocated ∧ e.key ∈ writer.call.stored ∧
    ∀ x ∈ rest, x.call.reset = false ∧ e.block ∉ x.call.allocated

/-- A native hit alone gives provenance, even in a failing rollout. -/
theorem Native.producer {a : Audit} (h : Native a)
    {pre post : List Step} {s : Step} {e : Cell}
    (cut : a.steps = pre ++ s :: post) (got : e ∈ s.hits) :
    s.call.reset = false ∧ Produced pre e := by
  have live : e ∈ s.live := lookup_member got
  rw [Step.live] at live
  split at live
  · contradiction
  · rename_i cold
    refine ⟨by simpa using cold, ?_⟩
    rcases origin (p := a.profile) (start := ⟨a.initialFree, [], []⟩)
      (calls := a.launches) cut live with ⟨front, w, rest, rfl, made, kept⟩ | ⟨impossible, _⟩
    · have earlier : w ∈ a.steps := by simp [cut]
      obtain ⟨id, tag, salt, b, k⟩ := assigned_word (h.2.2.2 w earlier) made
      refine ⟨front, w, rest, rfl, id, tag, salt, b, k, ?_⟩
      intro x hx
      have item : x ∈ a.steps := by simp [cut, hx]
      rw [(h.2.2.2 x item).2.2.2.2.1]
      exact kept x hx
    · contradiction

variable {o : Order} {m : Nat} {t : Trace} {cs : List Commitment} {a : Audit}

/-- Start at the block ID reported by KVCacheManager. Recover its
    uninterrupted allocation, version, salt and complete causal prefix. -/
theorem Ready.hit (h : Ready o m t cs a) {pre post : List Step} {s : Step} {i b : Nat}
    (cut : a.steps = pre ++ s :: post) (used : s.call.hit[i]? = some b) :
    ∃ e, s.hits[i]? = some e ∧ e.block = b ∧ Produced pre e ∧ s.call.reset = false ∧
      e.version = s.launch.version ∧ e.salt = s.call.salt ∧
      e.context = s.call.tokens.take ((i + 1) * s.bs) := by
  have member : s ∈ a.steps := by simp [cut]
  have exactStep := h.native.2.2.2 s member
  rw [exactStep.2.2.2.1, Step.touched, List.getElem?_map] at used
  cases found : s.hits[i]? with
  | none => simp [found] at used
  | some e =>
    have same : e.block = b := by simpa [found] using used
    obtain ⟨clear, producer⟩ := h.native.producer cut (List.mem_iff_getElem?.mpr ⟨i, found⟩)
    exact ⟨e, rfl, same, producer, clear,
      h.safe s member (e, i) (List.mem_zipIdx_iff_getElem?.mpr found)⟩

/-- All handoffs occur, including their per-rank gate/up identities,
    exact scheduled token count, and both a cold and a warm call. -/
theorem Ready.publication (h : Ready o m t cs a) {u : Update} (hu : u ∈ t.updates) :
    ∃ w ∈ a.windows, w.version = u.version ∧
      (w.calls.map Call.scheduled).sum = u.stop - u.start ∧
      w.shards = (delivered t u).shards ∧
      w.calls.head?.map Call.past = some 0 ∧ ∃ c ∈ w.calls, 0 < c.past := by
  obtain ⟨_, _, _, _, _, link, probes⟩ := h.link
  have seen := List.mem_map_of_mem (f := delivered t) hu
  rw [link] at seen
  obtain ⟨w, hw, eq⟩ := List.mem_map.mp seen
  obtain ⟨cold, hit⟩ := probes w hw
  have loaded := congrArg Receipt.shards eq
  exact ⟨w, hw, congrArg Receipt.version eq, congrArg Receipt.fresh eq, loaded,
    cold, by simpa [List.any_eq_true] using hit⟩

theorem Ready.launch (h : Ready o m t cs a) {i : Nat} {l : Launch}
    (seen : a.launches[i]? = some l) : o.requests[i]? = some l.slot := by
  rw [← h.link.2.2.1, List.getElem?_map, seen]
  rfl

theorem suffix {p : Profile} {start : Pool} {calls : List Launch}
    {pre post : List Step} {s : Step} (cut : walk p start calls = pre ++ s :: post) :
    ∃ rest, walk p s.next rest = post := by
  induction pre generalizing calls start with
  | nil =>
    cases calls with
    | nil => contradiction
    | cons c cs =>
      rw [walk] at cut
      obtain ⟨rfl, after⟩ := List.cons.inj cut
      exact ⟨cs, after⟩
  | cons t ts ih =>
    cases calls with
    | nil => contradiction
    | cons c cs =>
      rw [walk] at cut
      exact ih (List.cons.inj cut).2

theorem persist {p : Profile} {start : Pool} {calls : List Launch}
    {pre post : List Step} {s : Step} {tag : Option Nat × Nat}
    (cut : walk p start calls = pre ++ s :: post) (seen : tag ∈ start.domains)
    (kept : ∀ x ∈ pre, x.call.reset = false) : tag ∈ s.before.domains := by
  induction pre generalizing calls start with
  | nil =>
    cases calls with
    | nil => contradiction
    | cons c cs =>
      rw [walk] at cut
      obtain ⟨rfl, _⟩ := List.cons.inj cut
      exact seen
  | cons t ts ih =>
    cases calls with
    | nil => contradiction
    | cons c cs =>
      rw [walk] at cut
      obtain ⟨rfl, after⟩ := List.cons.inj cut
      apply ih after _ (fun x hx => kept x (List.mem_cons_of_mem _ hx))
      exact List.mem_cons_of_mem _ (by rw [Step.domains, kept _ List.mem_cons_self]; exact seen)

/-- A version cut under the same salt must have a successful invalidation
    between these calls, even when the measured prompts happen to miss. -/
theorem Ready.invalidation (h : Ready o m t cs a)
    {pre mid post : List Step} {x y : Step}
    (cut : a.steps = pre ++ x :: (mid ++ y :: post))
    (salt : x.call.salt = y.call.salt) (changed : x.launch.version ≠ y.launch.version) :
    ∃ s ∈ mid ++ [y], s.call.reset = true ∧ s.call.cleared = true := by
  apply Classical.byContradiction
  intro no
  have cold : ∀ s ∈ mid ++ [y], s.call.reset = false := by
    intro s hs
    have member : s ∈ a.steps := by
      simp only [List.mem_append, List.mem_singleton] at hs
      simp [cut]
      grind
    cases reset : s.call.reset with
    | false => rfl
    | true => exact False.elim (no ⟨s, hs, reset, (h.native.2.2.2 s member).2.1.symm.trans reset⟩)
  obtain ⟨calls, tail⟩ := suffix (p := a.profile) (start := ⟨a.initialFree, [], []⟩)
    (calls := a.launches) cut
  have prior : (x.call.salt, x.launch.version) ∈ y.domains := by
    rw [Step.domains, cold y (by simp)]
    exact persist tail List.mem_cons_self (fun s hs => cold s (by simp [hs]))
  exact changed (h.separate y (by simp [cut]) _ prior salt)

/-- A stale reuse has a real earlier scheduled owner and contradicts
    publication safety without depending on expected hit lengths. -/
theorem Native.crossed {pre post : List Step} {s : Step} {i : Nat} {e : Cell}
    (h : Native a) (cut : a.steps = pre ++ s :: post)
    (seen : s.hits[i]? = some e) (wrong : e.version ≠ s.launch.version) :
    Produced pre e ∧ ¬ Safe a := by
  have pair : (e, i) ∈ s.hits.zipIdx := List.mem_zipIdx_iff_getElem?.mpr seen
  exact ⟨(h.producer cut (List.mem_iff_getElem?.mpr ⟨i, seen⟩)).2,
    fun ok => wrong (ok s (by simp [cut]) _ pair).1⟩

theorem Ready.authorized (h : Ready o m t cs a) {w : Window} (used : w ∈ a.windows) :
    ∃ u ∈ t.updates, u.version = w.version ∧ (delivered t u).shards = w.shards ∧
      (w.calls.map Call.scheduled).sum = u.stop - u.start := by
  obtain ⟨_, _, _, _, _, link, _⟩ := h.link
  have seen := List.mem_map_of_mem (f := opened) used
  rw [← link] at seen
  obtain ⟨u, hu, eq⟩ := List.mem_map.mp seen
  exact ⟨u, hu, congrArg Receipt.version eq, congrArg Receipt.shards eq,
    (congrArg Receipt.fresh eq).symm⟩

end V1Prefix
