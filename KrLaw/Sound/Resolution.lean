import KrLaw.Sound.Kernel

/-!
# 규칙의 우선 적용

명시된 우선 조항을 모두 반영한 뒤, 특별법 우선 또는 신법 우선을 하나씩 시험할 수 있다.
우선 관계는 양쪽 규칙이 적용되는 사례에서 작동한다. 실제로 남은 규칙의 결과를 보고
해당 사례에서 모순이나 실행 불가능, 목적 위반을 해소했는지 판단한다.
-/

namespace KrLaw.Sound

namespace Law

variable {Case Out Meaning : Type} (L : Law Case Out Meaning)

/-- 모델의 모든 사례를 놓고 볼 때 `special`의 적용 범위는 `general`의 적용 범위의 진부분집합이다. -/
def MoreSpecific (special general : L.RuleId) : Prop :=
  (∀ c, L.Applies c special → L.Applies c general) ∧
    ∃ c, L.Applies c general ∧ ¬ L.Applies c special

theorem not_moreSpecific_of_same_coverage {i j : L.RuleId}
    (same : ∀ c, L.Applies c i ↔ L.Applies c j) : ¬ L.MoreSpecific i j :=
  fun ⟨_, c, hj, hi⟩ => hi ((same c).mpr hj)

end Law

/-- `notwithstanding`은 문구를 둔 규칙을, `subjectTo`는 인용한 규칙을 우선시킨다. -/
inductive PriorityForm where
  | notwithstanding
  | subjectTo
  deriving DecidableEq, Repr

structure PriorityClause {Case Out Meaning : Type} (L : Law Case Out Meaning) where
  form : PriorityForm
  /-- 두 문구에서 A에 해당하는 규칙. -/
  rule : L.RuleId
  /-- 두 문구에서 B에 해당하는 규칙. -/
  reference : L.RuleId
  scope : Case → Bool
  /-- 우선 조항이 적힌 곳. -/
  cite : String
  /-- 우선 조항의 원문. -/
  words : String
  /-- 문구를 두 규칙과 이 범위에 적용한 근거. -/
  note : String

namespace PriorityClause

variable {Case Out Meaning : Type} {L : Law Case Out Meaning} (clause : PriorityClause L)

def winner : L.RuleId :=
  match clause.form with
  | .notwithstanding => clause.rule
  | .subjectTo => clause.reference

def loser : L.RuleId :=
  match clause.form with
  | .notwithstanding => clause.reference
  | .subjectTo => clause.rule

end PriorityClause

inductive Canon where
  | express
  | lexSpecialis
  | lexPosterior
  deriving DecidableEq, Repr

/-- 원문에서 읽은 우선 조항과 각 해석 원칙의 적용 근거. 날짜는 해당 사례에서 적용할 판본의 날짜다. -/
structure Precedence {Case Out Meaning : Type} (L : Law Case Out Meaning) where
  clauses : List (PriorityClause L) := []
  /-- 이 사례에서 첫 규칙이 둘째 규칙보다 특별법으로 우선할 수 있는지 제한한다. -/
  specialisAllowed : Case → L.RuleId → L.RuleId → Prop := fun _ _ _ => True
  /-- 이 사례에서 두 판본에 신법 우선 원칙을 적용할 수 있다는 독해. -/
  comparable : Case → L.RuleId → L.RuleId → Prop := fun _ _ _ => False
  applicableDate : Case → L.RuleId → Option Nat := fun _ _ => none

namespace Precedence

variable {Case Out Meaning : Type} {L : Law Case Out Meaning} (P : Precedence L)

/-- 두 판본을 비교할 수 있다는 독해를 전제로, 날짜가 더 늦은 규칙이 앞선다. -/
def Later (c : Case) (later earlier : L.RuleId) : Prop :=
  P.comparable c later earlier ∧
    ∃ first last, P.applicableDate c earlier = some first ∧
      P.applicableDate c later = some last ∧ first < last

