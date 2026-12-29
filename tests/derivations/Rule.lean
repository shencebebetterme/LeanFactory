theorem sound (n : Nat) (h : Nat.succ n = 8) : 7 = n := (Nat.succ.inj h).symm

namespace Totals

def eligible (a b : Nat) : Prop := a ≤ b
def compute (a b c : Nat) : Nat := a + b + c
def reconciled (a b c total : Nat) : Prop := total = a + b + c ∧ a ≤ b
theorem reconcile (a b c : Nat) (h : eligible a b) : reconciled a b c (compute a b c) :=
  ⟨rfl, h⟩

end Totals
