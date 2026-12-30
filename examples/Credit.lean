import CreditRecords

/-!
The first two deployments agree on invoice terms but use different tokens.
A business-key match is useful for comparing settlement instructions. It
does not identify a transfer and cannot authorize a second merchant credit.
The forwarding experiment below joins two separate transfers of the same
asset to the actual destination mints, and checks a swapped order registry.
-/
namespace Credit
open StablecoinLedger
set_option maxRecDepth 64000
set_option maxHeartbeats 20000000

structure Invoice where
  chain : Nat
  number : Nat
  beneficiary : Nat
  units : Nat
  deriving DecidableEq

def billed (p : Policy) (o : Order) : Invoice := ⟨p.chainId, o.id, o.deposit, o.due⟩

def paid (r : CCTP.Posting) : Invoice := ⟨r.chainId, r.order, r.beneficiary, r.net⟩

def Terms (b : CCTP.Trace) (p : Policy) :=
  (b.journal.map paid).Perm (p.orders.map (billed p))

instance (b : CCTP.Trace) (p : Policy) : Decidable (Terms b p) := by
  unfold Terms
  infer_instance

def Assets (b : CCTP.Trace) (p : Policy) :=
  (b.journal.map fun r => (paid r, r.token)).Perm
    (p.orders.map fun o => (billed p o, p.token))

instance (b : CCTP.Trace) (p : Policy) : Decidable (Assets b p) := by
  unfold Assets
  infer_instance

/-- Invoice coverage preserves operational identity even if every order has
    the same credit amount. The local token has its own deployment identity. -/
def Covered (b : CCTP.Trace) (p : Policy) (burn : CCTP.Burn) : Prop :=
  ∃ o ∈ p.orders, o.id = burn.order ∧ o.deposit = burn.beneficiary ∧
    p.chainId = b.route.destinationChainId ∧ ∃ r ∈ b.receipts,
      CCTP.Wire.pack r.intent CCTP.Wire.empty = burn.message ∧
      r.intent.order = o.id ∧ r.beneficiary = o.deposit ∧
      r.credit = o.due ∧ r.credit + r.collected = burn.debit ∧
      r.collected ≤ burn.maxFee ∧ burn.minimum ≤ r.finality ∧
      (∀ s ∈ b.receipts, s.intent.order = o.id → s = r) ∧
      (⟨o.id, r.nonce, o.deposit, o.due, p.chainId, b.route.mintToken⟩ : CCTP.Posting) ∈ b.journal ∧
      (∀ j ∈ b.journal, j.order = o.id ∨ j.nonce = r.nonce → j = r.post b.route)

theorem covered {b : CCTP.Trace} {p : Policy} (valid : CCTP.Valid b)
    (terms : Terms b p) (burn : CCTP.Burn) (hb : burn ∈ b.burns) : Covered b p burn := by
  obtain ⟨r, hr, msg, order, dest, _, split, _, fee, fin, only, posted, unique⟩ :=
    valid.settlements burn hb
  obtain ⟨o, ho, same⟩ := List.mem_map.mp (terms.mem_iff.mp (List.mem_map_of_mem posted))
  have id : o.id = burn.order := congrArg Invoice.number same
  have addr : o.deposit = burn.beneficiary := congrArg Invoice.beneficiary same
  have chain : p.chainId = b.route.destinationChainId := congrArg Invoice.chain same
  have due : o.due = r.credit := congrArg Invoice.units same
  refine ⟨o, ho, id, addr, chain, r, hr, msg, order.trans id.symm, dest.trans addr.symm,
    due.symm, split, fee, fin, ?_, ?_, ?_⟩
  · rwa [id]
  · rwa [id, addr, due, chain]
  · rwa [id]

/-- A token-aware join can never match a bridge posting with a different
    contract, even when the exact invoice permutation has been established. -/
theorem registered {b : CCTP.Trace} {p : Policy} (assets : Assets b p)
    {r : CCTP.Posting} (h : r ∈ b.journal) : r.token = p.token := by
  obtain ⟨o, _, eq⟩ := List.mem_map.mp (assets.mem_iff.mp (List.mem_map_of_mem h))
  exact (congrArg Prod.snd eq).symm

