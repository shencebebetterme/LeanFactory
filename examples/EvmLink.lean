import SettlementLink
import Wallet.Evm

/-! A stricter *application* policy for a single paid ERC-7683 delivery.
    EIP-5792 confirmation alone does not specify the effect of a token call. -/
namespace EvmLink
open Intents SettlementLink Wallet.Evm

def transferFrom (tr : Transfer) : String :=
  "0x23b872dd" ++ ABI.words [tr.sender, tr.recipient, tr.amount]

def transferEvent (tr : Transfer) : Wallet.EventLog :=
  ⟨ABI.address tr.token, "0x" ++ ABI.word tr.amount,
   ["0xddf252ad1be2c89b69c2b068fc378daa952ba7f163c4a11628f55a4df523b3ef",
    "0x" ++ ABI.word tr.sender, "0x" ++ ABI.word tr.recipient]⟩

/-- Only a single ERC-20 transferFrom nested at the selected operation.
    The execution checker already requires success on this path. -/
def exactMove (a : Action) (tr : Transfer) : Bool :=
  match a.nested with
  | [f] => decide (f.target = ABI.address tr.token ∧ f.input = transferFrom tr ∧
      f.logs.map FrameLog.event = [transferEvent tr])
  | _ => false

def tokenLogs (logs : List Wallet.EventLog) : List Wallet.EventLog :=
  logs.filter fun e => e.address == ABI.address deliveryToken

def effect (x : Capture) (d : Record) (hit : Hit) : Bool :=
  match x.transactions, d.events with
  | [tx], .choose _ :: .fill _ moved :: _ =>
    match tx.children[hit.index]? with
    | some a => exactMove a moved && decide (
        (tokenLogs ((tx.children.flatMap Action.events).map FrameLog.event)).length = 1)
    | none => false
  | _, _ => false

def verify (x : Capture) (d : Record) : Option Hit :=
  if x.confirmed && x.atomic then (reconcile x.trace d).filter (effect x d)
  else none

variable {x : Capture} {d : Record} {hit : Hit}

theorem checks (ok : verify x d = some hit) :
    x.confirmed = true ∧ x.atomic = true ∧ reconcile x.trace d = some hit ∧
    effect x d hit = true := by
  unfold verify at ok
  split at ok
  next yes =>
    obtain ⟨hc, ha⟩ := Bool.and_eq_true_iff.mp yes
    exact ⟨hc, ha, Option.filter_eq_some_iff.mp ok⟩
  next => contradiction

private theorem unique_token {xs : List Wallet.EventLog} {tr : Transfer}
    (one : (tokenLogs xs).length = 1) (mem : transferEvent tr ∈ xs)
    (token : tr.token = deliveryToken) :
    tokenLogs xs = [transferEvent tr] := by
  have member : transferEvent tr ∈ tokenLogs xs :=
    List.mem_filter.mpr ⟨mem, by simp [transferEvent, token]⟩
  obtain ⟨l, eq⟩ := List.length_eq_one_iff.mp one
  rw [eq] at member ⊢
  simp only [List.mem_singleton] at member
  rw [member]

private theorem moved {a : Action} {tr : Transfer} {sender target : String}
    (accepted : a.check sender target true = true) (ok : a.frame.ok = true)
    (linked : exactMove a tr = true) :
    transferEvent tr ∈ (a.events.map FrameLog.event) ∧
    ∃ f, a.nested = [f] ∧ f.kind = .call ∧ f.ok = true ∧ f.sender = target ∧
      f.target = ABI.address tr.token ∧ f.input = transferFrom tr ∧
      f.logs.map FrameLog.event = [transferEvent tr] := by
  unfold exactMove at linked
  split at linked
  next f single =>
    obtain ⟨to, input, logs⟩ := of_decide_eq_true linked
    obtain ⟨_, _, _, _, _, _, children⟩ := of_decide_eq_true accepted
    have child := List.all_eq_true.mp children f (by simp [single])
    obtain ⟨kind, src, _, _, success⟩ := of_decide_eq_true child
    refine ⟨?_, f, single, kind, success ok, src, to, input, logs⟩
    obtain ⟨l, mem, eq⟩ := List.mem_map.mp
      (show transferEvent tr ∈ f.logs.map FrameLog.event by simp [logs])
    exact List.mem_map.mpr ⟨l, (Action.event_origin accepted l).mpr
      (.inr ⟨f, by simp [single], mem⟩), eq⟩
  next => contradiction

