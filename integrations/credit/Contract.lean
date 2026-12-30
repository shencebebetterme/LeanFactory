import CCTP
import StablecoinLedger

/-! A direct CCTP mint to an invoice address. An occurrence contains the fork,
transaction and Transfer log index. The additional position records the transaction
slot inside the block. Both importers must be bound to the same occurrence. -/

namespace DirectCredit
open StablecoinLedger

structure Position where
  height : Nat
  index : Nat
  event : Transfer
  deriving DecidableEq

structure Entry where
  key : Key
  height : Nat
  index : Nat
  credit : CCTP.Posting
  deriving DecidableEq

def Entry.transfer (e : Entry) : Transfer :=
  ⟨e.key, 0, e.credit.beneficiary, e.credit.net⟩

def Entry.position (e : Entry) : Position := ⟨e.height, e.index, e.transfer⟩

def Entry.invoice (e : Entry) : Order :=
  ⟨e.credit.order, 0, e.credit.beneficiary, e.credit.net, 0⟩

def Entry.line (e : Entry) : Posting := ⟨e.key, e.credit.order, (e.credit.net : Int)⟩

structure Window where
  bridge : CCTP.Trace
  entries : List Entry
  ledger : StablecoinLedger.Trace
  positions : List Position

def Window.current (w : Window) : Frame :=
  w.ledger.frames.getLast?.getD ⟨[], [], [], [], []⟩

def Window.journal (w : Window) : List Posting := w.ledger.frames.flatMap Frame.batch

/-- The two child proofs discharge these premises for the supplied records. -/
structure Local (w : Window) : Prop where
  valid : CCTP.Valid w.bridge
  payments : (w.entries.map Entry.credit).Perm w.bridge.journal
  nonempty : w.ledger.frames ≠ []
  history : History w.ledger.policy [] [] [] w.ledger.frames

abbrev Chain (w : Window) :=
  w.ledger.policy.chainId = w.bridge.route.destinationChainId

abbrev Token (w : Window) :=
  w.ledger.policy.token = w.bridge.route.mintToken

abbrev Registry (w : Window) :=
  w.ledger.policy.orders.Perm (w.entries.map Entry.invoice)

abbrev References (w : Window) :=
  (w.entries.map Entry.key).Nodup ∧
  ∀ e ∈ w.entries,
    e.key.chainId = w.bridge.route.destinationChainId ∧
    e.key.token = w.bridge.route.mintToken ∧
    ∃ r ∈ w.bridge.receipts, r.post w.bridge.route = e.credit ∧ r.block = e.height

/-- A known block hash determines the block and its transfer in every snapshot.
Older forks can contain different credits. They cannot survive into the final book. -/
abbrev SameBlocks (w : Window) :=
  ∀ f ∈ w.ledger.frames, ∀ e ∈ w.entries, ∀ b ∈ f.blocks,
    b.hash = e.key.blockHash → b.height = e.height ∧ e.transfer ∈ b.transfers

abbrev CurrentEvents (w : Window) :=
  ∀ a ∈ w.current.logs, a ∈ w.entries.map Entry.transfer

abbrev Positions (w : Window) :=
  ∀ e ∈ w.entries, e.key.blockHash ∈ w.current.blocks.map Block.hash →
    e.position ∈ w.positions

abbrev Eligible (p : Policy) (f : Frame) (e : Entry) :=
  e.key.blockHash ∈ f.blocks.map Block.hash ∧
    e.height + p.confirmations ≤ p.anchorHeight + f.blocks.length + 1

def Window.ready (w : Window) (e : Entry) : Bool :=
  decide (Eligible w.ledger.policy w.current e)

def Window.included (w : Window) : List Entry := w.entries.filter w.ready
def Window.waiting (w : Window) : List Entry := w.entries.filter (fun e => !w.ready e)

abbrev Active (w : Window) :=
  (w.current.active w.ledger.policy).Perm (w.included.map Entry.line)

abbrev Compatible (w : Window) : Prop :=
  Chain w ∧ Token w ∧ Registry w ∧ References w ∧ SameBlocks w ∧
    CurrentEvents w ∧ Positions w ∧ Active w

