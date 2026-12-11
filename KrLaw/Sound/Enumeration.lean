namespace KrLaw.Sound

/-- A finite list that covers every element of a type. -/
structure Enumeration (α : Type u) where
  values : List α
  complete : ∀ a, a ∈ values

namespace Enumeration

/-- All functions whose value at each coordinate is drawn from that coordinate's list. -/
def cartesian {α : Type u} : {n : Nat} → (Fin n → List α) → List (Fin n → α)
  | 0, _ => [Fin.elim0]
  | n + 1, choices =>
    let tails := cartesian (fun i : Fin n => choices i.succ)
    (choices 0).flatMap fun head => tails.map fun tail => Fin.cases head tail

theorem mem_cartesian_iff {α : Type u} {n : Nat} {choices : Fin n → List α}
    {x : Fin n → α} : x ∈ cartesian choices ↔ ∀ i, x i ∈ choices i := by
  induction n with
  | zero =>
    simp only [cartesian, List.mem_singleton, Fin.forall_fin_zero, iff_true]
    exact funext fun i => Fin.elim0 i
  | succ n ih =>
    simp only [cartesian, List.mem_flatMap, List.mem_map]
    constructor
    · rintro ⟨head, hhead, tail, htail, rfl⟩
      rw [Fin.forall_fin_succ]
      exact ⟨by simpa using hhead, fun i => by simpa using ih.mp htail i⟩
    · intro hx
      refine ⟨x 0, hx 0, fun i => x i.succ, ih.mpr (fun i => hx i.succ), ?_⟩
      funext i
      refine Fin.cases ?_ (fun j => ?_) i <;> simp

def bool : Enumeration Bool where
  values := [false, true]
  complete a := by cases a <;> simp

def unit : Enumeration Unit where
  values := [()]
  complete a := by cases a <;> simp

def bools (n : Nat) : Enumeration (Fin n → Bool) where
  values := cartesian (fun _ => bool.values)
  complete x := mem_cartesian_iff.mpr (fun i => bool.complete (x i))

end Enumeration

end KrLaw.Sound
