import Checkpoint
import Addresses
import Mismatch
import Dispatch
import Split

/-!
Reconcile all four generated certificates with the typed examples. A change
that is internally consistent within one certificate can still break a link.
-/
namespace Replay
open Handoff Fixture

def rows : List Row :=
  [⟨255,255,127,0⟩, ⟨255,255,128,0⟩, ⟨254,255,192,17⟩, ⟨0,0,1,255⟩, ⟨0,0,1,1⟩]

def original : DeploymentAudit.Source :=
  ⟨"router", "x", 0, 4, [[127,127,0,0], [64,64,1,0], [0,0,0,1]]⟩

def split : DeploymentAudit.Target :=
  ⟨"router", "x", 0, [true,true,false,false],
   [⟨[64,64,0,0],[63,63]⟩, ⟨[64,64,1,0],[0,0]⟩, ⟨[0,0,0,1],[0,0]⟩]⟩

theorem stored_plan : DeploymentAudit.Certified [original] [split] 126 := by
  have h := ProjectionEvidence.deployment
  rw [show ProjectionEvidence.sources = [original] from by decide +kernel,
      show ProjectionEvidence.targets = [split] from by decide +kernel] at h
  exact h

theorem all_addresses (p : shape.DstBlock) :
    Evidence.inputTensor.address (coord p) = ↑(shape.targetScaleLayout.slot p).val ∧
    0 ≤ Evidence.inputTensor.address (coord p) ∧
    Evidence.inputTensor.address (coord p) + 1 ≤ shape.targetScales := by
  constructor
  · rw [← DLPack.Tensor.address_eq]
    exact scale_address p
  · exact Evidence.safe _ (legal p)

set_option maxRecDepth 16000 in
set_option maxHeartbeats 3000000 in
theorem live_coordinates :
    Evidence.indices = List.ofFn (fun i : Fin shape.sourceScales =>
      coord (shape.live (shape.sourceScaleLayout.point i))) := by
  decide +kernel

theorem rejected_byte (t : ModelConversion.Target shape)
    (changed : t.scales.get ⟨24, by decide⟩ = 127) :
    ModelConversion.audit source t ≠ none := by
  apply ConversionWitness.reject _ _ _ changed
  change source.scale (0,3,0) = 126
  simp only [ModelConversion.Source.scale, source, ModelConversion.Layout.read_write]
  decide +kernel

theorem grid : Moe.check 3 Captured.width (selected rows) Captured.grid = true := by
  have hs : Captured.scores = logits gold rows := by decide +kernel
  have h := Moe.accept_grid Captured.verdict
  rw [hs] at h
  rw [← route_eq]
  exact h

/-- Even unused response cells must belong to this checkpoint. -/
def aligned (d : Option Moe.Data) : Bool :=
  d.map Moe.Data.responses == some (List.replicate rows.length [value 0, value 1, value 2]) &&
  d.map Moe.Data.gates == some (List.replicate rows.length [1,1,1])

theorem input_tables : aligned Captured.values = true := by decide +kernel

/-- Perturb only token 0's unused expert 2. The dispatch, worker readings
    and claimed outputs are still valid in isolation. The joint check fails. -/
def other : Option Moe.Data := Captured.values.map fun d =>
  { d with responses := d.responses.modify 0 fun row => row.modify 2 (· + 1) }

theorem unobserved :
    Moe.accept Captured.n Captured.k Captured.width Captured.scores Captured.grid other = true ∧
    aligned other = false := by decide +kernel

/-- The stored physical grid evaluated with the actual converted affine
    row in place of the response table supplied to the dispatcher. -/
theorem final_values :
    Moe.combine (targetValues source.pack 3 (fun _ => input) (fun _ _ => 1))
      Captured.grid rows.length =
    [15627, 15627, 15627, -41186, -23022].map (fun x : Int => x * 2^128) := by
  rw [checked_output _ accepted _ _ grid]
  decide +kernel

theorem reported :
    (Captured.values.bind Moe.Data.claimed).map (fun ys => ys.map (fun x => x * 2^128)) =
      some (Moe.combine (targetValues source.pack 3 (fun _ => input) (fun _ _ => 1))
        Captured.grid rows.length) := by
  rw [final_values]
  decide +kernel

end Replay

#print axioms Replay.stored_plan
#print axioms Replay.all_addresses
#print axioms Replay.live_coordinates
#print axioms Replay.rejected_byte
#print axioms Replay.input_tables
#print axioms Replay.unobserved
#print axioms Replay.reported
