import BranchCases

/-!
An unfiltered range scan and wallet confirmations from the same Anvil fork.
The common inputs below concern headers and receipt logs only. In particular
neither the range response nor any wallet wait is copied into the hypotheses.
-/
namespace Branch

open Reorg.Receipts Wallet.Delivery

set_option maxHeartbeats 16000000
set_option maxRecDepth 64000

/-- The pinned RPC decoders check hex syntax and the widths of identities
    and topics. A general log may carry an arbitrary byte sequence. -/
def fullWord (e : Reorg.Entry) : Bool := e.data.length == 2 + 2 * 32

/-- Numeric projection alone does not preserve leading zeroes. -/
def number (s : String) : Nat :=
  (s.toList.drop 2).foldl (fun n c =>
    n * 16 + if c.isDigit then c.toNat - '0'.toNat else c.toLower.toNat - 'a'.toNat + 10) 0

def decode (e : Reorg.Entry) : Event :=
  ⟨⟨e.height, number e.blockHash, e.txIndex, number e.txHash⟩, e.index, false,
    number e.address, e.topics.map number, number e.data⟩

abbrev Header := Nat × Nat × Nat × List Nat

def rpcHeader (b : Frame) : Header :=
  (b.height, number b.hash, number b.parent, b.transactions.map number)

def walletHeader (b : Block) : Header :=
  (b.height, b.hash, b.parent, b.hashes)

abbrev Tx := Position × Bool × List Event

def rpcTx (r : Reorg.Receipts.Receipt) : Tx :=
  (⟨r.height, number r.blockHash, r.txIndex, number r.txHash⟩, r.success, r.logs.map decode)

def walletTx (r : Row) : Tx :=
  (r.receipt.location, r.receipt.success, r.receipt.logs)

def rpcFrame (b : Frame) := (rpcHeader b, b.receipts.map rpcTx)
def walletFrame (b : Block) := (walletHeader b, b.rows.map walletTx)

/-- Both records cover the same suffix and agree on receipt contents before filtering.
    They were obtained from different methods on a single node. -/
def Common (t : Trace) (w : Window) (bs : List Block) : Prop :=
  t.chain = w.chainId ∧ w.query.first = t.anchor.height + 1 ∧
  w.query.addresses = none ∧ w.query.topics = [] ∧
  w.raw.all fullWord = true ∧ w.blocks.map rpcFrame = bs.map walletFrame

set_option synthInstance.maxSize 512 in
local instance (t : Trace) (w : Window) (bs : List Block) : Decidable (Common t w bs) := by
  unfold Common
  infer_instance

/-- Match receipts per block and per transaction before flattening the two ledgers. -/
theorem raw_events {t : Trace} {w : Window} {bs : List Block}
    (same : Common t w bs) : w.raw.map decode = receiptEvents bs := by
  have eq := congrArg (fun xs : List (Header × List Tx) =>
    xs.flatMap fun b => b.2.flatMap (·.2.2)) same.2.2.2.2.2
  simpa only [rpcFrame, walletFrame, List.flatMap_map, rpcTx, walletTx, Window.raw, Frame.logs,
    List.map_flatMap, receiptEvents, rows, List.flatMap_assoc, Function.comp_def] using eq

theorem exact_range {t : Trace} {w : Window} {bs : List Block}
    (same : Common t w bs) (logs : Corresponds w) : w.observed = w.raw := by
  obtain ⟨_, _, addr, topics, _⟩ := same
  have all : w.raw.filter w.query.select = w.raw := by
    apply List.filter_eq_self.mpr
    intro e he
    obtain ⟨b, hb, entry⟩ := List.mem_flatMap.mp he
    have inRange := (logs.span.range _).mp ⟨b, hb, ((logs.coverage _ hb).height entry).symm⟩
    simp [Query.select, inRange.1, inRange.2, addr, topics, allowed, testTopics]
  rw [logs.answer, w.index_eq, all]

