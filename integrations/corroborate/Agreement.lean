import Binding

/-!
Each provider's observation is accepted by the complete local release
predicate. The pair contributes one set of nonces and transfer positions.
Different finality branches must never be silently treated as a match.
-/
namespace Corroboration

open DirectCredit

deriving instance DecidableEq for DirectCredit.ReceiptImage

structure View where
  bridge : CCTP.RPC.Window
  receipts : StablecoinLedger.Rpc.Capture
  merchant : StablecoinLedger.Trace
  images : Images
  deriving DecidableEq

def Ready (x : View) := Release x.bridge x.receipts x.merchant x.images

abbrev Rows (x : View) := x.bridge.credits.map (consumption x.bridge)

structure Approved (x y : View) (rows : List (List Nat)) : Prop where
  first : Ready x
  second : Ready y
  same : x = y
  list : Rows x = rows

variable {x y : View} {rows : List (List Nat)}

theorem Approved.both (ok : Approved x y rows) :
    Rows x = rows ∧ Rows y = rows :=
  ⟨ok.list, (congrArg Rows ok.same.symm).trans ok.list⟩

/-- The *same* burn and occurrence, including the block, transaction
slot, global log index, fee and beneficiary, is justified by both views. -/
theorem Approved.witness (ok : Approved x y rows) {row : List Nat} (h : row ∈ rows) :
    ∃ pay ∈ x.bridge.credits, pay ∈ y.bridge.credits ∧ row = consumption x.bridge pay ∧
      ∃ burn ∈ x.bridge.trace.burns, burn ∈ y.bridge.trace.burns ∧
        Direct x.bridge x.receipts x.merchant burn pay ∧ Direct y.bridge y.receipts y.merchant burn pay := by
  rw [← ok.list] at h
  obtain ⟨pay, atPay, rowEq, burn, atBurn, seen⟩ := Release.exported ok.first h
  rw [← ok.same]
  exact ⟨pay, atPay, atPay, rowEq, burn, atBurn, atBurn, seen, seen⟩

/-- A single conflicting confirmation header rules out every release
list, even if the two local checks and the proposed lists agree. -/
theorem headerMismatch (branch : CCTP.RPC.Window → CCTP.RPC.Branch) (i : Nat)
    (mismatch : (branch x.bridge).blocks[i]? ≠ (branch y.bridge).blocks[i]?) :
    ¬ Approved x y rows := by
  intro ok
  exact mismatch (congrArg (fun v => (branch v.bridge).blocks[i]?) ok.same)

end Corroboration
