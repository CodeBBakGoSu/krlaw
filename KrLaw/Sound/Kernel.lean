/-!
# 법의 건전성

사례에 적용되는 규칙과 그 효과를 적고, 그중 무엇이 함께 성립할 수 없는지 정한다.
정의는 용어 전체에 뜻을 부여한 값이 만족해야 하는 조건으로 적는다.
-/

namespace KrLaw.Sound

/-- 같은 주체의 같은 행위에 관한 의무, 금지, 허용, 면제. -/
inductive Norm where
  | must
  | mustNot
  | may
  | need
  deriving DecidableEq, Repr

/-- `need`는 하지 않아도 된다는 뜻이다. -/
def Norm.clash : Norm → Norm → Bool
  | .must, .mustNot | .mustNot, .must => true
  | .must, .need | .need, .must => true
  | .mustNot, .may | .may, .mustNot => true
  | _, _ => false

theorem Norm.clash_comm (a b : Norm) : a.clash b = b.clash a := by
  cases a <;> cases b <;> rfl

@[simp] theorem Norm.clash_self (a : Norm) : a.clash a = false := by cases a <;> rfl

/-- 한 조항에서 읽어 낸 조건과 결과. `words`에는 원문을 그대로 적는다. -/
structure Rule (Case Out : Type) where
  cite : String
  words : String
  condition : Case → Bool
  outcome : Case → Out

/-- 정의 한 개가 사례와 뜻의 배정을 받아 그 배정을 받아들일지 정한다. -/
structure Definition (Case Meaning : Type) where
  cite : String
  words : String
  accepts : Case → Meaning → Bool

structure Law (Case Out Meaning : Type) where
  rules : List (Rule Case Out)
  clash : Out → Out → Bool
  /-- 결과를 내려야 하는 사례의 범위. -/
  domain : Case → Bool
  /-- 적용되는 규칙의 결과를 그 사례에서 실현할 수 있는지 나타낸다. -/
  feasible : Case → Out → Bool := fun _ _ => true
  definitions : List (Definition Case Meaning) := []
  /-- 목적 조항 등 원문에 명시된 기준이 그 결과를 허용하는지 나타낸다. -/
  purpose : Case → Out → Bool := fun _ _ => true

namespace Law

variable {Case Out Meaning : Type} (L : Law Case Out Meaning)

abbrev RuleId := Fin L.rules.length
abbrev DefinitionId := Fin L.definitions.length

def rule (i : L.RuleId) : Rule Case Out := L.rules[i]
def definition (i : L.DefinitionId) : Definition Case Meaning := L.definitions[i]

def Applies (c : Case) (i : L.RuleId) : Prop := (L.rule i).condition c = true

def Accepts (c : Case) (i : L.DefinitionId) (m : Meaning) : Prop :=
  (L.definition i).accepts c m = true

def Satisfies (c : Case) (m : Meaning) : Prop := ∀ i, L.Accepts c i m

/-- 두 정의를 각각 만족하는 뜻은 있지만 함께 만족하는 뜻은 없다. -/
def DefinitionConflict (c : Case) (i j : L.DefinitionId) : Prop :=
  (∃ m, L.Accepts c i m) ∧ (∃ m, L.Accepts c j m) ∧
    ¬ (∃ m, L.Accepts c i m ∧ L.Accepts c j m)

/-- 한 사례에 함께 적용되는 두 규칙의 결과가 충돌하지 않는다. -/
def Consistent : Prop :=
  ∀ c i j, L.Applies c i → L.Applies c j →
    L.clash ((L.rule i).outcome c) ((L.rule j).outcome c) = false

/-- 결과를 내야 하는 사례에는 적용되는 규칙이 있다. -/
def Complete : Prop := ∀ c, L.domain c = true → ∃ i, L.Applies c i

/-- 각 규칙에는 적용되는 사례가 있다. -/
def Live : Prop := ∀ i, ∃ c, L.Applies c i

/-- 규칙이 적용되는 각각의 사례에서 그 결과를 실현할 수 있다. -/
def Meetable : Prop := ∀ c i, L.Applies c i → L.feasible c ((L.rule i).outcome c) = true

/-- 사례마다 모든 정의를 함께 만족하는 뜻의 배정이 있다. -/
def Defined : Prop := ∀ c, ∃ m, L.Satisfies c m

/-- 모든 정의를 만족하는 뜻의 배정끼리는 일치한다. -/
def Determined : Prop := ∀ c m n, L.Satisfies c m → L.Satisfies c n → m = n

/-- 적용되는 규칙의 결과는 원문에 명시된 목적에 맞는다. -/
def Faithful : Prop := ∀ c i, L.Applies c i → L.purpose c ((L.rule i).outcome c) = true

