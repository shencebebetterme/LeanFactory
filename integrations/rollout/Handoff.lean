import WeightSync
import KVCache

/-!
Release policy for one monitored layer. The load test's basis probes and the
cache's token stream are different observations. Only the release sequence,
shape and the gate/up matrices cross that boundary.
-/
namespace RolloutGate
open KVCache

structure Request where
  request : Nat
  version : Nat
  adapter : Nat
  tokens : List Nat
  past : Nat
  deriving DecidableEq

structure Plan where
  model : List Nat
  layer : Nat
  world : Nat
  rows : Nat
  cols : Nat
  vocab : Nat
  page : Nat
  approved : List Release
  requests : List Request
  deriving DecidableEq

def call (f : Frame) : Request :=
  ⟨f.view.request, f.view.version, f.view.adapter, f.view.tokens, f.past⟩

def source (f : WeightSync.Frame) : Release :=
  ⟨f.version, f.gate.flatten, f.up.flatten⟩

def resident (s : WeightSync.Shape) (f : WeightSync.Frame) : Release :=
  ⟨f.version, (WeightSync.rebuild s f .gate).flatten, (WeightSync.rebuild s f .up).flatten⟩

def consumed (c : Trace) := (c.frames.map Frame.release).eraseReps

def Profile (p : Plan) (w : WeightSync.Trace) (c : Trace) : Prop :=
  p.model ≠ [] ∧ p.layer = 0 ∧ 2 ≤ p.approved.length ∧ p.world = w.shape.world ∧
  p.rows = w.shape.height ∧ p.cols = w.shape.width ∧
  c.layout.projectionRows = p.rows ∧ c.layout.projectionCols = p.cols ∧
  c.layout.vocabSize = p.vocab ∧ c.layout.page = p.page

instance (p : Plan) (w : WeightSync.Trace) (c : Trace) : Decidable (Profile p w c) := by
  unfold Profile
  infer_instance

/-- Existing observations agree on their common prefix. The producer may
be ahead of the consumer. No unpublished release may appear. -/
def Aligned (p : Plan) (w : WeightSync.Trace) (c : Trace) : Prop :=
  Profile p w c ∧ w.frames.map source = p.approved.take w.frames.length ∧
  c.releases = (w.frames.map source).take c.releases.length ∧
  consumed c = c.releases.take (consumed c).length ∧
  c.frames.map call = p.requests.take c.frames.length

instance (p : Plan) (w : WeightSync.Trace) (c : Trace) : Decidable (Aligned p w c) := by
  unfold Aligned
  infer_instance

/-- A directory entry or load without a real forward never counts as consumption. -/
def Complete (p : Plan) (w : WeightSync.Trace) (c : Trace) : Prop :=
  w.frames.map source = p.approved ∧ c.releases = p.approved ∧
  consumed c = p.approved ∧ c.frames.map call = p.requests

instance (p : Plan) (w : WeightSync.Trace) (c : Trace) : Decidable (Complete p w c) := by
  unfold Complete
  infer_instance

/-- The last two calls must test a cold publication and a distinct warm
request. The reader's first lease, causal prefix and K/V payload must occur
in the actual write set of that specific cold request. -/
def canary (c : Trace) : Bool :=
  match c.frames.reverse with
  | warm :: cold :: _ =>
    cold.past == 0 && c.layout.page ≤ warm.past &&
    cold.view.request != warm.view.request &&
    match warm.view.table.head? with
    | none => false
    | some b => (cold.written c.layout).contains ⟨b, warm.view.slice c.layout 0 warm.past⟩
  | _ => false

def Contract (p : Plan) (w : WeightSync.Trace) (c : Trace) : Prop :=
  Aligned p w c ∧ Complete p w c ∧ canary c = true

instance (p : Plan) (w : WeightSync.Trace) (c : Trace) : Decidable (Contract p w c) := by
  unfold Contract
  infer_instance

structure Ready (p : Plan) (w : WeightSync.Trace) (c : Trace) : Prop where
  trainer : WeightSync.Valid w
  cache : Valid c
  linked : Contract p w c

theorem Ready.chain {p w c} (h : Ready p w c) :
    w.frames.map (resident w.shape) = p.approved ∧
    consumed c = w.frames.map (resident w.shape) ∧ c.frames.map call = p.requests := by
  obtain ⟨pub, _, used, requests⟩ := h.linked.2.1
  have rebuild : w.frames.map (resident w.shape) = p.approved := by
    rw [← pub]
    apply List.map_congr_left
    intro f hf
    simp only [resident, (h.trainer.releases f hf).exactSource, WeightSync.Frame.source, source]
  exact ⟨rebuild, used.trans rebuild.symm, requests⟩

/-- The unique owner of every gate/up row has the matching release ID, and
its two physical row offsets contain the actual matrices observed at inference. -/
def Backed (w : WeightSync.Trace) (f : Frame) : Prop :=
  ∃ s ∈ w.frames, s.version = f.view.version ∧ s.gate = f.gate ∧ s.up = f.up ∧
    ∀ i < w.shape.height, ∃ worker ∈ s.workers,
      worker.rank = i / w.shape.blockRows ∧ worker.ack = f.view.version ∧
      worker.fused[i % w.shape.blockRows]? = f.gate[i]? ∧
      worker.fused[w.shape.blockRows + i % w.shape.blockRows]? = f.up[i]? ∧
      ∀ v ∈ s.workers, v.rank * w.shape.blockRows ≤ i →
        i < (v.rank + 1) * w.shape.blockRows → v = worker

