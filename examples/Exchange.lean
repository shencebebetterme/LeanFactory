import Collectives
import ExpertCase

/- Both checks use the same rank records. The adapter fixes int64, two
all-to-all rounds and a process group numbered consecutively from zero. -/
namespace Exchange
open Moe Moe.EP
open Collectives (offset)

def event (e : EP.Event) : Collectives.Event :=
  ⟨.allToAll, .int64, e.input, e.output, e.send, e.recv, none⟩

def network (rs : List EP.Rank) : Collectives.Trace :=
  ⟨List.range rs.length, rs.map fun r => ⟨r.rank, [event r.dispatch, event r.back]⟩⟩

def Delivered (t : Collectives.Trace) : Prop :=
  ∀ k i j u : Nat, k < t.rounds → i < t.group.length → j < t.group.length →
    let a := (t.eventsAt k).getD i default
    let b := (t.eventsAt k).getD j default
    u < a.send.getD j 0 →
    ∃ x, a.input[offset a.send j + u]? = some x ∧
         b.output[offset b.recv i + u]? = some x

theorem delivered {rs : List EP.Rank} (h : Collectives.accept (network rs) = true) :
    Delivered (network rs) := by
  intro k i j u hk hi hj a b hu
  apply Collectives.accepted_transfer h hk hi hj _ hu
  have pos : i < rs.length := by simpa [network] using hi
  have round := (Collectives.participation h).2.2 _ (List.getElem_mem
    (l := (network rs).ranks) (n := i) (by simpa [network] using pos))
  simp [network] at round
  change 2 = (network rs).rounds at round
  have bound : k < 2 := by rw [← round] at hk; exact hk
  rcases (show k = 0 ∨ k = 1 by omega) with rfl | rfl <;>
    simp [Collectives.Trace.eventsAt, network, List.getD_eq_getElem?_getD, pos, event] <;> decide

theorem end_to_end {t : EP.Trace} {rs : List EP.Rank}
    (wire : Collectives.accept (network rs) = true) (router : t.accept rs = true) :
    Delivered (network rs) ∧ t.undo rs = t.ordered ∧
      t.combined = reference (weighted t.gates t.responses) t.selected :=
  ⟨delivered wire, (EP.Trace.transport_exact router).2, EP.Trace.combined_exact router⟩

open observed

theorem same_capture : network Captured.ranks = Replay.capture := rfl

theorem captured :
    Delivered (network Captured.ranks) ∧ Captured.trace.undo Captured.ranks = Captured.trace.ordered ∧
    Captured.trace.combined = reference (weighted Captured.trace.gates Captured.trace.responses)
      Captured.trace.selected := by
  exact end_to_end (same_capture.symm ▸ Replay.verdict) Captured.verdict

theorem broken_wire :
    Collectives.accept (network receiverOnly.Captured.ranks) = false ∧
    Captured.trace.accept receiverOnly.Captured.ranks = false :=
  ⟨receiverOnly.Replay.verdict, receiverOnly.Captured.verdict⟩

/-- Both decoders see the same changed response. Delivery is exact,
but these ranks cannot describe the original expert computation. -/
theorem wrong_response :
    Delivered (network bothEnds.Captured.ranks) ∧
    Captured.trace.accept bothEnds.Captured.ranks = false :=
  ⟨delivered bothEnds.Replay.verdict, bothEnds.Captured.verdict⟩

end Exchange
