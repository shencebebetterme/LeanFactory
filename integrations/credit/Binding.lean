import Projection
import CCTP.RPC

/-! Shared transaction witnesses. Each side recomputes from a different input
format. The only position parameter is the one present in the actual log. -/
namespace DirectCredit
open StablecoinLedger

structure Both (b : CCTP.RPC.Window) (c : Rpc.Capture) (m : Trace) : Prop where
  bridge : CCTP.RPC.Valid b
  merchant : Rpc.MintValid m
  evidence : Rpc.Bound c m

theorem Both.facts {b : CCTP.RPC.Window} {c : Rpc.Capture} {m : Trace}
    (h : Both b c m) : Local (pair b c m) := by
  refine ⟨h.bridge.legacy, ?_, h.merchant.2.1, h.merchant.2.2⟩
  change ((b.credits.map entry).map Entry.credit).Perm b.trace.journal
  rw [List.map_map]
  exact h.bridge.postings

/-- A particular successful, unremoved mint in the merchant's final raw snapshot.
The hash occurs in the right transaction slot, and the log index is block-wide. -/
def SameLog (c : Rpc.Capture) (x : CCTP.RPC.Credit) : Prop :=
  ∃ v, c.views.getLast? = some v ∧
    ∃ y ∈ v.blocks, ∃ r ∈ y.receipts, ∃ l ∈ r.logs,
      y.hash = x.key.blockHash ∧ y.height = x.key.blockNumber ∧
      y.transactions[x.key.transactionIndex]? = some x.key.transactionHash ∧
      r.txHash = x.key.transactionHash ∧ r.txIndex = x.key.transactionIndex ∧
      r.success = true ∧ l.removed = false ∧
      l.index = x.key.logIndex ∧ l.emitter = x.posting.token ∧
      l.topics = [Rpc.signature, 0, x.posting.beneficiary] ∧ l.word = some x.posting.net

private theorem selected {l : Rpc.Log} {p : Policy} {e : Transfer}
    (pick : l.transfer p = some e) :
    l.key p.chainId = e.key ∧ l.topics = [Rpc.signature, e.sender, e.recipient] ∧
      l.word = some e.units := by
  unfold Rpc.Log.transfer at pick
  split at pick
  · rename_i sig src dst units topics word
    split at pick
    · rename_i observed
      cases pick
      exact ⟨rfl, by rw [topics, observed.2.1], word⟩
    · contradiction
  · contradiction

theorem same_log {b : CCTP.RPC.Window} {c : Rpc.Capture} {m : Trace}
    (h : Both b c m) (headers : Headers b c) {x : CCTP.RPC.Credit}
    (loc : CCTP.RPC.Located b x) (seen : (entry x).position ∈ positions c) :
    SameLog c x := by
  unfold positions at seen
  cases last : c.views.getLast? with
  | none => simp [last] at seen
  | some v =>
    have hv : v ∈ c.views := by
      obtain ⟨pre, eq⟩ := List.getLast?_eq_some_iff.mp last
      simp [eq]
    simp only [last] at seen
    obtain ⟨l, logs, eq⟩ := List.mem_filterMap.mp seen
    obtain ⟨r, receipts, hl⟩ := List.mem_flatMap.mp logs
    obtain ⟨y, hy, hr⟩ := List.mem_flatMap.mp receipts
    obtain ⟨e, picked, position⟩ := Option.map_eq_some_iff.mp eq
    have height : l.height = x.key.blockNumber := congrArg Position.height position
    have index : l.txIndex = x.key.transactionIndex := congrArg Position.index position
    have transfer : e = (entry x).transfer := congrArg Position.event position
    subst e
    obtain ⟨key, topics, word⟩ := selected picked
    obtain ⟨_, _, _, _, _, _, _, blocks, _⟩ := h.evidence.1.2.2.2.2 v hv
    obtain ⟨rhash, rheight, failed, valid⟩ := (blocks y hy).2.2.2.2 r hr
    obtain ⟨tx, slot, hash, number, removed, _⟩ := valid l hl
    have success : r.success = true := by
      cases s : r.success with
      | true => rfl
      | false => rw [failed s] at hl; contradiction
    have block : y.hash = x.key.blockHash :=
      (hash.trans rhash).symm.trans (congrArg Key.blockHash key)
    obtain ⟨original, ho, point, atIndex⟩ := loc.block
    have common := headers v hv y hy original ho
      ((congrArg CCTP.RPC.Point.hash point).trans block.symm)
    exact ⟨v, last, y, hy, r, hr, l, hl, block,
      (number.trans rheight).symm.trans height, by rw [← common.2.2]; exact atIndex,
      tx.symm.trans (congrArg Key.txHash key), slot.symm.trans index, success, removed,
      congrArg Key.logIndex key, congrArg Key.token key, topics, word⟩