abbrev bridge := BridgeGood.Replay.sample
abbrev bookRun := MerchantGood.Replay.sample

theorem sameTerms : Terms bridge bookRun.policy := by decide +kernel

theorem distinctAssets : ¬ Assets bridge bookRun.policy := by
  intro linked
  have eq := registered linked (List.getElem_mem (l := bridge.journal) (n := 0) (by decide +kernel))
  exact absurd eq (by decide +kernel)

theorem businessTerms (burn : CCTP.Burn) (hb : burn ∈ bridge.burns) :
    Covered bridge bookRun.policy burn :=
  covered BridgeGood.Replay.result sameTerms burn hb

theorem swappedOrders : ¬ Terms BridgeFault.Replay.sample bookRun.policy := by decide +kernel

/-- Two qualified deposits followed by a source reorganization. An orphaned
    log disappears from the cumulative journal even though the two account
    balances are unchanged. -/
def firstKey := (bookRun.frames[1]'(by decide +kernel)).batch[0].key

def through (n : Nat) := (bookRun.frames.take n).flatMap Frame.batch

theorem orphan :
    net (onKey firstKey) (through 2) = 1000000 ∧
    net (onKey firstKey) (through 3) = 0 ∧
    bookRun.frames[1]?.map Frame.posted = bookRun.frames[2]?.map Frame.posted := by
  have h := at_cut (bookRun.frames.take 2) (bookRun.frames.drop 3)
    (bookRun.frames[2]'(by decide +kernel))
    (p := bookRun.policy) (past := []) (prior := []) (journal := [])
    MerchantGood.Replay.result.2.2
  exact ⟨by decide +kernel, h.absent_zero firstKey (by decide +kernel), by decide +kernel⟩

theorem balancesHideMisallocation :
    MerchantFault.Replay.sample.frames.map Frame.posted = bookRun.frames.map Frame.posted ∧
    Terms bridge MerchantFault.Replay.sample.policy ∧ ¬ Valid MerchantFault.Replay.sample :=
  ⟨by decide +kernel, by decide +kernel, MerchantFault.Replay.refuted⟩

theorem hidden :
    withoutAttribution bookRun = withoutAttribution MerchantFault.Replay.sample :=
  by decide +kernel

theorem attributionRequired :
    ¬ ∃ test : StablecoinLedger.Trace → Bool, ∀ t, test (withoutAttribution t) = true ↔ Valid t :=
  attribution_necessary MerchantGood.Replay.result MerchantFault.Replay.refuted hidden

theorem bridgePairingFailure :
    let bad := BridgeFault.Replay.sample
    bad.posted = bridge.posted ∧
    bad.journal.map CCTP.Posting.order = bridge.journal.map CCTP.Posting.order ∧
    (bad.journal.map (fun r => { r with order := 0 })).Perm
      (bridge.journal.map (fun r => { r with order := 0 })) ∧ ¬ CCTP.Valid bad := by
  let p := bridge.journal[0]'(by decide +kernel)
  let q := bridge.journal[1]'(by decide +kernel)
  have eq : BridgeFault.Replay.sample =
      { bridge with journal := CCTP.mispair p q [] } := by decide +kernel
  dsimp only
  rw [eq]
  exact BridgeGood.Replay.result.mispaired (p := p) (q := q) (rest := []) (by decide +kernel)

/-! A second experiment uses the *same* destination deployment. Each bridge
beneficiary pays a separate merchant address. The bridge mint and the ERC-20
payment are different events. Only the latter appears in the merchant book.
Block heights and occurrence IDs refer to the local test envelope. -/

def payerTerms (p : Policy) (o : Order) : Invoice × Nat :=
  (⟨p.chainId, o.id, o.payer, o.due⟩, p.token)

/-- The beneficiary on the bridge is the payer in the merchant registry.
All transfers use the same unit without a conversion or second fee. -/
def Assigned (b : CCTP.Trace) (p : Policy) :=
  (b.journal.map fun r => (paid r, r.token)).Perm (p.orders.map (payerTerms p))

instance (b : CCTP.Trace) (p : Policy) : Decidable (Assigned b p) := by
  unfold Assigned
  infer_instance

private theorem order_unique {p : Policy} (ok : p.ok = true)
    {o q : Order} (ho : o ∈ p.orders) (hq : q ∈ p.orders) (eq : o.id = q.id) : o = q := by
  simp only [Policy.ok, Bool.and_eq_true, decide_eq_true_eq] at ok
  have diff := List.pairwise_map.mp ok.1.1.2
  have both : p.orders.Pairwise (fun a b => a.id = b.id → a = b) :=
    diff.imp fun ne he => False.elim (ne he)
  exact List.Pairwise.forall_of_forall_of_flip (fun _ _ _ => rfl) both
    (both.imp fun h e => (h e.symm).symm) ho hq eq

private theorem positive_row (id : Nat) (xs : List Posting)
    (h : net (fun _ n => n == id) xs > 0) :
    ∃ r ∈ xs, r.orderId = id ∧ r.delta > 0 := by
  induction xs with
  | nil => simp at h
  | cons r rs ih =>
    rw [net_cons, Posting.amount] at h
    by_cases tail : net (fun _ n => n == id) rs > 0
    · obtain ⟨x, hx, more⟩ := ih tail
      exact ⟨x, List.mem_cons_of_mem _ hx, more⟩
    · split at h
      · next matched => exact ⟨r, List.mem_cons_self, beq_iff_eq.mp matched, by omega⟩
      · omega

private theorem cut_facts {p : Policy} {past : List Key} {prior journal : List Posting}
    (pre post : List Frame) (f : Frame)
    (h : History p past prior journal (pre ++ f :: post)) :
    f.headers p = true ∧ f.routed p = true := by
  induction pre generalizing past prior journal with
  | nil => exact ⟨h.1.1, h.2.1⟩
  | cons _ _ ih => exact ih h.2.2.2.2.2.2.2

private theorem later {height parent : Nat} {bs : List Block}
    (h : linked height parent bs = true) {b : Block} (hb : b ∈ bs) : height < b.height := by
  induction bs generalizing height parent with
  | nil => contradiction
  | cons a as ih =>
    simp only [linked, Bool.and_eq_true, beq_iff_eq] at h
    rcases List.mem_cons.mp hb with rfl | rest
    · omega
    · have := ih h.2 rest
      omega

/-- A positive reconciled balance forces the existence of a confirmed
forward transfer. Recover its key, full amount and exact net in the
append-only journal, even if older blocks were rolled back. -/
private theorem paid_from {p : Policy} {o : Order} {f : Frame} {j : List Posting}
    (ok : p.ok = true) (ho : o ∈ p.orders) (headers : f.headers p = true)
    (routed : f.routed p = true) (reconciled : Reconciled p j f)
    (full : f.posted = p.orders.map (fun a => (a.due : Int))) (pos : o.due > 0) :
    ∃ block ∈ f.blocks, ∃ e ∈ block.transfers,
      p.anchorHeight < block.height ∧
      block.height + p.confirmations ≤ p.anchorHeight + f.blocks.length + 1 ∧
      e.key.chainId = p.chainId ∧ e.key.token = p.token ∧ e.key.blockHash = block.hash ∧
      e.sender = o.payer ∧ e.recipient = o.deposit ∧ e.units = o.due ∧
      net (onKey e.key) j = (o.due : Int) ∧
      net (fun _ n => n == o.id) j = (o.due : Int) := by
  have totals := reconciled.balances_match.symm.trans full
  unfold balances at totals
  have orderTotal := List.map_inj_left.mp totals o ho
  have positive : net (fun _ n => n == o.id) (f.active p) > 0 := by
    rw [← reconciled.amounts, orderTotal]
    omega
  obtain ⟨r, hr, rid, delta⟩ := positive_row o.id _ positive
  obtain ⟨e, he, q, hq, route, eq⟩ := mem_book.mp hr
  subst r
  have same := order_unique ok hq ho rid
  subst q
  have eTo : e.recipient = o.deposit := by
    simp only [allocate] at delta
    split at delta
    · next h => exact beq_iff_eq.mp h
    · omega
  have distinct : o.payer ≠ o.deposit := by
    simp only [Policy.ok, Bool.and_eq_true, List.all_eq_true] at ok
    have hn := (ok.2 o ho).2
    intro h
    have yes : o.payer ∈ p.orders.map Order.deposit := List.mem_map.mpr ⟨o, ho, h.symm⟩
    simp [yes] at hn
  simp only [routes, Bool.or_eq_true, Bool.and_eq_true, beq_iff_eq] at route
  have pay : e.sender = o.payer ∧ e.units = o.due := by
    rcases route with yes | no
    · exact ⟨yes.1.1, yes.2⟩
    · exact False.elim (distinct (no.1.2.symm.trans eTo))
  obtain ⟨block, hb, step, deep⟩ := (ready_iff_depth headers e).mp he
  simp only [Frame.headers, Bool.and_eq_true, List.all_eq_true, beq_iff_eq] at headers
  have key := (headers.2 block hb).2 e step
  refine ⟨block, hb, e, step, later headers.1.1.1 hb, deep, key.1.1, key.1.2,
    key.2, pay.1, eTo, pay.2, ?_, orderTotal⟩
  have byKey := (reconciled.amounts _).trans (counted_once (Frame.routed_unique routed) hr)
  simpa [allocate, eTo, pay.2] using byKey

/-- At a fully paid cut, each burn has a unique bridge settlement, a
subsequent payment from that beneficiary, and a merchant journal with the
required net on both the payment and the order. -/
def Forwarded (b : CCTP.Trace) (p : Policy) (f : Frame) (j : List Posting)
    (burn : CCTP.Burn) : Prop :=
  ∃ r ∈ b.receipts, ∃ o ∈ p.orders, ∃ block ∈ f.blocks, ∃ e ∈ block.transfers,
    CCTP.Wire.pack r.intent CCTP.Wire.empty = burn.message ∧
    r.intent.order = burn.order ∧ r.beneficiary = burn.beneficiary ∧
    (∀ s ∈ b.receipts, s.intent.order = burn.order → s = r) ∧
    r.post b.route ∈ b.journal ∧
    (∀ row ∈ b.journal, row.order = burn.order ∨ row.nonce = r.nonce → row = r.post b.route) ∧
    o.id = burn.order ∧ o.payer = r.beneficiary ∧
    e.key.chainId = b.route.destinationChainId ∧ e.key.token = b.route.mintToken ∧
    e.key.blockHash = block.hash ∧ r.block < block.height ∧
    block.height + p.confirmations ≤ p.anchorHeight + f.blocks.length + 1 ∧
    e.sender = r.beneficiary ∧ e.recipient = o.deposit ∧
    e.units = r.credit ∧ e.units + r.collected = burn.debit ∧
    r.collected ≤ burn.maxFee ∧ burn.minimum ≤ r.finality ∧
    net (onKey e.key) j = (r.credit : Int) ∧
    net (fun _ n => n == burn.order) j = (r.credit : Int)

theorem forwarded {b : CCTP.Trace} {m : Trace} (valid : CCTP.Valid b)
    (booked : Valid m) (assigned : Assigned b m.policy)
    (before : ∀ r ∈ b.receipts, r.block ≤ m.policy.anchorHeight)
    (pre post : List Frame) (f : Frame) (cut : m.frames = pre ++ f :: post)
    (full : f.posted = m.policy.orders.map (fun a => (a.due : Int)))
    (burn : CCTP.Burn) (hb : burn ∈ b.burns) :
    Forwarded b m.policy f ((pre ++ [f]).flatMap Frame.batch) burn := by
  obtain ⟨r, hr, msg, rid, dest, pos, split, _, fee, fin, only, posted, unique⟩ :=
    valid.settlements burn hb
  obtain ⟨o, ho, terms⟩ := List.mem_map.mp (assigned.mem_iff.mp (List.mem_map_of_mem posted))
  have id : o.id = burn.order := congrArg (fun a => a.1.number) terms
  have payer : o.payer = burn.beneficiary := congrArg (fun a => a.1.beneficiary) terms
  have chain : m.policy.chainId = b.route.destinationChainId := congrArg (fun a => a.1.chain) terms
  have asset : m.policy.token = b.route.mintToken := congrArg Prod.snd terms
  have due : o.due = r.credit := congrArg (fun a => a.1.units) terms
  have history := booked.2.2
  rw [cut] at history
  obtain ⟨headers, routed⟩ := cut_facts pre post f history
  have settled := at_cut pre post f history
  obtain ⟨block, hblock, e, he, late, depth, cid, token, hash, who, toAddr, amount, byLog, byId⟩ :=
    paid_from booked.1 ho headers routed settled full (by rwa [due])
  have credit : e.units = r.credit := amount.trans due
  have account := payer.trans dest.symm
  refine ⟨r, hr, o, ho, block, hblock, e, he, msg, rid, dest, only, ?_, unique,
    id, account, cid.trans chain, token.trans asset, hash, Nat.lt_of_le_of_lt (before r hr) late,
    depth, who.trans account, toAddr, credit, by rwa [credit], fee, fin, ?_, ?_⟩
  · exact (unique _ posted (Or.inl rfl)) ▸ posted
  · simpa only [List.nil_append, due] using byLog
  · simpa only [List.nil_append, due, id] using byId

abbrev shop := MerchantForward.Replay.sample
abbrev swappedShop := MerchantReassigned.Replay.sample

theorem paymentRoute : Assigned bridge shop.policy := by decide +kernel

theorem paidOrders (burn : CCTP.Burn) (hb : burn ∈ bridge.burns) :
    Forwarded bridge shop.policy (shop.frames[2]'(by decide +kernel))
      (shop.frames.flatMap Frame.batch) burn := by
  have early : ∀ r ∈ bridge.receipts, r.block ≤ shop.policy.anchorHeight := by decide +kernel
  exact forwarded BridgeGood.Replay.result MerchantForward.Replay.result paymentRoute early
    (shop.frames.take 2) [] (shop.frames[2]'(by decide +kernel)) (by decide +kernel)
    (by decide +kernel) burn hb

/-- Both local ledgers accept the same transfer logs with identical wallet
and posted balances. Only one assignment agrees with the source burns. -/
theorem separateChecksMissSwap :
    Valid shop ∧ Valid swappedShop ∧ CCTP.Valid bridge ∧
    shop.frames.map Frame.blocks = swappedShop.frames.map Frame.blocks ∧
    shop.frames.map Frame.wallet = swappedShop.frames.map Frame.wallet ∧
    shop.frames.map Frame.posted = swappedShop.frames.map Frame.posted ∧
    Assigned bridge shop.policy ∧ ¬ Assigned bridge swappedShop.policy :=
  ⟨MerchantForward.Replay.result, MerchantReassigned.Replay.result,
   BridgeGood.Replay.result, by decide +kernel, by decide +kernel,
   by decide +kernel, paymentRoute, by decide +kernel⟩

/-- Every order is wrong in the second registry, independently of the
cut chosen for reconciliation or the choice of a journal. -/
theorem neitherPaid (burn : CCTP.Burn) (hb : burn ∈ bridge.burns) (f : Frame) (j : List Posting) :
    ¬ Forwarded bridge swappedShop.policy f j burn := by
  have different : ∀ b ∈ bridge.burns, ∀ o ∈ swappedShop.policy.orders,
      o.id = b.order → o.payer ≠ b.beneficiary := by decide +kernel
  rintro ⟨r, _, o, ho, _, _, _, _, _, _, dest, _, _, _, id, payer, _⟩
  exact different burn hb o ho id (payer.trans dest)

end Credit