theorem whole_range {t : Trace} {w : Window} {bs : List Block}
    (same : Common t w bs) (logs : Corresponds w) :
    w.observed.map decode = receiptEvents bs := by
  rw [exact_range same logs, raw_events same]

def confirmed (w : Window) := w.observed.map decode

def recover (w : Window) (prior : Reorg.Index) (during tail : List Reorg.Action) (cut : Nat) :=
  (during ++ .rollback w.query.first :: .scan w.observed :: tail.take cut).foldl Reorg.step prior

structure Handoff (t : Trace) (old new : Window) : Prop where
  widths : old.observed.all fullWord = true ∧ new.observed.all fullWord = true
  abandoned : (confirmed old).map Event.delivery = t.requests
  adopted : (confirmed new).map Event.delivery = t.requests
  positions : (confirmed new).map Event.location = t.waits.map Wait.resolved
  fresh : ∀ a ∈ confirmed new, ∀ b ∈ confirmed old, a.location.blockHash ≠ b.location.blockHash
  credits : play t.anchor.state ((confirmed new).map Event.delivery) = t.finalState
  /-- Arbitrary prior history, late activity above the fork and any prefix of
      harmless redeliveries. Older entries below the cut are left as found. -/
  resumed : ∀ prior during tail,
    (∀ a ∈ during, Reorg.Later new.query.first a) →
    tail.all (Reorg.stable (Reorg.rewind prior new.query.first ++ new.index)) = true →
    ∀ cut, (recover new prior during tail cut).map decode =
      (Reorg.rewind prior new.query.first).map decode ++ receiptEvents t.adopted

theorem handoff {t : Trace} {old new : Window}
    (a : Common t old t.removed) (b : Common t new t.adopted)
    (before : audit old = true) (after : audit new = true) (ok : check t = true) :
    Handoff t old new := by
  have oldLogs := whole_range a (audit_sound before)
  have newLogs := whole_range b (audit_sound after)
  obtain ⟨past, current, locs, apart⟩ := receipt_projection ok
  refine ⟨?_, ?_, ?_, ?_, ?_, ?_, ?_⟩
  · rw [exact_range a (audit_sound before), exact_range b (audit_sound after)]
    exact ⟨a.2.2.2.2.1, b.2.2.2.2.1⟩
  · exact (congrArg (List.map Event.delivery) oldLogs).trans past
  · exact (congrArg (List.map Event.delivery) newLogs).trans current
  · exact (congrArg (List.map Event.location) newLogs).trans locs
  · unfold confirmed
    rw [oldLogs, newLogs]
    exact apart
  · rw [confirmed, newLogs, current, (sound ok).final]
  · intro prior during tail later safe cut
    have logs := audit_sound after
    rw [recover, logs.outage prior during tail later safe cut, List.map_append, ← logs.answer, newLogs]

/- Three forks and two derived scans. A transaction hash alone cannot identify
   a mined event or prove which wallet call it fulfills. -/
abbrev same := SameWallet.DeliveryReplay.sample
abbrev old := SameBefore.ReceiptReplay.sample
abbrev live := SameAfter.ReceiptReplay.sample
abbrev price := PriceWallet.DeliveryReplay.sample
abbrev wrong := WrongWallet.DeliveryReplay.sample
abbrev priorLogs := WrongBefore.ReceiptReplay.sample
abbrev moved := WrongAfter.ReceiptReplay.sample
abbrev stale := Stale.ReceiptReplay.sample
abbrev short := Short.ReceiptReplay.sample

theorem reincluded : Handoff same old live :=
  handoff (by decide +kernel) (by decide +kernel)
    SameBefore.ReceiptReplay.checked SameAfter.ReceiptReplay.checked SameWallet.DeliveryReplay.checked

theorem repriced : Handoff price PriceBefore.ReceiptReplay.sample PriceAfter.ReceiptReplay.sample :=
  handoff (by decide +kernel) (by decide +kernel)
    PriceBefore.ReceiptReplay.checked PriceAfter.ReceiptReplay.checked PriceWallet.DeliveryReplay.checked