structure Aligned (b : CCTP.RPC.Window) (c : Rpc.Capture) (m : Trace) (d : Images) : Prop extends Both b c m where
  images : Covered b c d
  metadata : Metadata b c d
  reviewed : Reviewed (pair b c m)

theorem aligned {b : CCTP.RPC.Window} {c : Rpc.Capture} {m : Trace} {d : Images}
    (h : Both b c m) (bound : Covered b c d) (ok : (tests b c m d).all id = true) : Aligned b c m d :=
  ⟨h, bound, (tests_iff.mp ok).1, review h.facts (tests_iff.mp ok).2⟩

/-- Authorize only an entirely reconciled and confirmed batch. -/
structure Release (b : CCTP.RPC.Window) (c : Rpc.Capture) (m : Trace) (d : Images) : Prop
    extends Aligned b c m d where
  closed : Rpc.closed m = true
  paid : Paid (pair b c m)
  currentDepth : CurrentDepth b (pair b c m)
  same : ∀ x ∈ b.credits, SameLog c x

theorem release {b : CCTP.RPC.Window} {c : Rpc.Capture} {m : Trace} {d : Images}
    (h : Aligned b c m d) (ok : Ready b (pair b c m)) (closed : Rpc.closed m = true) :
    Release b c m d := by
  have settled := paid h.reviewed ok.1
  refine ⟨h, closed, settled, ok.2, ?_⟩
  intro x hx
  have he : entry x ∈ (pair b c m).entries := List.mem_map_of_mem hx
  exact same_log h.toBoth h.metadata.2.2.1 (h.bridge.transfers x hx).1
    (settled.required he).2.2.2.1

open CCTP.RPC in
/-- These four events, the beneficiary Transfer, the bridge receipt, historical
balance observation and merchant ledger row all concern one and the same credit. -/
structure Direct (b : CCTP.RPC.Window) (c : Rpc.Capture) (m : Trace)
    (burn : CCTP.Burn) (x : CCTP.RPC.Credit) : Prop where
  location : Located b x
  balances : Observed b x
  log : SameLog c x
  order : x.posting.order = burn.order
  beneficiary : x.posting.beneficiary = burn.beneficiary
  invoice : (entry x).invoice ∈ m.policy.orders
  posting : net (assigned (entry x).key (fun id => id == burn.order)) (m.frames.flatMap Frame.batch) =
    (x.posting.net : Int)
  events : ∃ s ∈ b.outgoing, ∃ d ∈ b.incoming,
    s.burn = burn ∧ d.credit b.policy = x ∧
    Recorded b.source b.policy.sourceDepth s.call (ABI.sent b.policy burn) ∧
    Recorded b.source b.policy.sourceDepth s.call (ABI.deposit b.policy burn) ∧
    Recorded b.destination b.policy.destinationDepth d.call (ABI.minted b.policy d.receipt) ∧
    Recorded b.destination b.policy.destinationDepth d.call (ABI.received b.policy d.receipt) ∧
    CCTP.Wire.pack d.receipt.intent CCTP.Wire.empty = burn.message ∧
    d.receipt.nonce = x.posting.nonce ∧ x.posting.net + d.receipt.fee = burn.debit ∧
    d.receipt.fee ≤ burn.maxFee ∧ burn.minimum ≤ d.receipt.finality

