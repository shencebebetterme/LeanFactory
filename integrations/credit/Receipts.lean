import CCTP.RPC.Model
import StablecoinLedger.Rpc

/-! Compare complete receipts before selecting watched Transfers. A merchant
view may be sparse, or may no longer be canonical. -/
namespace DirectCredit
open StablecoinLedger

/-- Shared receipts retain each log's original byte length and all bytes. -/
structure ReceiptImage where
  view : Nat
  chainId : Nat
  height : Nat
  blockHash : Nat
  txHash : Nat
  txIndex : Nat
  sender : Option Nat
  target : Option Nat
  status : Nat
  logs : List CCTP.RPC.Log
  txSender : Option Nat
  txTarget : Option Nat
  value : Option Nat
  input : Option CCTP.RPC.Blob

abbrev Images := List ReceiptImage

def ReceiptImage.key (r : ReceiptImage) := (r.view, r.chainId, r.blockHash, r.txHash)

abbrev ReceiptImage.shared (r : ReceiptImage) (a : CCTP.RPC.Call) :=
  r.chainId = a.chainId ∧ r.blockHash = a.receipt.point.hash ∧ r.txHash = a.receipt.hash

abbrev overlap (v : Rpc.View) (y : Rpc.Block) (a : CCTP.RPC.Call) :=
  v.chainId = a.chainId ∧ y.hash = a.receipt.point.hash ∧ a.receipt.hash ∈ y.transactions

def ledgerLog (l : CCTP.RPC.Log) : Rpc.Log :=
  ⟨l.key.transactionHash, l.key.transactionIndex, l.key.blockHash, l.key.blockNumber,
   l.key.logIndex, l.event.emitter, l.event.topics,
   if l.event.data.size = 32 then some l.event.data.value else none, l.removed⟩

/-- Redo the merchant projection of the full receipt. A sparse capture keeps
just the logs touching the deposit registry. The full log count always remains. -/
def ReceiptImage.project (r : ReceiptImage) (c : Rpc.Capture) : List Rpc.Receipt :=
  let all := r.logs.map ledgerLog
  let retained := if c.allReceipts then all else all.filter (fun l => (l.transfer c.policy).isSome)
  if !c.allReceipts && retained.isEmpty then [] else
    [⟨r.txHash, r.txIndex, r.blockHash, r.height, r.status == 1, retained⟩]

abbrev ReceiptImage.reflects (r : ReceiptImage) (c : Rpc.Capture) (v : Rpc.View) (y : Rpc.Block) :=
  r.view = v.ordinal ∧ r.chainId = v.chainId ∧ r.height = y.height ∧ r.blockHash = y.hash ∧
  y.transactions[r.txIndex]? = some r.txHash ∧ y.logCounts[r.txIndex]? = some r.logs.length ∧
  (y.receipts.filter fun x => x.txHash == r.txHash) = r.project c

/-- The required set comes from all merchant header slots and bridge calls.
A filtered receipt list or the latest view alone cannot define coverage. -/
abbrev Covered (b : CCTP.RPC.Window) (c : Rpc.Capture) (d : Images) :=
  (d.map ReceiptImage.key).Nodup ∧
  (∀ r ∈ d, (∃ a ∈ b.mints, r.shared a) ∧
    ∃ v ∈ c.views, ∃ y ∈ v.blocks, r.reflects c v y) ∧
  ∀ v ∈ c.views, ∀ y ∈ v.blocks, ∀ a ∈ b.mints, overlap v y a →
    ∃ r ∈ d, r.shared a ∧ r.reflects c v y

abbrev supplied {α : Type} (x : Option α) (actual : α) := x = none ∨ x = some actual

abbrev ReceiptImage.metadata (r : ReceiptImage) (a : CCTP.RPC.Call) :=
  r.height = a.receipt.point.number ∧ r.txIndex = a.receipt.index ∧
  supplied r.sender a.receipt.sender ∧ supplied r.target a.receipt.target ∧
  supplied r.txSender a.transaction.sender ∧ supplied r.txTarget a.transaction.target ∧
  supplied r.value a.value ∧ supplied r.input a.input

abbrev ReceiptImage.same (r : ReceiptImage) (a : CCTP.RPC.Call) :=
  r.status = a.status ∧ r.metadata a ∧ r.logs = a.logs

abbrev Agrees (b : CCTP.RPC.Window) (d : Images) :=
  ∀ r ∈ d, ∀ a ∈ b.mints, r.shared a → r.same a

/-- An extra or missing event is a disagreement even if no watched Transfer changed. -/
theorem consistent {b : CCTP.RPC.Window} {c : Rpc.Capture} {d : Images}
    (bound : Covered b c d) (equal : Agrees b d)
    {v : Rpc.View} (hv : v ∈ c.views) {y : Rpc.Block} (hy : y ∈ v.blocks)
    {a : CCTP.RPC.Call} (ha : a ∈ b.mints) (key : overlap v y a) :
    ∃ r ∈ d, r.shared a ∧ r.reflects c v y ∧ r.status = a.status ∧
      r.metadata a ∧ r.logs = a.logs := by
  obtain ⟨r, hr, shared, observed⟩ := bound.2.2 v hv y hy a ha key
  exact ⟨r, hr, shared, observed, equal _ hr _ ha shared⟩

/-- Zero-based ordinal of the first unequal log within this transaction.
A negative result means both ordered sequences ended together. -/
def firstDifference : List CCTP.RPC.Log → List CCTP.RPC.Log → Int
  | [], [] => -1
  | x :: xs, y :: ys =>
    if x = y then
      let i := firstDifference xs ys
      if i < 0 then -1 else i + 1
    else 0
  | _, _ => 0

def differences (b : CCTP.RPC.Window) (d : Images) : List (List Int) :=
  d.flatMap fun r => b.incoming.filterMap fun x =>
    let a := x.call
    if r.shared a then
      some [r.view, x.receipt.intent.order, r.chainId, r.blockHash, r.txHash, r.txIndex,
        a.status, r.status, a.logs.length, r.logs.length, firstDifference a.logs r.logs,
        if r.metadata a then 1 else 0, if r.same a then 1 else 0]
    else none

end DirectCredit
