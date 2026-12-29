import WorkerCase

/- Re-encode the three int64 all-to-all rounds from the typed worker view.
   Each equality below compares this encoding with an independently decoded
   collectives certificate. No serialized buffer or proof is read by Lean. -/
namespace WorkerExchange
open Moe.Workers

def event (encode : α → List Int) (e : Moe.Workers.Exchange α) : Collectives.Event :=
  ⟨.allToAll, .int64, e.input.flatMap encode, e.output.flatMap encode, e.send, e.recv, none⟩

def counts (n : Nat) : List Int := [n]
def packet (p : Packet) : List Int := p.job :: p.row :: p.features
def reply (p : Reply) : List Int := [p.1, p.2]

def rank (w : Worker) : Collectives.Rank :=
  ⟨w.rank, [event counts w.counts, event packet w.dispatch, event reply w.back]⟩

def network (t : Trace) : Collectives.Trace :=
  ⟨t.peers, t.workers.map rank⟩

theorem reply_words {xs : List Reply} {i : Nat} {a : Reply} (h : xs[i]? = some a) :
    (xs.flatMap reply)[2*i]? = some (Int.ofNat a.1) ∧
    (xs.flatMap reply)[2*i+1]? = some a.2 := by
  induction xs generalizing i with
  | nil => simp at h
  | cons x xs ih =>
    cases i with
    | zero => simp at h; subst x; exact ⟨rfl, rfl⟩
    | succ i =>
      rw [show 2*(i+1) = 2*i+1+1 by omega]
      simpa only [List.flatMap_cons, reply, List.cons_append, List.nil_append, List.getElem?_cons_succ]
        using ih (i := i) h

/-- The flattened send words of a live slot belong to that job at its
    return offset. The returned scalar also occupies the recorded job's
    position in the source order. -/
def Located (c : Collectives.Trace) (t : Trace) (r i : Nat) (x : Run) : Prop :=
  ∃ e : Collectives.Event, (c.ranks[r]?.bind fun a => a.events[2]?) = some e ∧
    e.input[2*i]? = some (Int.ofNat x.packet.job) ∧
    e.input[2*i+1]? = some x.value ∧ t.restored[x.packet.job]? = some x.value

def Correct (c : Collectives.Trace) (t : Trace) : Prop :=
  Collectives.Verified c ∧ t.combined = t.single ∧
    t.restored = t.work.map t.response ∧
    ∀ r ∈ t.peers, ∀ x i, (x, i) ∈ (t.worker r).runs → t.Linked r i x ∧ Located c t r i x

theorem joint {t : Trace} {c : Collectives.Trace} (same : network t = c)
    (wire : Collectives.accept c = true) (worker : t.verdict = .ok) : Correct c t := by
  have h := Trace.sound worker
  refine ⟨Collectives.accepted_semantics wire, h.1, h.2.1, ?_⟩
  intro r hr x i hx
  have slot := Trace.slot_provenance (Trace.valid worker) hr hx
  have words := reply_words slot.2.2.2.1
  refine ⟨slot, event reply (t.worker r).back, ?_, words.1, words.2, slot.2.2.2.2.2.2.2.1⟩
  have bound : r < t.workers.length := List.mem_range.mp hr
  rw [← same]
  simp [network, List.getElem?_eq_getElem bound, rank, Trace.worker]

set_option maxRecDepth 65536
set_option maxHeartbeats 24000000

theorem twoWire : network two.WorkerReplay.sample = two.Replay.capture := rfl

theorem twoRanks : Correct two.Replay.capture two.WorkerReplay.sample :=
  joint twoWire two.Replay.verdict two.WorkerReplay.checked

theorem emptyWire : network empty.WorkerReplay.sample = empty.Replay.capture := rfl

theorem emptyRanks : Correct empty.Replay.capture empty.WorkerReplay.sample :=
  joint emptyWire empty.Replay.verdict empty.WorkerReplay.checked

theorem fourWire : network four.WorkerReplay.sample = four.Replay.capture := rfl

theorem fourRanks : Correct four.Replay.capture four.WorkerReplay.sample :=
  joint fourWire four.Replay.verdict four.WorkerReplay.checked

theorem wrongReadWire : network wrongRead.WorkerReplay.sample = wrongRead.Replay.capture := rfl

theorem wrongWriteWire : network wrongWrite.WorkerReplay.sample = wrongWrite.Replay.capture := rfl

theorem moved :
    two.WorkerReplay.sample.world = 2 ∧ four.WorkerReplay.sample.world = 4 ∧
    two.WorkerReplay.sample.sources ≠ four.WorkerReplay.sample.sources ∧
    two.WorkerReplay.sample.combined = four.WorkerReplay.sample.combined ∧
    two.WorkerReplay.sample.restored = four.WorkerReplay.sample.restored := by
  refine ⟨rfl, rfl, by decide +kernel, ?_⟩
  apply Trace.redistribute two.WorkerReplay.checked four.WorkerReplay.checked <;> rfl

/-- Every transport word, every activated hidden vector, every restored
    response and the final totals agree, yet a worker read the wrong packet. -/
theorem masked :
    wrongRead.Replay.capture = two.Replay.capture ∧
    Collectives.Verified (network wrongRead.WorkerReplay.sample) ∧
    wrongRead.WorkerReplay.sample.observed.map Run.hidden =
      two.WorkerReplay.sample.observed.map Run.hidden ∧
    wrongRead.WorkerReplay.sample.restored = two.WorkerReplay.sample.restored ∧
    wrongRead.WorkerReplay.sample.combined = two.WorkerReplay.sample.combined ∧
    ¬Correct wrongRead.Replay.capture wrongRead.WorkerReplay.sample := by
  refine ⟨rfl, wrongReadWire.symm ▸ wrongRead.Replay.semantics, rfl, rfl, rfl, ?_⟩
  intro good
  let w := wrongRead.WorkerReplay.sample.worker 1
  let x := w.runs[0].1
  have mem : (x, 1) ∈ w.runs := List.getElem_mem (l := w.runs) (n := 0) (by decide +kernel)
  have linked := (good.2.2.2 1 (by decide +kernel) x 1 mem).1
  exact absurd linked.2.2.1 (by decide +kernel)

/-- A consistent transport can also carry an incorrect model response. -/
theorem propagated :
    Collectives.Verified (network wrongWrite.WorkerReplay.sample) ∧
    wrongWrite.WorkerReplay.sample.combined[2]? = some 2 ∧
    wrongWrite.WorkerReplay.sample.single[2]? = some (-1) ∧
    ¬Correct wrongWrite.Replay.capture wrongWrite.WorkerReplay.sample :=
  ⟨wrongWriteWire.symm ▸ wrongWrite.Replay.semantics, rfl, by decide +kernel,
    fun h => absurd h.2.1 (by decide +kernel)⟩

end WorkerExchange