theorem not_later_of_equal_dates {c : Case} {i j : L.RuleId}
    (same : P.applicableDate c i = P.applicableDate c j) : ¬ P.Later c i j := by
  rintro ⟨_, first, last, hFirst, hLast, hOrder⟩
  rw [same, hFirst] at hLast
  cases hLast
  exact Nat.lt_irrefl _ hOrder

/-- 두 규칙이 적용되고 우선 조항의 조건이 맞는 사례에서 명시 우선이 작동한다. -/
def Express (c : Case) (winner loser : L.RuleId) : Prop :=
  L.Applies c winner ∧ L.Applies c loser ∧
    ∃ clause ∈ P.clauses, clause.scope c = true ∧ clause.winner = winner ∧ clause.loser = loser

/-- 해석 원칙으로 우선순위를 정하려면 결과가 충돌하고 두 규칙을 잇는 명시 관계가 없어야 한다. -/
def Prefers (canon : Canon) (c : Case) (winner loser : L.RuleId) : Prop :=
  P.Express c winner loser ∨
    (L.Applies c winner ∧ L.Applies c loser ∧
      (L.clash ((L.rule winner).outcome c) ((L.rule loser).outcome c) = true ∨
        L.clash ((L.rule loser).outcome c) ((L.rule winner).outcome c) = true) ∧
      ¬ (Relation.TransGen (P.Express c) winner loser ∨
        Relation.TransGen (P.Express c) loser winner) ∧
      match canon with
      | .express => False
      | .lexSpecialis => P.specialisAllowed c winner loser ∧ L.MoreSpecific winner loser
      | .lexPosterior => P.Later c winner loser)

theorem prefers_of_express {canon : Canon} {c : Case} {i j : L.RuleId}
    (h : P.Express c i j) : P.Prefers canon c i j := Or.inl h

theorem express_of_opposed_preference {canon : Canon} {c : Case} {i j : L.RuleId}
    (chain : Relation.TransGen (P.Express c) j i) (preference : P.Prefers canon c i j) :
    P.Express c i j := by
  rcases preference with h | ⟨_, _, _, neither, _⟩
  · exact h
  · exact (neither (Or.inr chain)).elim

private theorem applies_of_prefers {canon : Canon} {c : Case} {i j : L.RuleId}
    (h : P.Prefers canon c i j) : L.Applies c i := by
  rcases h with express | inferred
  · exact express.1
  · exact inferred.1

/-- 우선하는 규칙을 거슬러 올라가는 연쇄가 끝나는 경우에만 이 사례의 읽기를 인정한다. -/
def AdmissibleAt (canon : Canon) (c : Case) : Prop := WellFounded (P.Prefers canon c)

theorem admissibleAt_of_rank {canon : Canon} {c : Case} (rank : L.RuleId → Nat)
    (decreases : ∀ i j, P.Prefers canon c i j → rank i < rank j) : P.AdmissibleAt canon c :=
  Subrelation.wf (fun {i j} h => decreases i j h) (InvImage.wf rank Nat.lt_wfRel.wf)

theorem admissibleAt_no_cycle {canon : Canon} {c : Case} (h : P.AdmissibleAt canon c)
    (i : L.RuleId) : ¬ Relation.TransGen (P.Prefers canon c) i i :=
  (WellFounded.transGen h).induction
    (C := fun j => ¬ Relation.TransGen (P.Prefers canon c) j j) i
    (fun j ih loop => ih j loop loop)

theorem not_admissibleAt_of_opposed_express {canon : Canon} {c : Case} {i j : L.RuleId}
    (forward : P.Express c i j) (backward : P.Express c j i) : ¬ P.AdmissibleAt canon c :=
  fun admissible => P.admissibleAt_no_cycle admissible i
    (.tail (.single (P.prefers_of_express forward)) (P.prefers_of_express backward))

/-- 적용되는 규칙 중 이 사례의 우선 관계에서 다른 규칙에 밀리지 않는 규칙. -/
def Survives (canon : Canon) (c : Case) (i : L.RuleId) : Prop :=
  L.Applies c i ∧ ∀ j, ¬ P.Prefers canon c j i