abbrev Confirmed (w : Window) := ∀ e ∈ w.entries, Eligible w.ledger.policy w.current e

def checks (w : Window) : List Bool :=
  [decide (Chain w), decide (Token w), decide (Registry w), decide (References w),
   decide (SameBlocks w), decide (CurrentEvents w), decide (Positions w), decide (Active w)]

theorem checks_iff {w : Window} : (checks w).all id = true ↔ Compatible w := by
  simp only [checks, List.all_cons, List.all_nil, Bool.and_eq_true, id_eq,
    and_true, decide_eq_true_eq, Compatible]

/-- The selector records which order owns this particular occurrence. -/
def assigned (k : Key) (choose : Nat → Bool) : Selector :=
  fun other order => decide (k = other) && choose order

def value (p : Policy) (f : Frame) (e : Entry) : Int :=
  if Eligible p f e then (e.credit.net : Int) else 0

def EveryCut (w : Window) : Prop :=
  ∀ pre f post, w.ledger.frames = pre ++ f :: post →
    let j := (pre ++ [f]).flatMap Frame.batch
    Reconciled w.ledger.policy j f ∧
    ∀ e ∈ w.entries, ∀ choose : Nat → Bool,
      net (assigned e.key choose) j =
        if choose e.credit.order then value w.ledger.policy f e else 0

private theorem facts_at {p : Policy} {past : List Key} {prior journal : List Posting}
    (pre post : List Frame) (f : Frame)
    (h : History p past prior journal (pre ++ f :: post)) :
    f.headers p = true ∧ f.routed p = true := by
  induction pre generalizing past prior journal with
  | nil => exact ⟨h.1.1, h.2.1⟩
  | cons _ _ ih => exact ih h.2.2.2.2.2.2.2

private theorem absent {k : Key} {l : List Posting} (h : k ∉ l.map Posting.key)
    (choose : Nat → Bool) : net (assigned k choose) l = 0 := by
  induction l with
  | nil => rfl
  | cons r l ih =>
    simp only [List.map_cons, List.mem_cons, not_or] at h
    simp [ih h.2, Posting.amount, assigned, h.1]

private theorem attributed {r : Posting} {l : List Posting} (hu : Unique l) (hr : r ∈ l)
    (choose : Nat → Bool) :
    net (assigned r.key choose) l = if choose r.orderId then r.delta else 0 := by
  induction l with
  | nil => contradiction
  | cons a l ih =>
    simp only [Unique, List.map_cons, List.nodup_cons] at hu
    rcases List.mem_cons.mp hr with eq | tail
    · subst a
      simp [absent hu.1 choose, Posting.amount, assigned]
    · have ne : r.key ≠ a.key := by
        intro eq
        exact hu.1 (eq ▸ List.mem_map_of_mem tail)
      rw [net_cons, ih hu.2 tail]
      simp [Posting.amount, assigned, ne]

private theorem exact_depth {p : Policy} {f : Frame} {e : Entry}
    (hh : f.headers p = true)
    (same : ∀ b ∈ f.blocks, b.hash = e.key.blockHash →
      b.height = e.height ∧ e.transfer ∈ b.transfers) :
    (e.key ∈ (f.ready p).map Transfer.key → Eligible p f e) ∧
    (Eligible p f e → e.transfer ∈ f.ready p) := by
  constructor
  · intro seen
    obtain ⟨a, ha, eq⟩ := List.mem_map.mp seen
    obtain ⟨b, hb, mem, depth⟩ := (ready_iff_depth hh a).mp ha
    simp only [Frame.headers, Bool.and_eq_true, List.all_eq_true, beq_iff_eq] at hh
    have hash := ((hh.2 b hb).2 a mem).2.symm.trans (congrArg Key.blockHash eq)
    rw [(same b hb hash).1] at depth
    exact ⟨List.mem_map.mpr ⟨b, hb, hash⟩, depth⟩
  · rintro ⟨seen, depth⟩
    obtain ⟨b, hb, hash⟩ := List.mem_map.mp seen
    obtain ⟨height, mem⟩ := same b hb hash
    rw [← height] at depth
    exact (ready_iff_depth hh _).mpr ⟨b, hb, mem, depth⟩

