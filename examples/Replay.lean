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

/-- The stored physical grid evaluated with the actual converted affine
    row in place of the response table supplied to the dispatcher. -/
theorem final_values :
    Moe.combine (targetValues source.pack 3 (fun _ => input) (fun _ _ => 1))
      Captured.grid rows.length =
    [15627, 15627, 15627, -41186, -23022].map (fun x : Int => x * 2^128) := by
  rw [checked_output _ accepted _ _ grid]
  decide +kernel

end Replay

#print axioms Replay.stored_plan
#print axioms Replay.all_addresses
#print axioms Replay.rejected_byte
#print axioms Replay.final_values
