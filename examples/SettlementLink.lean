import Wallet.Audit
import Intents.Check

/-! Reconcile two independently checked records. A receipt identifies a transaction.
It need not identify a unique call within that transaction. The extra uniqueness
policy here is a reader's choice, not a requirement of either interface. -/

namespace SettlementLink
open Intents

structure Hit where
  index : Nat
  tx : String
  deriving Repr, DecidableEq

/-- The fixed delivery profile accepts a direct call with no native currency.
The wallet reader normalizes addresses and byte strings to lowercase. -/
def sameCall (t : Wallet.Trace) (a : Attempt) (i : Nat) : Bool :=
  match t.batch.calls[i]? with
  | none => false
  | some c => decide (
      t.batch.chain = a.chain ∧ t.batch.sender = ABI.address a.caller ∧
      c.payload.target = some (ABI.address a.target) ∧
      c.payload.data = some ("0x" ++ ABI.deliverSelector ++ ABI.words a.arguments) ∧
      c.payload.value.getD 0 = 0)

def candidates (t : Wallet.Trace) (a : Attempt) : List Nat :=
  (List.range t.batch.calls.length).filter (sameCall t a)

def locate (t : Wallet.Trace) (a : Attempt) : Option Hit :=
  if t.confirmed then
    match candidates t a with
    | [i] => (t.transactionByCall[i]?).join.map fun tx => ⟨i, tx⟩
    | _ => none
  else none

/-- Refund-only and aborted orders have no paid delivery to attribute. -/
def reconcile (t : Wallet.Trace) (d : Record) : Option Hit :=
  if check d = .accepted then
    match d.events with
    | .choose _ :: .fill a _ :: .pay .. :: _ => locate t a
    | _ => none
  else none

variable {t : Wallet.Trace} {a : Attempt} {d : Record} {hit : Hit}

/-- A successful match identifies a single call, as well as the unique successful
journal row containing that call. Other calls may legitimately share its receipt. -/
theorem located (h : locate t a = some hit) :
    t.confirmed = true ∧
    (∀ i, sameCall t a i = true ↔ i = hit.index) ∧
    ∃ row ∈ t.journal, row.receipt.ok = true ∧ row.receipt.txHash = hit.tx ∧
      ∀ other ∈ t.journal, hit.index ∈ other.callIndices ↔ other = row := by
  unfold locate at h
  split at h
  next yes =>
    split at h
    next idx eq =>
      have mem : idx ∈ candidates t a := by simp [eq]
      obtain ⟨bound, _⟩ := List.mem_filter.mp mem
      obtain ⟨row, inJournal, ok, found, unique⟩ :=
        Wallet.Trace.confirmed_attribution yes idx (List.mem_range.mp bound)
      simp [found] at h
      subst hit
      refine ⟨yes, ?_, row, inJournal, ok, rfl, unique⟩
      intro i
      change sameCall t a i = true ↔ i = idx
      have iff : i ∈ candidates t a ↔ sameCall t a i = true := by
        simp only [candidates, List.mem_filter, List.mem_range, and_iff_right_iff_imp]
        intro matchCall
        apply Nat.lt_of_not_ge
        intro oob
        simp [sameCall, List.getElem?_eq_none oob] at matchCall
      rw [← iff, eq]
      simp
    next => contradiction
  next => contradiction

/-- A genuine single match on a confirmed trace always yields a transaction. -/
theorem locate_singleton (confirmed : t.confirmed = true) {i : Nat}
    (single : candidates t a = [i]) : ∃ tx, locate t a = some ⟨i, tx⟩ := by
  have mem : i ∈ candidates t a := by simp [single]
  have bound := List.mem_range.mp (List.mem_filter.mp mem).1
  obtain ⟨row, _, _, found, _⟩ := Wallet.Trace.confirmed_attribution confirmed i bound
  exact ⟨row.receipt.txHash, by simp [locate, confirmed, single, found]⟩

/-- The wallet's matched payload is the same delivery that authorizes this payout.
The on-chain truth of either input record remains an external assumption. -/
theorem paid_delivery (h : reconcile t d = some hit) :
    t.confirmed = true ∧ check d = .accepted ∧
    total Event.paid d.events + total Event.returned d.events = d.order.cap ∧
    ∃ r a id p tail,
      d.events = .choose r :: .fill a (spend d.order a.caller) :: .pay id p :: tail ∧
      Recipient r ∧ a.Allowed d.order r ∧ PaymentOK d.order r id p ∧
      (∀ i, sameCall t a i = true ↔ i = hit.index) ∧
      ∃ row ∈ t.journal, row.receipt.ok = true ∧ row.receipt.txHash = hit.tx ∧
        ∀ other ∈ t.journal, hit.index ∈ other.callIndices ↔ other = row := by
  unfold reconcile at h
  split at h
  next paid =>
    split at h
    next r a moved id p tail events =>
      obtain ⟨yes, unique, row⟩ := located h
      obtain ⟨r', a', shape, recipient, allowed, payment⟩ := checked_payment paid
        (before := [.choose r, .fill a moved]) (after := tail) (id := id) (p := p) events
      simp only [List.cons.injEq, Event.choose.injEq, Event.fill.injEq] at shape
      obtain ⟨rfl, ⟨rfl, rfl⟩, _⟩ := shape
      exact ⟨yes, paid, (checked_accounting paid).1, _, _, _, _, _, events,
        recipient, allowed, payment, unique, row⟩
    next => contradiction
  next => contradiction

/-- The actual payment recipient, not necessarily the wallet sender, is the last
argument of the matched calldata. The other three arguments come from the order. -/
theorem paid_address_in_calldata (h : reconcile t d = some hit) :
    ∃ r a p tail c,
      d.events = .choose r :: .fill a (spend d.order a.caller) :: .pay d.order.id p :: tail ∧
      p.recipient = r ∧ t.batch.calls[hit.index]? = some c ∧
      t.batch.chain = destination ∧ t.batch.sender = ABI.address a.caller ∧
      c.payload.target = some (ABI.address gateway) ∧ c.payload.value.getD 0 = 0 ∧
      c.payload.data = some ("0x" ++ ABI.deliverSelector ++ ABI.words
        [d.order.id, d.order.beneficiary, d.order.units, p.recipient]) := by
  obtain ⟨_, _, _, who, attempt, id, payment, rest, shape, _, allowed, ok, unique, _⟩ :=
    paid_delivery h
  have matched := (unique hit.index).mpr rfl
  unfold sameCall at matched
  split at matched
  next => contradiction
  next c idx =>
    obtain ⟨chain, sender, target, data, value⟩ := of_decide_eq_true matched
    have recipient : payment.recipient = who := congrArg Transfer.recipient ok.2.1
    rw [ok.1] at shape
    rw [allowed.1] at chain
    rw [allowed.2.1] at target
    rw [allowed.2.2.2.2.1] at data
    refine ⟨who, attempt, payment, rest, c, shape, recipient, idx, chain, sender, target, value, ?_⟩
    rw [recipient]
    exact data

end SettlementLink