/-- 적용되는 각 규칙은 직접 남거나, 우선 관계를 따라가면 남는 규칙에 닿는다. -/
theorem surviving_above {canon : Canon} {c : Case} {i : L.RuleId}
    (h : P.AdmissibleAt canon c) (applies : L.Applies c i) :
    ∃ j, P.Survives canon c j ∧ (j = i ∨ Relation.TransGen (P.Prefers canon c) j i) := by
  classical
  refine (WellFounded.induction h
    (C := fun k => L.Applies c k → ∃ j, P.Survives canon c j ∧
      (j = k ∨ Relation.TransGen (P.Prefers canon c) j k)) i ?_) applies
  intro k ih hk
  by_cases defeated : ∃ j, P.Prefers canon c j k
  · obtain ⟨j, hj⟩ := defeated
    obtain ⟨top, survives, above⟩ := ih j hj (P.applies_of_prefers hj)
    rcases above with rfl | chain
    · exact ⟨_, survives, Or.inr (.single hj)⟩
    · exact ⟨top, survives, Or.inr (.tail chain hj)⟩
  · exact ⟨k, ⟨hk, fun j hj => defeated ⟨j, hj⟩⟩, Or.inl rfl⟩

structure ResolvedAt (canon : Canon) (c : Case) : Prop where
  admissible : P.AdmissibleAt canon c
  covered : ∃ i, P.Survives canon c i
  consistent : ∀ i j, P.Survives canon c i → P.Survives canon c j →
    L.clash ((L.rule i).outcome c) ((L.rule j).outcome c) = false

/-!
규칙의 우선 관계는 이미 적용되는 규칙들에 작용한다. 원래 적용 규칙이 없는 사례나
한 번도 적용되지 않는 규칙은 그대로이며, 용어의 정의 조건도 이 관계의 범위 밖이다.
-/

/-- 원래 결함이 있고, 이 사례에서 남는 규칙들이 해당 건전성 조건을 만족한다. -/
def Cures (canon : Canon) (fault : Fault L) : Prop :=
  fault.Holds ∧
    match fault with
    | .contradiction c _ _ => P.ResolvedAt canon c
    | .unmeetableDuty c _ => P.ResolvedAt canon c ∧
        ∀ i, P.Survives canon c i → L.feasible c ((L.rule i).outcome c) = true
    | .inverted c _ => P.ResolvedAt canon c ∧
        ∀ i, P.Survives canon c i → L.purpose c ((L.rule i).outcome c) = true
    | .gap _ | .deadRule _ | .circular _ | .conflictingDefinition _ _ _ => False

theorem cured_clash_cannot_survive {canon : Canon} {c : Case} {i j : L.RuleId}
    (cure : P.Cures canon (.contradiction c i j)) :
    ¬ (P.Survives canon c i ∧ P.Survives canon c j) := by
  intro both
  have agrees := cure.2.consistent i j both.1 both.2
  have clashes := cure.1.2.2
  rw [clashes] at agrees
  contradiction

end Precedence

/-- 위에서 모델링한 우선 적용 원칙을 기준으로 한 개별 결함의 구분. -/
inductive ResolutionGrade where
  | drafting
  | genuine
  deriving DecidableEq, Repr

namespace Precedence

variable {Case Out Meaning : Type} {L : Law Case Out Meaning} (P : Precedence L)

noncomputable def grade (fault : { f : Fault L // f.Holds }) : ResolutionGrade := by
  classical
  exact if ∃ canon, P.Cures canon fault.1 then .drafting else .genuine

theorem drafting_iff (fault : { f : Fault L // f.Holds }) :
    P.grade fault = .drafting ↔ ∃ canon, P.Cures canon fault.1 := by
  classical
  by_cases found : ∃ canon, P.Cures canon fault.1 <;> simp [grade, found]

theorem genuine_iff (fault : { f : Fault L // f.Holds }) :
    P.grade fault = .genuine ↔ ∀ canon, ¬ P.Cures canon fault.1 := by
  classical
  rw [← not_exists]
  by_cases found : ∃ canon, P.Cures canon fault.1 <;> simp [grade, found]

end Precedence

end KrLaw.Sound
