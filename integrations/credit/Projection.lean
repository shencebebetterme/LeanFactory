import Contract
import Receipts

/-! This module consumes typed child records. The merchant occurrence comes from
the selected ERC-20 log, including its transaction position, without a Python join. -/
namespace DirectCredit
open StablecoinLedger

def entry (c : CCTP.RPC.Credit) : Entry :=
  ⟨⟨c.key.chainId, c.posting.token, c.key.blockHash, c.key.transactionHash, c.key.logIndex⟩,
    c.key.blockNumber, c.key.transactionIndex, c.posting⟩

def positions (c : Rpc.Capture) : List Position :=
  match c.views.getLast? with
  | none => []
  | some v =>
    ((v.blocks.flatMap Rpc.Block.receipts).flatMap Rpc.Receipt.logs).filterMap fun l =>
      (l.transfer c.policy).map (fun x => ⟨l.height, l.txIndex, x⟩)

def pair (b : CCTP.RPC.Window) (c : Rpc.Capture) (m : Trace) : Window :=
  ⟨b.trace, b.credits.map entry, m, positions c⟩

/-- A shared block hash must describe the same ordered transaction slots.
Alternate branches are allowed and can lack the mint entirely. -/
abbrev Headers (b : CCTP.RPC.Window) (c : Rpc.Capture) :=
  ∀ v ∈ c.views, ∀ y ∈ v.blocks, ∀ x ∈ b.destination.blocks,
    x.point.hash = y.hash →
      x.point.number = y.height ∧ x.parent = y.parent ∧ x.transactions = y.transactions

/-- An opening or closing balance read shared by both observers must agree. -/
abbrev Holdings (b : CCTP.RPC.Window) (c : Rpc.Capture) :=
  ∀ v ∈ c.views, ∀ y ∈ v.opening ++ v.wallet, ∀ h ∈ b.balances,
    h.account = y.account → ∀ x ∈ h.reads, x.point.hash = y.blockHash →
      x.point.number = y.height ∧ x.token = y.token ∧ x.amount = y.units

abbrev Metadata (b : CCTP.RPC.Window) (c : Rpc.Capture) (d : Images) :=
  c.kind = .mint ∧ c.decimals = b.destination.precision ∧ Headers b c ∧ Holdings b c ∧ Agrees b d

def tests (b : CCTP.RPC.Window) (c : Rpc.Capture) (m : Trace) (d : Images) : List Bool :=
  [decide (c.kind = .mint), decide (c.decimals = b.destination.precision),
    decide (Headers b c), decide (Holdings b c), decide (Agrees b d)] ++ checks (pair b c m)

theorem tests_iff {b : CCTP.RPC.Window} {c : Rpc.Capture} {m : Trace} {d : Images} :
    (tests b c m d).all id = true ↔ Metadata b c d ∧ Compatible (pair b c m) := by
  simp only [tests, List.all_append, List.all_cons, List.all_nil, Bool.and_eq_true, id_eq,
    and_true, decide_eq_true_eq, Metadata, checks_iff]

def observedDepth (p : Policy) (f : Frame) (e : Entry) : Nat :=
  if e.key.blockHash ∈ f.blocks.map Block.hash then
    p.anchorHeight + f.blocks.length + 1 - e.height
  else 0

/-- The bridge and merchant can observe different tips. A later rewind may
preserve every mint and the entire book, but undo a required successor. -/
abbrev CurrentDepth (b : CCTP.RPC.Window) (w : Window) :=
  ∀ e ∈ w.entries,
    b.policy.destinationDepth < observedDepth w.ledger.policy w.current e

abbrev Ready (b : CCTP.RPC.Window) (w : Window) :=
  Confirmed w ∧ CurrentDepth b w

def orderData (b : CCTP.RPC.Window) (w : Window) (e : Entry) : List Int :=
  let row := e.credit
  let order := w.ledger.policy.orders.find? (fun o => o.id == row.order)
  let burn := b.outgoing.find? (fun x => x.burn.order == row.order)
  let receipt := w.bridge.receipts.find? (fun r => r.nonce == row.nonce)
  [row.order, row.nonce, e.key.chainId, e.key.token, e.key.blockHash, e.key.txHash,
    e.key.logIndex, e.height, e.index, row.beneficiary, row.net,
    (burn.map (fun x => x.call.transaction.hash)).getD 0,
    (burn.map (fun x => x.burn.debit)).getD 0,
    (burn.map (fun x => x.burn.maxFee)).getD 0,
    (receipt.map CCTP.Receipt.collected).getD 0,
    (burn.map (fun x => x.burn.minimum)).getD 0,
    (receipt.map CCTP.Receipt.finality).getD 0,
    (order.map Order.deposit).getD 0, (order.map Order.due).getD 0,
    observedDepth w.ledger.policy w.current e,
    net (assigned e.key (fun n => n == row.order)) w.journal,
    net (onKey e.key) w.journal, net (byOrder row.order) w.journal,
    if e.position ∈ w.positions then 1 else 0, if w.ready e then 1 else 0,
    if b.policy.destinationDepth < observedDepth w.ledger.policy w.current e then 1 else 0]

def snapshot (p : Policy) (f : Frame) : List Int :=
  [p.anchorHeight + f.blocks.length, (f.blocks.getLast?.map Block.hash).getD p.anchorHash,
    f.logs.length, (f.ready p).length, f.batch.length, net everything f.batch, f.posted.sum]

def transferData (p : Position) : List Int :=
  let k := p.event.key
  [k.chainId, k.token, k.blockHash, k.txHash, k.logIndex, p.height, p.index,
    p.event.sender, p.event.recipient, p.event.units]

/-- Only bounded, typed numbers leave the computation. The generated theorem checks
this whole table again by kernel reduction, including rejected rows and all cuts. -/
def table (b : CCTP.RPC.Window) (c : Rpc.Capture) (m : Trace) : List (List Int) :=
  let w := pair b c m
  let p := m.policy
  let route := w.bridge.route
  let head : List Int :=
    [route.source, route.destination, b.policy.sourceChainId, route.destinationChainId,
      route.mintToken, b.policy.sourceDepth, b.policy.destinationDepth, b.destination.precision,
      p.chainId, p.token, c.decimals, p.confirmations, w.bridge.burned, w.bridge.fees,
      w.bridge.posted, net everything w.journal, amount w.waiting,
      w.entries.length, m.frames.length, w.positions.length]
  [head] ++ w.entries.map (orderData b w) ++ m.frames.map (snapshot p) ++
    w.positions.map transferData

end DirectCredit
