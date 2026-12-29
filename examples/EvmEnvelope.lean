import EvmCases
import Wallet.Evidence

/-! Close both complete EVM confirmations, the 324-byte request and
    all 3840 bytes of the observed resolver return value. -/
namespace EvmCases
open Intents Wallet.Evm
set_option maxHeartbeats 8000000
set_option maxRecDepth 32768

theorem full_valid : full.valid = true := by
  apply Capture.valid_iff.mpr
  refine ⟨by decide +kernel, by decide +kernel, by decide +kernel, ?_, ?_,
    by decide +kernel, by decide +kernel, by rfl⟩
  · simp only [Capture.binding, full, List.all_cons, List.all_nil, Bool.and_eq_true,
      Transaction.bound, decide_eq_true_eq, and_true]
    repeat' first | rfl | apply And.intro | decide +kernel
  · exact Capture.envelope_of (by rfl)

theorem full_confirmed : full.confirmed = true :=
  Bool.and_eq_true_iff.mpr ⟨full_valid, confirmed_traces.1⟩

theorem short_valid : short.valid = true := by
  apply Capture.valid_iff.mpr
  refine ⟨by decide +kernel, by decide +kernel, by decide +kernel, ?_, ?_,
    by decide +kernel, by decide +kernel, by rfl⟩
  · simp only [Capture.binding, short, List.all_cons, List.all_nil, Bool.and_eq_true,
      Transaction.bound, decide_eq_true_eq, and_true]
    repeat' first | rfl | apply And.intro | decide +kernel
  · exact Capture.envelope_of (by rfl)

theorem short_confirmed : short.confirmed = true :=
  Bool.and_eq_true_iff.mpr ⟨short_valid, confirmed_traces.2⟩

theorem request : order.request = ABI.request order.order := by decide +kernel

theorem response_chunks : responsePieces =
    (ABI.responseData (instructions order.order)).map (fun x => ABI.hex x.1 x.2) := by
  decide +kernel

theorem response : order.response = ABI.response (instructions order.order) :=
  congrArg (fun xs => "0x" ++ String.join xs) response_chunks

/-- The second world also confirms the transaction and matches its call.
    Only the first proves the required transfer. -/
theorem delivery :
    full.Evidence ∧ short.Evidence ∧ full.confirmed = true ∧ short.confirmed = true ∧
    EvmLink.verify full order = some claimed ∧ EvmLink.verify short order = none ∧
    SettlementLink.reconcile short.trace order = some claimed := by
  have wire : wireMatches := ⟨request, response⟩
  exact ⟨Capture.evidence full_valid, Capture.evidence short_valid, full_confirmed,
    short_confirmed, full_delivery full_confirmed wire, short_rejected, (matched wire).2⟩

end EvmCases