/-- On every fork and at every cut a debit from a disappeared key cancels
all earlier credits on that key. A reappearance still contributes only once. -/
theorem at_every_cut {w : Window} (h : Local w) (registry : Registry w)
    (same : SameBlocks w) : EveryCut w := by
  intro pre f post cut
  have hist := h.history
  rw [cut] at hist
  obtain ⟨hh, hr⟩ := facts_at pre post f hist
  have recd := at_cut pre post f hist
  rw [List.nil_append] at recd
  refine ⟨recd, ?_⟩
  intro e he choose
  have hf : f ∈ w.ledger.frames := by simp [cut]
  obtain ⟨known, ready⟩ := exact_depth hh (same f hf e he)
  rw [recd.amounts]
  by_cases qualifies : Eligible w.ledger.policy f e
  · have ho := registry.mem_iff.mpr (List.mem_map_of_mem he)
    have line : e.line ∈ f.active w.ledger.policy := by
      exact mem_book.mpr ⟨e.transfer, ready qualifies, e.invoice, ho,
        by simp [routes, Entry.invoice, Entry.transfer],
        by simp [allocate, Entry.invoice, Entry.transfer, Entry.line]⟩
    have eq := attributed (Frame.routed_unique hr) line choose
    rw [value, ite_eq_left qualifies]
    exact eq
  · have notBooked : e.key ∉ (f.active w.ledger.policy).map Posting.key := by
      intro found
      obtain ⟨r, hr', heq⟩ := List.mem_map.mp found
      obtain ⟨a, ha, o, _, _, rfl⟩ := mem_book.mp hr'
      exact qualifies (known (List.mem_map.mpr ⟨a, ha, heq⟩))
    rw [value, ite_eq_right qualifies, absent notBooked choose]
    simp

theorem split {w : Window} (h : Local w) :
    ∃ pre, w.ledger.frames = pre ++ [w.current] := by
  apply List.getLast?_eq_some_iff.mp
  rw [Window.current, List.getLast?_eq_some_getLast h.nonempty]
  rfl

theorem current_mem {w : Window} (h : Local w) : w.current ∈ w.ledger.frames := by
  obtain ⟨pre, hpre⟩ := split h
  simp [hpre]

def byOrder (id : Nat) : Selector := fun _ n => decide (n = id)
def everything : Selector := fun _ _ => true

def amount (xs : List Entry) := (xs.map (fun e => e.credit.net)).sum

private theorem no_order {xs : List Entry} {id : Nat}
    (h : id ∉ xs.map (fun e => e.credit.order)) :
    net (byOrder id) (xs.map Entry.line) = 0 := by
  induction xs with
  | nil => rfl
  | cons e xs ih =>
    simp only [List.map_cons, List.mem_cons, not_or] at h
    rw [List.map_cons, net_cons, ih h.2]
    simp [Posting.amount, byOrder, Entry.line, Ne.symm h.1]

private theorem order_amount {xs : List Entry} {x : Entry}
    (h : (xs.map (fun e => e.credit.order)).Nodup) (hx : x ∈ xs) :
    net (byOrder x.credit.order) (xs.map Entry.line) = (x.credit.net : Int) := by
  induction xs with
  | nil => contradiction
  | cons e xs ih =>
    simp only [List.map_cons, List.nodup_cons] at h
    rw [List.map_cons, net_cons]
    rcases List.mem_cons.mp hx with eq | mem
    · subst e
      rw [no_order h.1]
      simp [Entry.line, Posting.amount, byOrder]
    · have ne : e.credit.order ≠ x.credit.order := fun eq =>
        h.1 (List.mem_map.mpr ⟨x, mem, eq.symm⟩)
      rw [ih h.2 mem]
      simp [Entry.line, Posting.amount, byOrder, ne]

private theorem net_amount (xs : List Entry) :
    net everything (xs.map Entry.line) = (amount xs : Int) := by
  induction xs with
  | nil => rfl
  | cons e xs ih =>
    rw [List.map_cons, net_cons, ih]
    simp [Posting.amount, everything, Entry.line, amount]