/-- The paid recipient is in the successful delegatecall at the selected index.
The nested transfer and the sole delivery-token log in the mined receipt agree
with the order, even when several requested calls share a transaction hash. -/
theorem paid_order_execution (ok : verify x d = some hit) :
    check d = .accepted ∧
    total Event.paid d.events + total Event.returned d.events = d.order.cap ∧
    ∃ r attempt p tail tx a f,
      let tr := spend d.order attempt.caller
      d.events = .choose r :: .fill attempt tr :: .pay d.order.id p :: tail ∧
      p.recipient = r ∧ x.transactions = [tx] ∧ tx.location.txHash = hit.tx ∧
      tx.chain = destination ∧ tx.sender = ABI.address attempt.caller ∧ tx.receipt.ok = true ∧
      tx.children[hit.index]? = some a ∧ a.frame.ok = true ∧ a.frame.kind = .delegate ∧
      a.frame.target = ABI.address gateway ∧
      a.frame.input = "0x" ++ ABI.deliverSelector ++ ABI.words
        [d.order.id, d.order.beneficiary, d.order.units, p.recipient] ∧
      a.nested = [f] ∧ f.kind = .call ∧ f.ok = true ∧ f.sender = ABI.address gateway ∧
      f.target = ABI.address deliveryToken ∧ f.input = transferFrom tr ∧
      f.logs.map FrameLog.event = [transferEvent tr] ∧
      tokenLogs tx.receipt.project.logs = [transferEvent tr] := by
  obtain ⟨confirmed, atomic, link, eff⟩ := checks ok
  have valid := (Bool.and_eq_true_iff.mp confirmed).1
  obtain ⟨_, accepted, funds, _, _, _, _, _, _, _, _, _, _, row, mem, _, txHash, _⟩ :=
    paid_delivery link
  obtain ⟨r, attempt, p, tail, c, shape, who, idx, chain, sender, target, _, data⟩ :=
    paid_address_in_calldata link
  obtain ⟨tx, only, success, _, inputs, children, logs, _⟩ :=
    Capture.confirmed_atomic confirmed atomic
  have inBlock : tx ∈ x.transactions := by simp [only]
  have txBound := Capture.transaction_bound valid inBlock
  obtain ⟨onChain, origin, to, _, _, _, position, _, _, _, _, _, _, _, _, _, _, each⟩ :=
    of_decide_eq_true txBound
  rw [← Capture.journal_agrees valid, Capture.journal, only] at mem
  simp only [deriveFrom, List.mem_singleton] at mem
  subst row
  change tx.receipt.location.txHash = hit.tx at txHash
  rw [position] at txHash
  obtain ⟨_, profile, _⟩ := Capture.valid_iff.mp valid
  obtain ⟨_, _, _, _, _, calls, _⟩ := of_decide_eq_true profile
  have tgt := (of_decide_eq_true (List.all_eq_true.mp calls c (List.mem_of_getElem? idx))).2.1
  have same : x.target = ABI.address gateway := Option.some.inj (tgt.symm.trans target)
  unfold effect at eff
  rw [only, shape] at eff
  cases idxA : tx.children[hit.index]? with
  | none => simp [idxA] at eff
  | some a =>
    simp only [idxA, Bool.and_eq_true, decide_eq_true_iff] at eff
    have ha := List.mem_of_getElem? idxA
    obtain ⟨good, kind, atTarget⟩ := children a ha
    have acts : a ∈ tx.actions x.atomic := by simpa [Transaction.actions, atomic] using ha
    have action := List.all_eq_true.mp each a acts
    rw [atomic] at action
    obtain ⟨event, f, nested, kf, succeeded, src, toToken, bytes, single⟩ := moved action good eff.1
    have input := congrArg (fun xs : List String => xs[hit.index]?) inputs
    simp only [Capture.inputs, List.getElem?_map, idxA, idx, Option.map_some, Option.some.injEq,
      data, Option.getD_some] at input
    refine ⟨accepted, funds, r, attempt, p, tail, tx, a, f, shape, who, only, txHash,
      onChain.trans chain, origin.trans sender, success, idxA, good, kind,
      atTarget.trans (to.trans same), input, nested, kf, succeeded, src.trans same,
      toToken, bytes, single, ?_⟩
    rw [logs]
    apply unique_token eff.2 _ rfl
    obtain ⟨e, source, value⟩ := List.mem_map.mp event
    exact List.mem_map.mpr ⟨e, List.mem_flatMap.mpr ⟨a, ha, source⟩, value⟩

end EvmLink
