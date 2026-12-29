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

def Correct (t : EP.Trace) (rs : List EP.Rank) : Prop :=
  Delivered (network rs) ∧ t.inverse.Perm (List.range (EP.Trace.wire rs).length) ∧
    t.recovered = t.work.map t.receipt ∧
    t.combined = reference (weighted t.gates t.responses) t.selected

theorem end_to_end {t : EP.Trace} {rs : List EP.Rank}
    (wire : Collectives.accept (network rs) = true) (router : t.accept rs = true) :
    Correct t rs :=
  ⟨delivered wire, EP.Trace.inverse_perm router, EP.Trace.recovered_exact router,
    EP.Trace.combined_exact router⟩

open observed

theorem same_capture : network Captured.ranks = Replay.capture := rfl

theorem captured : Correct Captured.trace Captured.ranks :=
  end_to_end (same_capture.symm ▸ Replay.verdict) Captured.verdict

theorem receiver_capture :
    network receiverOnly.Captured.ranks = receiverOnly.Replay.capture ∧
    receiverOnly.Captured.trace = Captured.trace ∧
    receiverOnly.Captured.ranks ≠ Captured.ranks :=
  ⟨rfl, rfl, by decide +kernel⟩

theorem broken_wire :
    Collectives.accept (network receiverOnly.Captured.ranks) = false ∧
    Captured.trace.accept receiverOnly.Captured.ranks = false := by
  rw [receiver_capture.1, ← receiver_capture.2.1]
  exact ⟨receiverOnly.Replay.verdict, receiverOnly.Captured.verdict⟩

theorem changed_capture :
    network bothEnds.Captured.ranks = bothEnds.Replay.capture ∧
    bothEnds.Captured.trace = Captured.trace ∧
    bothEnds.Captured.ranks ≠ Captured.ranks ∧
    bothEnds.Captured.ranks ≠ receiverOnly.Captured.ranks :=
  ⟨rfl, rfl, by decide +kernel, by decide +kernel⟩

theorem wrong_response :
    Delivered (network bothEnds.Captured.ranks) ∧
    Captured.trace.accept bothEnds.Captured.ranks = false := by
  refine ⟨delivered ?_, ?_⟩
  · rw [changed_capture.1]
    exact bothEnds.Replay.verdict
  · rw [← changed_capture.2.1]
    exact bothEnds.Captured.verdict

theorem equal_capture :
    network equalValues.Captured.ranks = equalValues.Replay.capture ∧
    network swappedIDs.Captured.ranks = swappedIDs.Replay.capture ∧
    swappedIDs.Captured.ranks = equalValues.Captured.ranks ∧
    swappedIDs.Captured.trace =
      {equalValues.Captured.trace with inverse := swappedIDs.Captured.trace.inverse} ∧
    swappedIDs.Captured.trace.inverse ≠ equalValues.Captured.trace.inverse :=
  ⟨rfl, rfl, rfl, rfl, by decide +kernel⟩

/-- The faulty capture really has the same final vector as a valid capture.
Two equal response scalars hide a swap in the inverse, even on a correct wire. -/
theorem hidden_swap :
    Correct equalValues.Captured.trace equalValues.Captured.ranks ∧
    Delivered (network swappedIDs.Captured.ranks) ∧
    swappedIDs.Captured.trace.combined = equalValues.Captured.trace.combined ∧
    swappedIDs.Captured.trace.undo swappedIDs.Captured.ranks ≠ swappedIDs.Captured.trace.ordered ∧
    swappedIDs.Captured.trace.accept swappedIDs.Captured.ranks = false := by
  refine ⟨end_to_end ?_ equalValues.Captured.verdict, delivered ?_, rfl,
          by decide +kernel, swappedIDs.Captured.verdict⟩
  · rw [equal_capture.1]
    exact equalValues.Replay.verdict
  · rw [equal_capture.2.1]
    exact swappedIDs.Replay.verdict

end Exchange
