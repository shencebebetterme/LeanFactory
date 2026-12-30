import Binding
import CCTP.Iris

namespace DirectCredit

/-- If an Iris archive was supplied, the exact window checked against the
API observations must be the one used to approve the merchant journal. -/
structure IrisRelease (i : CCTP.Iris.Batch) (b : CCTP.RPC.Window)
    (c : StablecoinLedger.Rpc.Capture) (m : StablecoinLedger.Trace) (d : Images) : Prop where
  archive : CCTP.Iris.Valid i
  attached : i.window = b
  released : Release b c m d

/-- The recorded API response and its attestation explain the very same
destination transaction and mint as the booked credit for this source order. -/
theorem IrisRelease.trace {i : CCTP.Iris.Batch} {b : CCTP.RPC.Window}
    {c : StablecoinLedger.Rpc.Capture} {m : StablecoinLedger.Trace} {d : Images}
    (h : IrisRelease i b c m d) {o : CCTP.Iris.Order} (ho : o ∈ i.orders) :
    ∃ s r a, CCTP.Iris.Connected i o s r a ∧
      Direct i.window c m s.burn (a.credit i.window.policy) := by
  obtain ⟨s, r, a, connected⟩ := h.archive.paid o ho
  have paid := h.released
  rw [← h.attached] at paid
  have hb : s.burn ∈ i.window.trace.burns := by
    rw [← h.archive.rpc.projects.1]
    exact List.mem_map_of_mem connected.burn
  obtain ⟨x, _, direct⟩ := paid.direct s.burn hb
  have identity := connected.unique x direct.location.booked (Or.inl (direct.order.trans connected.order))
  exact ⟨s, r, a, connected, identity ▸ direct⟩

end DirectCredit
