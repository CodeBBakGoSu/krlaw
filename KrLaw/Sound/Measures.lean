import KrLaw.Sound.Enumeration

namespace KrLaw.Sound

abbrev Measures (n : Nat) := Fin n → Nat
abbrev Thresholds (n : Nat) := Fin n → List Nat

namespace Thresholds

/-- Group the named cuts by their measure. -/
def ofCuts (cuts : List (Fin n × Nat)) : Thresholds n := fun i =>
  cuts.filterMap fun (j, k) => if j = i then some k else none

theorem mem_ofCuts {cuts : List (Fin n × Nat)} {i : Fin n} {k : Nat}
    (h : (i, k) ∈ cuts) : k ∈ ofCuts cuts i :=
  List.mem_filterMap.mpr ⟨(i, k), h, by simp⟩

/-- One grid point for each combination of zero and named cuts along each measure. -/
def grid (K : Thresholds n) : List (Measures n) :=
  Enumeration.cartesian fun i => (0 :: K i).eraseDups

theorem mem_grid_iff {K : Thresholds n} {x : Measures n} :
    x ∈ K.grid ↔ ∀ i, x i ∈ 0 :: K i := by
  haveI : LawfulBEq Nat := instLawfulBEq
  simp only [grid, Enumeration.mem_cartesian_iff, List.mem_eraseDups]

private def floorCut (cuts : List Nat) (x : Nat) : Nat :=
  ((cuts.filter fun k => decide (k ≤ x)).max?).getD 0

private theorem floorCut_mem_and_le (cuts : List Nat) (x : Nat) :
    floorCut cuts x ∈ 0 :: cuts ∧ floorCut cuts x ≤ x := by
  unfold floorCut
  cases h : (cuts.filter fun k => decide (k ≤ x)).max? with
  | none => simp
  | some k =>
    haveI : Std.MaxEqOr Nat := Std.LawfulOrderMax.toMaxEqOr
    obtain ⟨hk, hle⟩ := List.mem_filter.mp (List.max?_mem h)
    exact ⟨List.mem_cons_of_mem _ hk, of_decide_eq_true hle⟩

private theorem le_floorCut {cuts : List Nat} {x k : Nat}
    (hk : k ∈ cuts) (hx : k ≤ x) : k ≤ floorCut cuts x :=
  List.le_max?_getD_of_mem (List.mem_filter.mpr ⟨hk, decide_eq_true hx⟩)

/-- Replace each value with the largest of zero and the named cuts at or below it. -/
def representative (K : Thresholds n) (x : Measures n) : Measures n :=
  fun i => floorCut (K i) (x i)

theorem representative_mem (K : Thresholds n) (x : Measures n) :
    K.representative x ∈ K.grid :=
  mem_grid_iff.mpr fun i => (floorCut_mem_and_le (K i) (x i)).1

theorem representative_ge_iff {K : Thresholds n} {x : Measures n} {i : Fin n} {k : Nat}
    (hk : k ∈ K i) : k ≤ K.representative x i ↔ k ≤ x i :=
  ⟨fun h => Nat.le_trans h (floorCut_mem_and_le (K i) (x i)).2, le_floorCut hk⟩

theorem representative_lt_iff {K : Thresholds n} {x : Measures n} {i : Fin n} {k : Nat}
    (hk : k ∈ K i) : K.representative x i < k ↔ x i < k := by
  simpa only [Nat.not_le] using not_congr (representative_ge_iff (x := x) hk)

end Thresholds

/-- Boolean combinations of comparisons between a measure and a fixed natural number. -/
inductive Condition (n : Nat) where
  | under (i : Fin n) (k : Nat)
  | atLeast (i : Fin n) (k : Nat)
  | both (a b : Condition n)
  | either (a b : Condition n)
  | neg (a : Condition n)
  | always
deriving Repr

namespace Condition

/-- An inclusive upper bound at `k` changes truth at the cut `k + 1`. -/
def atMost (i : Fin n) (k : Nat) : Condition n := .under i (k + 1)

def eval : Condition n → Measures n → Bool
  | .under i k, x => decide (x i < k)
  | .atLeast i k, x => decide (k ≤ x i)
  | .both a b, x => a.eval x && b.eval x
  | .either a b, x => a.eval x || b.eval x
  | .neg a, x => !a.eval x
  | .always, _ => true

/-- The (measure, cut) pairs on which a condition depends. -/
def cuts : Condition n → List (Fin n × Nat)
  | .under i k | .atLeast i k => [(i, k)]
  | .both a b | .either a b => a.cuts ++ b.cuts
  | .neg a => a.cuts
  | .always => []

/-- Evaluation is constant on each grid cell when the grid includes the condition's cuts. -/
theorem eval_representative (c : Condition n) (K : Thresholds n) (x : Measures n)
    (hK : ∀ p ∈ c.cuts, p.2 ∈ K p.1) : c.eval (K.representative x) = c.eval x := by
  induction c with
  | under i k =>
    exact decide_eq_decide.mpr
      (Thresholds.representative_lt_iff (x := x) (hK (i, k) (List.mem_singleton_self _)))
  | atLeast i k =>
    exact decide_eq_decide.mpr
      (Thresholds.representative_ge_iff (x := x) (hK (i, k) (List.mem_singleton_self _)))
  | both a b iha ihb =>
    simp only [eval]
    rw [iha (fun p hp => hK p (List.mem_append_left _ hp)),
      ihb (fun p hp => hK p (List.mem_append_right _ hp))]
  | either a b iha ihb =>
    simp only [eval]
    rw [iha (fun p hp => hK p (List.mem_append_left _ hp)),
      ihb (fun p hp => hK p (List.mem_append_right _ hp))]
  | neg a ih =>
    simp only [eval]
    rw [ih hK]
  | always => rfl

end Condition

end KrLaw.Sound
