import EvmCases

/-! Optional recheck of both complete EVM confirmations and the 324-byte
    resolver request. The proof leaves only the serialized return value
    to the wire checker. Use the local replay for smaller machines. -/
namespace EvmCases
open Intents
set_option maxHeartbeats 8000000
set_option maxRecDepth 32768

theorem full_confirmed : full.confirmed = true := by decide +kernel
theorem short_confirmed : short.confirmed = true := by decide +kernel
theorem request : order.request = ABI.request order.order := by decide +kernel

theorem delivery_on_response
    (response : order.response = ABI.response (instructions order.order)) :
    EvmLink.verify full order = some claimed ∧ EvmLink.verify short order = none ∧
    SettlementLink.reconcile short.trace order = some claimed := by
  have wire : wireMatches := ⟨request, response⟩
  exact ⟨full_delivery full_confirmed wire, short_rejected, (matched wire).2⟩

end EvmCases