private theorem perm_sum {a b : List Nat} (h : a.Perm b) : a.sum = b.sum := by
  induction h with
  | nil => rfl
  | cons _ _ ih => simp [ih]
  | swap => simp only [List.sum_cons]; omega
  | trans _ _ ih rest => exact ih.trans rest

def Totals (w : Window) : Prop :=
  (w.bridge.burned : Int) =
    net everything w.journal + (amount w.waiting : Int) + (w.bridge.fees : Int)

/-- A pending payment stays visible in conservation even after a rollback. -/
theorem totals {w : Window} (h : Local w)
    (agree : ∀ s, net s w.journal = net s (w.included.map Entry.line)) : Totals w := by
  have partition : (w.included ++ w.waiting).Perm w.entries :=
    List.filter_append_perm w.ready w.entries
  have both := net_perm everything (partition.map Entry.line)
  rw [List.map_append, net_append, net_amount w.waiting, net_amount w.entries] at both
  have paired : amount w.entries = w.bridge.posted := by
    have s := perm_sum (h.payments.map CCTP.Posting.net)
    rw [List.map_map] at s
    exact s
  rw [paired] at both
  rw [Totals, h.valid.conservation, Int.natCast_add, agree, both]

structure Reviewed (w : Window) : Prop where
  localFacts : Local w
  compatible : Compatible w
  cuts : EveryCut w
  netBySelector : ∀ s, net s w.journal = net s (w.included.map Entry.line)
  balance : Totals w

theorem review {w : Window} (h : Local w) (linked : Compatible w) : Reviewed w := by
  have comp := linked
  obtain ⟨_, _, reg, _, same, _, _, active⟩ := comp
  have all := at_every_cut h reg same
  obtain ⟨pre, hpre⟩ := split h
  have endCut := (all pre w.current [] hpre).1
  have agrees (s : Selector) : net s w.journal = net s (w.included.map Entry.line) := by
    rw [Window.journal, hpre]
    exact (endCut.amounts s).trans (net_perm s active)
  exact ⟨h, linked, all, agrees, totals h agrees⟩

theorem unique_by_value {α : Type} {l : List α} {key : α → Nat} {x y : α}
    (nd : (l.map key).Nodup) (hx : x ∈ l) (hy : y ∈ l) (eq : key x = key y) : x = y := by
  have diff : l.Pairwise (fun a b => key a ≠ key b) := List.pairwise_map.mp nd
  have both : l.Pairwise (fun a b => key a = key b → a = b) :=
    diff.imp fun h he => False.elim (h he)
  exact List.Pairwise.forall_of_forall_of_flip (fun _ _ _ => rfl) both
    (both.imp fun h he => (h he.symm).symm) hx hy eq

theorem Local.ids {w : Window} (h : Local w) :
    (w.entries.map (fun e => e.credit.order)).Nodup := by
  have nd := (h.payments.map CCTP.Posting.order).symm.nodup h.valid.journalOrders
  rw [List.map_map] at nd
  exact nd

theorem Local.nonces {w : Window} (h : Local w) :
    (w.entries.map (fun e => e.credit.nonce)).Nodup := by
  have nd := (h.payments.map CCTP.Posting.nonce).symm.nodup h.valid.journalNonces
  rw [List.map_map] at nd
  exact nd

private theorem all_entries {w : Window} (ok : Confirmed w) : w.included = w.entries :=
  List.filter_eq_self.mpr fun e he => decide_eq_true (ok e he)

