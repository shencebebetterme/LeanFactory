import ResumeSFT
import CapturedA
import CapturedB
import CapturedBatch
import CapturedWindow

/-! The imported declarations are emitted locally by the pinned executables.
    The kernel checks both positive cases and a cross-checkpoint witness. -/
namespace ResumeCases
open ResumeSFT SFTReplay
set_option maxHeartbeats 8000000
set_option maxRecDepth 16384

theorem checkedA :
    accept A.record A.RestoreEvidence.src 0 2 A.RestoreEvidence.samples src observed = true := by
  exact Bool.and_eq_true_iff.mpr ⟨Bool.and_eq_true_iff.mpr
    ⟨Bool.and_eq_true_iff.mpr ⟨(Lora.Case.valid_iff _).mpr A.replay, A.RestoreEvidence.accepted⟩,
      by decide +kernel⟩, accepted⟩

theorem checkedB :
    accept B.record B.RestoreEvidence.src 0 2 B.RestoreEvidence.samples src observed = true := by
  exact Bool.and_eq_true_iff.mpr ⟨Bool.and_eq_true_iff.mpr
    ⟨Bool.and_eq_true_iff.mpr ⟨(Lora.Case.valid_iff _).mpr B.replay, B.RestoreEvidence.accepted⟩,
      by decide +kernel⟩, accepted⟩

theorem recovered (encode : Nat → List Nat → Lora.Vec A.record.i)
    (cost : Int → Lora.Vec A.record.o → Rat) :
    Packing.SFT.accumulated (score encode cost (logits A.record A.RestoreEvidence.samples))
        src observed =
    Packing.SFT.independentMean
      (score encode cost (Lora.separate A.record.base A.record.adapter A.record.bias)) src.samples :=
  (recovered_sft checkedA encode cost).2

open JoinedReplay in
theorem two_ranks (encode : Nat → List Nat → Lora.Vec A.record.i)
    (cost : Int → Lora.Vec A.record.o → Rat) :
    Packing.Accumulation.distributed window ddp (Packing.SFT.contribution JoinedReplay.src sft window
      (score encode cost (logits A.record A.RestoreEvidence.samples))) =
    Packing.SFT.independentMean
      (score encode cost (Lora.separate A.record.base A.record.adapter A.record.bias))
      JoinedReplay.src.samples := by
  apply recovered_ddp (file := A.RestoreEvidence.src) (axis := 0) (world := 2)
    _ JoinedReplay.accepted
  exact Bool.and_eq_true_iff.mpr ⟨(Bool.and_eq_true_iff.mp checkedA).1,
    (Packing.SFT.checkWindow_iff.mp JoinedReplay.accepted).1.1⟩

theorem shared_probe :
    A.record.input = B.record.input ∧ A.record.output = B.record.output := by
  exact ⟨rfl, rfl⟩

theorem wrong_pair : binds A.record B.RestoreEvidence.src = false := by decide +kernel

theorem exact_values :
    logits A.record A.RestoreEvidence.samples (Lora.basis (2 : Fin 4)) (0 : Fin 16) = -17/32 ∧
    logits A.record B.RestoreEvidence.samples (Lora.basis (2 : Fin 4)) (0 : Fin 16) = 19/32 := by
  decide +kernel

theorem wrong_projection :
    logits A.record B.RestoreEvidence.samples (Lora.basis (2 : Fin 4)) (0 : Fin 16) ≠
      Lora.separate A.record.base A.record.adapter A.record.bias (Lora.basis (2 : Fin 4)) (0 : Fin 16) :=
  basis_witness (model := A.record) B.RestoreEvidence.accepted
    ((Lora.Case.valid_iff _).mpr A.replay) (0 : Fin 16) (2 : Fin 4) rfl (actual := 19/32)
    (by decide +kernel) (by decide +kernel)

end ResumeCases