structure Sound : Prop where
  consistent : L.Consistent
  complete : L.Complete
  live : L.Live
  meetable : L.Meetable
  defined : L.Defined
  determined : L.Determined
  faithful : L.Faithful

end Law

/-- 확인할 오류의 종류와 위치. `Fault.Holds`로 실제 오류임을 증명한다. -/
inductive Fault {Case Out Meaning : Type} (L : Law Case Out Meaning) where
  | contradiction (c : Case) (first second : L.RuleId)
  | gap (c : Case)
  | deadRule (rule : L.RuleId)
  | unmeetableDuty (c : Case) (rule : L.RuleId)
  | circular (c : Case)
  | conflictingDefinition (c : Case) (first second : L.DefinitionId)
  | inverted (c : Case) (rule : L.RuleId)
  deriving DecidableEq, Repr

namespace Fault

variable {Case Out Meaning : Type} {L : Law Case Out Meaning}

def Holds : Fault L → Prop
  | .contradiction c i j => L.Applies c i ∧ L.Applies c j ∧
      L.clash ((L.rule i).outcome c) ((L.rule j).outcome c) = true
  | .gap c => L.domain c = true ∧ ∀ i, ¬ L.Applies c i
  | .deadRule i => ∀ c, ¬ L.Applies c i
  | .unmeetableDuty c i => L.Applies c i ∧ L.feasible c ((L.rule i).outcome c) = false
  | .circular c => (¬ ∃ m, L.Satisfies c m) ∨
      ∃ m n, L.Satisfies c m ∧ L.Satisfies c n ∧ m ≠ n
  | .conflictingDefinition c i j => L.DefinitionConflict c i j
  | .inverted c i => L.Applies c i ∧ L.purpose c ((L.rule i).outcome c) = false

theorem unsound (f : Fault L) (h : f.Holds) : ¬ L.Sound := by
  intro sound
  cases f with
  | contradiction c i j =>
    obtain ⟨hi, hj, clash⟩ := h
    have ok := sound.consistent c i j hi hj
    rw [clash] at ok
    contradiction
  | gap c =>
    obtain ⟨inside, noneApplies⟩ := h
    obtain ⟨i, applies⟩ := sound.complete c inside
    exact noneApplies i applies
  | deadRule i =>
    obtain ⟨c, applies⟩ := sound.live i
    exact h c applies
  | unmeetableDuty c i =>
    obtain ⟨applies, impossible⟩ := h
    have ok := sound.meetable c i applies
    rw [impossible] at ok
    contradiction
  | circular c =>
    rcases h with none | ⟨m, n, hm, hn, different⟩
    · exact none (sound.defined c)
    · exact different (sound.determined c m n hm hn)
  | conflictingDefinition c i j =>
    obtain ⟨m, hm⟩ := sound.defined c
    exact h.2.2 ⟨m, hm i, hm j⟩
  | inverted c i =>
    obtain ⟨applies, againstPurpose⟩ := h
    have ok := sound.faithful c i applies
    rw [againstPurpose] at ok
    contradiction

end Fault

theorem sound_iff_no_fault {Case Out Meaning : Type} (L : Law Case Out Meaning) :
    L.Sound ↔ ∀ f : Fault L, ¬ f.Holds := by
  constructor
  · exact fun sound f bad => f.unsound bad sound
  · intro noFault
    refine ⟨?_, ?_, ?_, ?_, ?_, ?_, ?_⟩
    · intro c i j hi hj
      simp only [← Bool.not_eq_true]
      exact fun clash => noFault (.contradiction c i j) ⟨hi, hj, clash⟩
    · intro c inside
      apply Classical.byContradiction
      exact fun noneApplies => noFault (.gap c) ⟨inside, fun i hi => noneApplies ⟨i, hi⟩⟩
    · intro i
      apply Classical.byContradiction
      exact fun neverApplies => noFault (.deadRule i) fun c hc => neverApplies ⟨c, hc⟩
    · intro c i applies
      simp only [← Bool.not_eq_false]
      exact fun impossible => noFault (.unmeetableDuty c i) ⟨applies, impossible⟩
    · intro c
      exact Classical.byContradiction fun none => noFault (.circular c) (.inl none)
    · intro c m n hm hn
      exact Classical.byContradiction fun different => noFault (.circular c) (.inr ⟨m, n, hm, hn, different⟩)
    · intro c i applies
      simp only [← Bool.not_eq_false]
      exact fun againstPurpose => noFault (.inverted c i) ⟨applies, againstPurpose⟩

end KrLaw.Sound