/-- End-to-end evidence for one order. The receipt key is chosen by the
actual mint, never by a positional zip or by equal token amounts. -/
def Credited (w : Window) (burn : CCTP.Burn) : Prop :=
  ∃ r ∈ w.bridge.receipts, ∃ e ∈ w.entries, ∃ b ∈ w.current.blocks,
    CCTP.Wire.pack r.intent CCTP.Wire.empty = burn.message ∧
    r.intent.order = burn.order ∧ r.beneficiary = burn.beneficiary ∧
    r.credit > 0 ∧ r.credit + r.collected = burn.debit ∧
    r.collected ≤ burn.maxFee ∧ burn.minimum ≤ r.finality ∧
    e.credit = r.post w.bridge.route ∧ e.credit ∈ w.bridge.journal ∧
    (∀ other ∈ w.entries, other.credit.order = burn.order ∨
      other.credit.nonce = r.nonce → other = e) ∧
    (⟨burn.order, 0, burn.beneficiary, r.credit, 0⟩ : Order) ∈ w.ledger.policy.orders ∧
    e.key.chainId = w.bridge.route.destinationChainId ∧ e.key.token = w.bridge.route.mintToken ∧
    b.hash = e.key.blockHash ∧ b.height = r.block ∧
    b.height + w.ledger.policy.confirmations ≤
      w.ledger.policy.anchorHeight + w.current.blocks.length + 1 ∧
    (⟨e.key, 0, burn.beneficiary, r.credit⟩ : Transfer) ∈ b.transfers ∧
    e.position ∈ w.positions ∧
    net (byOrder burn.order) w.journal = (r.credit : Int) ∧
    ∀ choose : Nat → Bool,
      net (assigned e.key choose) w.journal = if choose burn.order then (r.credit : Int) else 0

theorem credit {w : Window} (reviewed : Reviewed w) (ok : Confirmed w)
    (burn : CCTP.Burn) (hb : burn ∈ w.bridge.burns) : Credited w burn := by
  have h := reviewed.localFacts
  obtain ⟨r, hr, msg, order, dest, pos, feeEq, _, fee, finality, same, _, _⟩ :=
    h.valid.settlements burn hb
  have hp : r.post w.bridge.route ∈ w.bridge.journal :=
    h.valid.postings.mem_iff.mp (List.mem_map_of_mem hr)
  obtain ⟨e, he, eq⟩ := List.mem_map.mp (h.payments.mem_iff.mpr hp)
  obtain ⟨_, _, registry, refs, blocks, _, positions, _⟩ := reviewed.compatible
  obtain ⟨chain, token, s, hs, matchReceipt, height⟩ := refs.2 e he
  have id : e.credit.order = burn.order := (congrArg CCTP.Posting.order eq).trans order
  have nonce : e.credit.nonce = r.nonce := congrArg CCTP.Posting.nonce eq
  have toAddr : e.credit.beneficiary = burn.beneficiary :=
    (congrArg CCTP.Posting.beneficiary eq).trans dest
  have units : e.credit.net = r.credit :=
    (congrArg CCTP.Posting.net eq).trans (h.valid.effects r hr).1.symm
  have sr := same s hs ((congrArg CCTP.Posting.order matchReceipt).trans id)
  subst s
  have eligible := ok e he
  obtain ⟨b, mem, hash⟩ := List.mem_map.mp eligible.1
  obtain ⟨bh, found⟩ := blocks _ (current_mem h) e he b mem hash
  have depth := eligible.2
  rw [← bh] at depth
  refine ⟨r, hr, e, he, b, mem, msg, order, dest, pos, feeEq, fee, finality, eq,
    by rw [eq]; exact hp, ?_, ?_, chain, token, hash, bh.trans height.symm, depth, ?_,
    positions e he eligible.1, ?_, ?_⟩
  · intro other ho conflict
    rcases conflict with oid | n
    · exact unique_by_value h.ids ho he (oid.trans id.symm)
    · exact unique_by_value h.nonces ho he (n.trans nonce.symm)
  · have invoice := registry.mem_iff.mpr (List.mem_map_of_mem he)
    simpa only [Entry.invoice, id, toAddr, units] using invoice
  · simpa only [Entry.transfer, toAddr, units] using found
  · rw [reviewed.netBySelector, all_entries ok, ← id, order_amount h.ids he, units]
  · intro choose
    obtain ⟨pre, preEq⟩ := split h
    have last := (reviewed.cuts pre w.current [] preEq).2 e he choose
    rw [value, ite_eq_left eligible, id, units] at last
    rw [Window.journal, preEq]
    exact last