/-- Two locally valid observations can be about different adoptions. -/
theorem crossed :
    Recovered same ∧ Corresponds PriceAfter.ReceiptReplay.sample ∧
    ¬Common same PriceAfter.ReceiptReplay.sample same.adopted ∧
    ¬Handoff same old PriceAfter.ReceiptReplay.sample := by
  refine ⟨SameWallet.DeliveryReplay.result, PriceAfter.ReceiptReplay.result, ?_, ?_⟩
  · intro h
    have n := congrArg List.length h.2.2.2.2.2
    contradiction
  · intro h
    have p := congrArg (fun xs : List Position => (xs[1]?).map Position.txHash) h.positions
    contradiction

set_option synthInstance.maxSize 512 in
/-- The modified receipt agrees with its own range response, including the
    one-byte payload. Numeric projections erase the difference. -/
theorem short_word :
    Recovered same ∧ Corresponds short ∧
    (short.observed[0]?).map Reorg.Entry.data = some "0x04" ∧
    short.blocks.map rpcFrame = live.blocks.map rpcFrame ∧ confirmed short = confirmed live ∧
    ¬Common same short same.adopted ∧ ¬Handoff same old short := by
  refine ⟨SameWallet.DeliveryReplay.result, Short.ReceiptReplay.result, rfl, ?_, ?_, ?_, ?_⟩
  · decide +kernel
  · decide +kernel
  · exact fun h => absurd h.2.2.2.2.1 (by decide +kernel)
  · exact fun h => absurd h.widths.2 (by decide +kernel)

/-- A cached range copied into a newly read branch retains all three
    transaction hashes, but now refers to orphaned blocks. -/
theorem stale_range :
    Common same stale same.adopted ∧ stale = { live with observed := old.observed } ∧
    stale.observed.map Reorg.Entry.txHash = live.observed.map Reorg.Entry.txHash ∧
    stale.observed.map Reorg.Entry.blockHash ≠ live.observed.map Reorg.Entry.blockHash ∧
    ¬Corresponds stale ∧ ¬Handoff same old stale := by
  refine ⟨?_, rfl, rfl, ?_, Stale.ReceiptReplay.inconsistent, ?_⟩
  · decide +kernel
  · decide +kernel
  · intro h
    have first : (confirmed old)[0] ∈ confirmed old := List.getElem_mem _
    exact h.fresh _ first _ first rfl

/-- The redirected replacement is indexed accurately. Its second log
    binds the same amount to a different item. -/
theorem redirected :
    Common wrong priorLogs wrong.removed ∧ Common wrong moved wrong.adopted ∧
    Corresponds priorLogs ∧ Corresponds moved ∧
    (confirmed moved).map Event.location = wrong.waits.map Wait.resolved ∧
    (confirmed moved).map Event.delivery = [⟨7,4⟩, ⟨8,3⟩, ⟨7,4⟩] ∧
    wrong.requests = [⟨7,4⟩, ⟨9,3⟩, ⟨7,4⟩] ∧
    ¬Recovered wrong ∧ ¬Handoff wrong priorLogs moved := by
  have sameData : Common wrong moved wrong.adopted := by decide +kernel
  have prior : Common wrong priorLogs wrong.removed := by decide +kernel
  have events : confirmed moved = receiptEvents wrong.adopted :=
    whole_range sameData WrongAfter.ReceiptReplay.result
  have redirected : (confirmed moved).map Event.delivery = [⟨7,4⟩, ⟨8,3⟩, ⟨7,4⟩] := by
    rw [events]
    decide +kernel
  refine ⟨prior, sameData, WrongBefore.ReceiptReplay.result, WrongAfter.ReceiptReplay.result,
    ?_, redirected, rfl, WrongWallet.DeliveryReplay.notRecovered, ?_⟩
  · rw [events]
    decide +kernel
  · exact fun h => absurd (redirected.symm.trans h.adopted) (by decide +kernel)

end Branch
