import Prefix

/-!
One serial two-token greedy generation per launch. A full block and a
nonempty suffix fit in two blocks through decode. Digests identify complete
BF16 logit vectors, physical prefix bytes and observed coordinate responses.
The recorder and the adapter supplying those values are trusted.
-/
namespace Generation
open V1Prefix WeightSync.Release

structure Phase where
  ids : List Nat
  positions : List Nat
  length : Nat
  table : List Nat
  slots : List Nat
  shards : List Shard
  before : List Nat
  after : List Nat
  scores : Nat
  top : Nat

structure Run where
  request : Nat
  version : Nat
  prompt : List Nat
  cached : Nat
  schedule : List Nat
  table : List Nat
  finished : Bool
  capped : Bool
  lengthStop : Bool
  output : List Nat
  prefill : Phase
  decode : Phase
  final : List Nat

structure Sample where
  live : Run
  cold : Run

/-- CPU slots number the tokens within the two physical blocks. -/
def slots (table positions : List Nat) : List Nat :=
  positions.map fun p => (table[p / 32]?.getD 0) * 32 + p % 32

abbrev Executed (r : Run) (shards : List Shard) (p : Phase)
    (ids positions : List Nat) (length : Nat) (before : List Nat) :=
  p.ids = ids ∧ p.positions = positions ∧ p.length = length ∧ p.table = r.table ∧
  p.slots = slots r.table positions ∧ p.shards = shards ∧
  p.before = before ∧ p.after = r.final

/-- Both API completion and scheduler completion must agree. The first
    greedy result is consumed by the decode invocation at the next position. -/
abbrev Completed (w : Window) (c : Call) (r : Run) (request past : Nat) :=
  r.request = request ∧ r.version = w.version ∧ r.prompt = c.tokens ∧ r.cached = past ∧
  r.schedule = [c.tokens.length - past, 1] ∧
  r.table.length = 2 ∧ r.table.Nodup ∧ (∀ b ∈ r.table, 0 < b ∧ b < 12) ∧
  r.finished = true ∧ r.capped = true ∧ r.lengthStop = true ∧
  r.output = [r.prefill.top, r.decode.top] ∧ r.final.length = w.shards.length ∧
  Executed r w.shards r.prefill (c.tokens.drop past)
    (List.range' past (c.tokens.length - past)) c.tokens.length (if past = 0 then [] else r.final) ∧
  Executed r w.shards r.decode [r.prefill.top] [c.tokens.length] (c.tokens.length + 1) r.final

abbrev Agreement (p : Sample) :=
  p.live.final = p.cold.final ∧ p.live.prefill.scores = p.cold.prefill.scores ∧
  p.live.decode.scores = p.cold.decode.scores ∧ p.live.output = p.cold.output

abbrev Matched (w : Window) (c : Call) (p : Sample) :=
  32 < c.tokens.length ∧ c.tokens.length ≤ 62 ∧
  p.live.table = c.table ∧ p.live.schedule = [c.scheduled, 1] ∧
  Completed w c p.live c.request c.past ∧ Completed w c p.cold (c.request % 2) 0 ∧ Agreement p

abbrev Format (a : Audit) (xs : List Sample) :=
  a.profile.blockSize = 32 ∧ a.profile.numBlocks = 12 ∧ a.windows.length = 2 ∧
  (a.windows[0]?.map Window.shards) ≠ (a.windows[1]?.map Window.shards) ∧
  a.launches.map (fun l => l.call.request) = [0, 1, 2, 3] ∧
  xs.map (fun p => p.live.request) = [0, 1, 2, 3] ∧
  ∀ w ∈ a.windows, 2 ≤ w.shards.length ∧ (∀ d ∈ w.shards, d.rank = 0) ∧
    w.calls.map Call.past = [0, 32] ∧ (w.calls.map Call.tokens).Nodup

abbrev Checked (a : Audit) (xs : List Sample) :=
  ∀ w ∈ a.windows, ∀ c ∈ w.calls, ∃ p ∈ xs, Matched w c p

/-- Check every hit against *the original writer* in the pool history.
    Links include the physical address, values before attention, after
    completion and in an independent no-prefix engine. -/
abbrev Payload (xs : List Sample) (s : Step) (e : Cell) :=
  ∃ writer ∈ xs, ∃ reader ∈ xs,
    writer.live.request = e.writer ∧ writer.live.version = e.version ∧
    writer.live.table.head? = some e.block ∧ writer.live.finished = true ∧
    reader.live.request = s.call.request ∧ reader.live.version = s.launch.version ∧
    reader.live.table.head? = some e.block ∧ reader.live.finished = true ∧
    writer.live.final = reader.live.prefill.before ∧
    reader.live.prefill.before = reader.live.final ∧ reader.live.final = reader.cold.final ∧
    reader.live.output = reader.cold.output

abbrev Retained (a : Audit) (xs : List Sample) :=
  ∀ s ∈ a.steps, ∀ e ∈ s.hits, Payload xs s e

structure Verified (o : Order) (m : Nat) (t : Trace) (cs : List Commitment)
    (a : Audit) (xs : List Sample) : Prop where
  ready : Ready o m t cs a
  shape : Format a xs
  runs : Checked a xs
  cache : Retained a xs

variable {o : Order} {m : Nat} {t : Trace} {cs : List Commitment}
  {a : Audit} {xs : List Sample}

/-- A successful handoff covers every release and every scheduled call.
    Both full forward observations carry the delivered per-layer identity. -/
theorem Verified.each (h : Verified o m t cs a xs) {u : Update} (member : u ∈ t.updates) :
    ∃ w ∈ a.windows, w.version = u.version ∧
      (w.calls.map Call.scheduled).sum = u.stop - u.start ∧
      w.calls.head?.map Call.past = some 0 ∧ (∃ c ∈ w.calls, 0 < c.past) ∧
      ∀ c ∈ w.calls, ∃ p ∈ xs, Matched w c p ∧
        p.live.prefill.shards = (delivered t u).shards ∧
        p.live.decode.shards = (delivered t u).shards := by
  obtain ⟨w, hw, ver, sum, same, first, hit⟩ := h.ready.publication member
  refine ⟨w, hw, ver, sum, first, hit, ?_⟩
  intro c hc
  obtain ⟨p, hp, matched⟩ := h.runs w hw c hc
  have live := matched.2.2.2.2.1
  obtain ⟨_, _, _, _, _, _, _, _, _, _, _, _, _, prefill, decode⟩ := live
  exact ⟨p, hp, matched, prefill.2.2.2.2.2.1.trans same, decode.2.2.2.2.2.1.trans same⟩

/-- A real reported hit identifies an uninterrupted allocation in the
    earlier schedule and a completed call with the same observed KV bytes. -/
theorem Verified.hit (h : Verified o m t cs a xs) {pre post : List Step} {s : Step} {i b : Nat}
    (cut : a.steps = pre ++ s :: post) (used : s.call.hit[i]? = some b) :
    ∃ e, s.hits[i]? = some e ∧ e.block = b ∧ Produced pre e ∧ e.version = s.launch.version ∧
      e.context = s.call.tokens.take ((i + 1) * s.bs) ∧ Payload xs s e := by
  obtain ⟨e, found, addr, produced, _, ver, _, tokens⟩ := h.ready.hit cut used
  exact ⟨e, found, addr, produced, ver, tokens,
    h.cache s (by simp [cut]) e (List.mem_iff_getElem?.mpr ⟨i, found⟩)⟩

end Generation