theorem Release.direct {b : CCTP.RPC.Window} {c : Rpc.Capture} {m : Trace} {d : Images}
    (h : Release b c m d) (burn : CCTP.Burn) (hb : burn ∈ b.trace.burns) :
    ∃ x ∈ b.credits, Direct b c m burn x := by
  obtain ⟨s, hs, d, hd, source, bytes, order, sent, deposited, minted, received, loc, balances⟩ :=
    h.bridge.provenance hb
  obtain ⟨r, _, _, _, recipient, _, debit, _, cap, finality, only, _⟩ :=
    h.bridge.legacy.settlements burn hb
  have seen : d.receipt ∈ b.trace.receipts :=
    h.bridge.projects.2.1 ▸ List.mem_map_of_mem hd
  have same := only d.receipt seen order
  subst r
  obtain ⟨credit, fee, _⟩ := h.bridge.legacy.effects _ seen
  rw [credit, fee] at debit
  rw [fee] at cap
  have hx : d.credit b.policy ∈ b.credits := List.mem_map_of_mem hd
  have he : entry (d.credit b.policy) ∈ (pair b c m).entries := List.mem_map_of_mem hx
  have required := h.paid.required he
  refine ⟨_, hx, loc, balances, h.same _ hx, order, recipient, required.1, ?_,
    s, hs, d, hd, source, rfl, sent, deposited, minted, received, bytes, rfl, debit, cap, finality⟩
  rw [← order]
  exact required.2.2.2.2

/-- The reverse implication rules out a published credit with no source burn. -/
theorem Release.funded {b : CCTP.RPC.Window} {c : Rpc.Capture} {m : Trace} {d : Images}
    (h : Release b c m d) {x : CCTP.RPC.Credit} (hx : x ∈ b.credits) :
    ∃ burn ∈ b.trace.burns, Direct b c m burn x := by
  have seen := hx
  obtain ⟨d, hd, rfl⟩ := List.mem_map.mp hx
  have hr : d.receipt ∈ b.trace.receipts :=
    h.bridge.projects.2.1 ▸ List.mem_map_of_mem hd
  have origin := h.bridge.legacy.messages.mem_iff.mpr (List.mem_map_of_mem hr)
  obtain ⟨burn, hb, intent⟩ := List.mem_map.mp origin
  obtain ⟨y, hy, paid⟩ := h.direct burn hb
  have key : y.posting.order = (d.credit b.policy).posting.order :=
    paid.order.trans (congrArg CCTP.Wire.Intent.order intent)
  have distinct := (h.bridge.postings.map CCTP.Posting.order).symm.nodup h.bridge.legacy.journalOrders
  rw [List.map_map] at distinct
  have equal : y = d.credit b.policy := unique_by_value distinct hy seen key
  exact ⟨burn, hb, equal ▸ paid⟩

def consumption (b : CCTP.RPC.Window) (x : CCTP.RPC.Credit) : List Nat :=
  [b.policy.route.source, x.posting.nonce, x.key.chainId, x.key.transactionHash, x.key.logIndex]

/-- Check the exact ordered rows consumed by the portfolio deduplication step. -/
theorem Release.exported {b : CCTP.RPC.Window} {c : Rpc.Capture} {m : Trace} {d : Images}
    (h : Release b c m d) {row : List Nat} (member : row ∈ b.credits.map (consumption b)) :
    ∃ x ∈ b.credits, row = consumption b x ∧ ∃ burn ∈ b.trace.burns, Direct b c m burn x := by
  obtain ⟨x, hx, rfl⟩ := List.mem_map.mp member
  exact ⟨x, hx, rfl, h.funded hx⟩

theorem disagree {b : CCTP.RPC.Window} {c : Rpc.Capture} {m : Trace} {d : Images}
    (bad : (tests b c m d).all id = false) : ¬ Release b c m d :=
  fun h => Bool.false_ne_true (bad.symm.trans (tests_iff.mpr ⟨h.metadata, h.reviewed.compatible⟩))

end DirectCredit
