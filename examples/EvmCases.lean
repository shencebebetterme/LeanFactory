import Lean
import EvmLink
import Wallet.EvmWire
import Intents.Json

/-! Embed only constructor trees from the two parsers. The kernel checks the
    concrete effect predicate on frames, logs and parsed order fields.
    Capturing and parsing the inputs remain outside the proof. -/

open Lean
deriving instance ToExpr for Wallet.Atomic
deriving instance ToExpr for Wallet.Upgrade
deriving instance ToExpr for Wallet.Capability
deriving instance ToExpr for Wallet.Payload
deriving instance ToExpr for Wallet.Call
deriving instance ToExpr for Wallet.Batch
deriving instance ToExpr for Wallet.Discovery
deriving instance ToExpr for Wallet.Context
deriving instance ToExpr for Wallet.Reply
deriving instance ToExpr for Wallet.Tx
deriving instance ToExpr for Wallet.Fallback
deriving instance ToExpr for Wallet.EventLog
deriving instance ToExpr for Wallet.Receipt
deriving instance ToExpr for Wallet.Inclusion
deriving instance ToExpr for Wallet.Stage
deriving instance ToExpr for Wallet.Report
deriving instance ToExpr for Wallet.Trace
deriving instance ToExpr for Wallet.Evm.Position
deriving instance ToExpr for Wallet.Evm.MinedLog
deriving instance ToExpr for Wallet.Evm.MinedReceipt
deriving instance ToExpr for Wallet.Evm.FrameLog
deriving instance ToExpr for Wallet.Evm.Kind
deriving instance ToExpr for Wallet.Evm.Frame
deriving instance ToExpr for Wallet.Evm.Action
deriving instance ToExpr for Wallet.Evm.Transaction
deriving instance ToExpr for Wallet.Evm.Capture
deriving instance ToExpr for Intents.Order
deriving instance ToExpr for Intents.Transfer
deriving instance ToExpr for Intents.Attempt
deriving instance ToExpr for Intents.Event
deriving instance ToExpr for Intents.EncodedRecord

namespace EvmCases

private def fixture (name : String) : IO String := do
  let root ← IO.getEnv "LEAN_PORTFOLIO_WALLET"
  let dir : System.FilePath := root.getD "integrations/wallet/fixtures"
  IO.FS.readFile (dir / (name ++ ".json"))

elab "walletCase " name:str : term => do
  let raw ← fixture name.getString
  let x ← IO.ofExcept (Wallet.Wire.parse raw >>= Wallet.Wire.capture)
  return toExpr x

/-- Quote the long return value as a list of consecutive hex slices. Only
widths come from the ABI layout. Characters come from the parsed RPC response.
Rejoining must reproduce the original string, including all padding. -/
private def splitReturn (d : Intents.Record) : Except String (List String) := do
  let mut remaining := d.response.toList.drop 2
  let mut pieces := #[]
  for (bytes, _) in Intents.ABI.responseData (Intents.instructions d.order) do
    let (part, rest) := remaining.splitAt (2 * bytes)
    if part.length != 2 * bytes then throw "truncated resolver response"
    pieces := pieces.push (String.ofList part)
    remaining := rest
  unless remaining.isEmpty && "0x" ++ String.join pieces.toList == d.response do
    throw "resolver response does not round-trip"
  return pieces.toList

elab "orderCase" : term => do
  let raw ← fixture "order"
  let d ← IO.ofExcept (Intents.Wire.parse raw >>= Intents.Wire.record)
  let pieces ← IO.ofExcept (splitReturn d)
  -- Keep the literal characters as small strings to avoid quadratic
  -- reduction of one 7682-character literal by the kernel.
  return toExpr ({ d with response := "" }, pieces)

