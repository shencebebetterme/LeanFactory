import Rule
def sample : Nat := 7
theorem accepted : Nat.succ sample = 8 := rfl
def feed {α : Sort _} (f : α → α) (h : α) : α := f h
theorem iteDead : 7 = sample := if True then rfl else sound sample accepted
theorem diteDead : 7 = sample := dite (7 = 7) (fun _ => rfl) (fun _ => sound sample accepted)
theorem pairIgnored : 7 = sample :=
  And.casesOn (motive := fun _ => 7 = sample) ⟨sound sample accepted, True.intro⟩ (fun _ _ => rfl)
theorem pairSelect : 7 = sample :=
  And.casesOn (motive := fun _ => 7 = sample) ⟨sound sample accepted, (rfl : 7 = sample)⟩ (fun _ h => h)
theorem feedDropped : 7 = sample := feed (fun _ => rfl) (sound sample accepted)
theorem feedInsidePair : 7 = sample :=
  And.casesOn (motive := fun _ => 7 = sample) ⟨sound sample accepted, True.intro⟩
    (fun h _ => feed (fun _ => rfl) h)
theorem natZero : 7 = sample :=
  Nat.casesOn (motive := fun _ => 7 = sample) 0 rfl (fun _ => sound sample accepted)
theorem pairLive : 7 = sample :=
  And.casesOn (motive := fun _ => 7 = sample) ⟨sound sample accepted, (rfl : 7 = sample)⟩ (fun h _ => h)
theorem feedLive : 7 = sample := feed (fun h => h) (sound sample accepted)

def other : Nat := 7
def passive (n : Nat) : Prop := 7 = (if True then other else n)
theorem wrongTarget : passive sample := sound sample accepted
theorem wrongInput : 7 = sample := sound other accepted
theorem hiddenWitness : Nat.succ (if True then other else sample) = 8 := rfl
theorem wrongPremise : 7 = sample := sound sample hiddenWitness

open Totals

def a := 2
def b := 7
def c := 5
def observed := 14
theorem matchesTotal : compute a b c = observed := rfl
theorem fits : eligible a b := by unfold eligible a b; decide +kernel

theorem balanced : reconciled a b c observed :=
  @Eq.mpr (reconciled a b c observed) (reconciled a b c (compute a b c))
    (id (congrArg (fun z => reconciled a b c z) (Eq.symm matchesTotal)))
    (reconcile a b c (id fits))

def ignored (n : Nat) := reconciled a b c (if True then compute a b c else n)
theorem wrongTotal : ignored observed :=
  @Eq.mpr (reconciled a b c observed) (reconciled a b c (compute a b c))
    (id (congrArg (fun z => reconciled a b c z) (Eq.symm matchesTotal)))
    (reconcile a b c (id fits))