structure Paid (w : Window) : Prop extends Reviewed w where
  confirmed : Confirmed w
  credited : ∀ burn ∈ w.bridge.burns, Credited w burn
  conserved : (w.bridge.burned : Int) = net everything w.journal + (w.bridge.fees : Int)

theorem paid {w : Window} (h : Reviewed w) (ok : Confirmed w) : Paid w := by
  have noPending : w.waiting = [] := by
    apply List.filter_eq_nil_iff.mpr
    intro e he
    have ready : w.ready e = true := decide_eq_true (ok e he)
    simp [ready]
  have balance := h.balance
  rw [Totals, noPending] at balance
  exact ⟨h, ok, credit h ok, by simpa [amount] using balance⟩

/-- The signed change between any two commits is forced, even when the
refreshes in between switch forks several times. -/
theorem Reviewed.change {w : Window} (h : Reviewed w)
    (pre mid post : List Frame) (f g : Frame)
    (cut : w.ledger.frames = pre ++ f :: (mid ++ g :: post))
    {e : Entry} (he : e ∈ w.entries) :
    net (assigned e.key (fun id => id == e.credit.order))
      ((mid ++ [g]).flatMap Frame.batch) =
      value w.ledger.policy g e - value w.ledger.policy f e := by
  let choose := fun id => id == e.credit.order
  have before := (h.cuts pre f (mid ++ g :: post) cut).2 e he choose
  have step : w.ledger.frames = (pre ++ f :: mid) ++ g :: post := by
    rw [cut]
    simp [List.append_assoc]
  have after := (h.cuts (pre ++ f :: mid) g post step).2 e he choose
  have parts : (pre ++ f :: mid) ++ [g] = (pre ++ [f]) ++ (mid ++ [g]) := by
    simp [List.append_assoc]
  rw [parts, List.flatMap_append, net_append, before] at after
  simp only [choose, beq_self_eq_true, ite_true] at after
  omega

theorem Reviewed.reversal {w : Window} (h : Reviewed w)
    (pre mid post : List Frame) (f g : Frame)
    (cut : w.ledger.frames = pre ++ f :: (mid ++ g :: post))
    {e : Entry} (he : e ∈ w.entries)
    (was : Eligible w.ledger.policy f e) (gone : ¬ Eligible w.ledger.policy g e) :
    net (assigned e.key (fun id => id == e.credit.order))
      ((mid ++ [g]).flatMap Frame.batch) = -(e.credit.net : Int) := by
  rw [h.change pre mid post f g cut he, value, ite_eq_right gone, value, ite_eq_left was]
  omega

abbrev Required (w : Window) (e : Entry) : Prop :=
  e.invoice ∈ w.ledger.policy.orders ∧
  e.key.chainId = w.ledger.policy.chainId ∧ e.key.token = w.ledger.policy.token ∧
  e.position ∈ w.positions ∧
  net (assigned e.key (fun id => id == e.credit.order)) w.journal = (e.credit.net : Int)

def unmatched (w : Window) :=
  (w.entries.filter fun e => !decide (Required w e)).map (fun e => e.credit.order)

theorem Paid.required {w : Window} (h : Paid w) {e : Entry} (he : e ∈ w.entries) :
    Required w e := by
  obtain ⟨chain, token, registry, refs, _, _, positions, _⟩ := h.compatible
  have valid := h.confirmed e he
  have fact := refs.2 e he
  refine ⟨registry.mem_iff.mpr (List.mem_map_of_mem he), fact.1.trans chain.symm,
    fact.2.1.trans token.symm, positions e he valid.1, ?_⟩
  obtain ⟨pre, preEq⟩ := split h.localFacts
  have yes := (h.cuts pre w.current [] preEq).2 e he (fun id => id == e.credit.order)
  rw [Window.journal, preEq]
  rw [value, ite_eq_left valid] at yes
  simpa using yes

theorem missing_order {w : Window} {id : Nat} (bad : id ∈ unmatched w) : ¬ Paid w := by
  intro h
  obtain ⟨e, mem, _⟩ := List.mem_map.mp bad
  obtain ⟨he, fail⟩ := List.mem_filter.mp mem
  simp [h.required he] at fail

end DirectCredit