theorem Ready.forward {p w c} (h : Ready p w c)
    {pre post : List Event} {f : Frame} (cut : c.events = pre ++ .run f :: post) :
    Backed w f := by
  have seen := h.cache.forward cut
  obtain ⟨pub, inst, _, _⟩ := h.linked.2.1
  rw [inst, ← pub] at seen
  obtain ⟨s, hs, eq⟩ := List.mem_map.mp seen
  have safe := h.trainer.releases s hs
  obtain ⟨_, _, _, _, rows, cols, nr, nc, _⟩ := h.linked.1.1
  have dims {m} (hm : WeightSync.WellSized w.shape m) : c.layout.Sized m :=
    ⟨hm.1.trans (nr.trans rows).symm, fun r hr => (hm.2 r hr).1.trans (nc.trans cols).symm⟩
  have sizes := h.cache.measured cut
  have gate := (dims safe.gate).eq_of_flatten sizes.1 (congrArg Release.gate eq)
  have up := (dims safe.up).eq_of_flatten sizes.2.1 (congrArg Release.up eq)
  have tag : s.version = f.view.version := congrArg Release.version eq
  refine ⟨s, hs, tag, gate, up, ?_⟩
  intro i hi
  obtain ⟨a, ha, rank, cells, owner⟩ := WeightSync.unique_owner h.trainer.positive.2.1
    safe.rankIds (fun v hv => (safe.loaded v hv).2.2.1) i hi
  exact ⟨a, ha, rank, (safe.loaded a ha).1.trans tag,
    by simpa [WeightSync.Part.offset, WeightSync.Frame.source, gate] using cells .gate,
    by simpa [WeightSync.Part.offset, WeightSync.Frame.source, up] using cells .up, owner⟩

/-- Start at a physical allocator/ATen event. At that exact index, recover
the request, ordered token context, lease table, absolute lane offsets and
the producer rank that supplied each row of the actual forward matrices. -/
theorem Ready.launch {p w c} (h : Ready p w c) {a : Audit} (safe : Isolated c a)
    {i : Nat} {entry : Entry} {u : Launch} (found : a.steps[i]? = some entry)
    (run : entry.op = .run u) :
    ∃ f, c.events[i]? = some (.run f) ∧ f.launch = u ∧ Backed w f ∧
      entry.io.ticket = f.view.table ∧ entry.io.lanes = c.layout.lanes f.launch := by
  have pair := congrArg (fun xs => xs[i]?) safe.2.2.2.2
  have current : ∃ f, c.events[i]? = some (.run f) ∧ f.launch = u := by
    cases event : c.events[i]? with
    | none => simp [List.getElem?_map, event, found] at pair
    | some ev =>
      cases ev with
      | run f =>
        simp [List.getElem?_map, event, found, run, Event.operation] at pair
        exact ⟨f, rfl, pair.symm⟩
      | _ => simp [List.getElem?_map, event, found, run, Event.operation] at pair
  obtain ⟨f, event, rfl⟩ := current
  have mem : Event.run f ∈ c.events := List.mem_iff_getElem?.mpr ⟨i, event⟩
  obtain ⟨_, _, cut⟩ := List.mem_iff_append.mp mem
  have io := (safe.2.1.atIndex found).2.1
  rw [run, safe.2.2.1] at io
  exact ⟨f, event, rfl, h.forward cut, congrArg IORecord.ticket io, congrArg IORecord.lanes io⟩

/-- The same producer and physical rank reconstruction cover both ends of
any reused logical page, including pages transferred through earlier forks. -/
theorem Ready.reuse {p w c} (h : Ready p w c) {pre post : List Event} {f : Frame}
    (cut : c.events = pre ++ .run f :: post) {k : Nat} {b : Lease}
    (slot : f.view.table[k]? = some b) (old : k * c.layout.page < f.past) :
    Backed w f ∧ ∃ g, Event.run g ∈ pre ∧ Backed w g ∧
      g.view.version = f.view.version ∧ g.view.adapter = f.view.adapter ∧
      g.gate = f.gate ∧ g.up = f.up ∧
      ∃ q ∈ g.written c.layout, q.content = f.view.slice c.layout k f.past := by
  obtain ⟨g, hg, rest⟩ := h.cache.writer_weights cut slot old
  have mem : Event.run g ∈ c.events := by simp [cut, hg]
  obtain ⟨_, _, prior⟩ := List.mem_iff_append.mp mem
  exact ⟨h.forward cut, g, hg, h.forward prior, rest⟩

theorem Ready.shared {p w c} (h : Ready p w c) :
    ∃ warm cold rest b, c.frames.reverse = warm :: cold :: rest ∧
      cold.past = 0 ∧ c.layout.page ≤ warm.past ∧ cold.view.request ≠ warm.view.request ∧
      warm.view.table.head? = some b ∧
      (⟨b, warm.view.slice c.layout 0 warm.past⟩ : Page) ∈ cold.written c.layout := by
  have probe := h.linked.2.2
  unfold canary at probe
  split at probe
  · rename_i warm cold rest eq
    cases lease : warm.view.table.head? with
    | none => simp [lease] at probe
    | some b =>
      simp [lease] at probe
      exact ⟨warm, cold, rest, b, eq, probe.1.1.1, probe.1.1.2, probe.1.2, lease, probe.2⟩
  · contradiction

end RolloutGate