def full : Wallet.Evm.Capture := walletCase "full"
def short : Wallet.Evm.Capture := walletCase "short"
private def parsed : Intents.Record × List String := orderCase
def responsePieces : List String := parsed.2
def order : Intents.Record := { parsed.1 with response := "0x" ++ String.join responsePieces }
def claimed : SettlementLink.Hit :=
  ⟨1, "0xbe4fa9d14f49a0ada769e18d01491b56283b8b65aa89fa1c630bf2544f2979bb"⟩

set_option maxHeartbeats 8000000
set_option maxRecDepth 32768

open Intents

/-- Both EIP-5792 transcripts report a confirmed batch. -/
theorem confirmed_traces : full.trace.confirmed = true ∧ short.trace.confirmed = true := by
  decide +kernel

/-- The typed events close the funded escrow. No raw ABI equality is needed here. -/
theorem account : order.order.Valid ∧ run order.order .funded order.events = some .closed ∧
    order.order.cap = 110 ∧ total Event.paid order.events = 101 ∧ total Event.returned order.events = 9 := by
  decide +kernel

theorem reviewed : order.reviewed = ABI.review (instructions order.order) := by decide +kernel

/-- Discharged for the full request and response in EvmEnvelope. -/
def wireMatches : Prop :=
  order.request = ABI.request order.order ∧
  order.response = ABI.response (instructions order.order)

theorem accepted (h : wireMatches) : check order = .accepted :=
  (check_iff _).mpr ⟨account.1, h.1, h.2, reviewed, history_iff.mp account.2.1⟩

private def matchResult (x : Wallet.Evm.Capture) : Option SettlementLink.Hit :=
    match order.events with
    | .choose _ :: .fill a _ :: .pay .. :: _ => SettlementLink.locate x.trace a
    | _ => none

private theorem hits : matchResult full = some claimed ∧ matchResult short = some claimed := by
  decide +kernel

private theorem locate_of_accepted {t : Wallet.Trace} {d : Intents.Record}
    (h : Intents.check d = .accepted) :
    SettlementLink.reconcile t d = (match d.events with
    | .choose _ :: .fill a _ :: .pay .. :: _ => SettlementLink.locate t a
    | _ => none) := by
  unfold SettlementLink.reconcile
  rw [ite_eq_left h]
  split <;> simp_all

/-- The same request index and signed transaction match in both local worlds. -/
theorem matched (h : wireMatches) :
    SettlementLink.reconcile full.trace order = some claimed ∧
    SettlementLink.reconcile short.trace order = some claimed :=
  ⟨(locate_of_accepted (accepted h)).trans hits.1,
   (locate_of_accepted (accepted h)).trans hits.2⟩

theorem exact_effect : EvmLink.effect full order claimed = true := by decide +kernel
theorem short_effect : EvmLink.effect short order claimed = false := by decide +kernel

theorem full_delivery (confirmed : full.confirmed = true) (wire : wireMatches) :
    EvmLink.verify full order = some claimed := by
  have required : full.atomic = true := rfl
  simp [EvmLink.verify, confirmed, required, (matched wire).1, exact_effect]

/-- Even changing the transaction hash or selected index cannot rescue this
    concrete transfer. No assumptions about the external order reader here. -/
theorem no_short_hit (h : SettlementLink.Hit) : EvmLink.effect short order h = false := by
  obtain ⟨i, tx⟩ := h
  match i with
  | 0 => rfl
  | 1 => exact short_effect
  | n + 2 => rfl

/-- Keep the case split abstract so kernel reduction does not unfold the encoded order. -/
private theorem none_of_no_hit {x : Wallet.Evm.Capture} {d : Intents.Record}
    (no : ∀ h, EvmLink.effect x d h = false) : EvmLink.verify x d = none := by
  cases result : EvmLink.verify x d with
  | none => rfl
  | some hit =>
    have effect := (EvmLink.checks result).2.2.2
    rw [no] at effect
    contradiction

theorem short_rejected : EvmLink.verify short order = none :=
  none_of_no_hit no_short_hit

end EvmCases
