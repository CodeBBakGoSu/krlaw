import KrLaw.Sound.Kernel

/-!
# 적용 규칙이 없을 때의 기본값

사인의 행위에 금지 규정이 없는 경우의 허용과, 법률유보에 따른 권한이나 허가의
열거에 포함되지 않은 경우의 금지를 각각 모델링한다. 기본값은 해당 법의 적용
범위에서 명시적으로 적용되는 규칙이 없을 때 작동한다.
-/

namespace KrLaw.Sound

/-- 적용 규칙이 없는 경우에 채택한 모델의 기본값. -/
inductive Closure where
  | openDefault
  | closedDefault
  deriving DecidableEq, Repr

def Closure.outcome : Closure → Norm
  | .openDefault => .may
  | .closedDefault => .mustNot

namespace Law

variable {Case Meaning : Type} (L : Law Case Norm Meaning)

private def appendRules (rules : List (Rule Case Norm)) : Law Case Norm Meaning :=
  { L with rules := L.rules ++ rules }

private def retainedId (rules : List (Rule Case Norm)) (i : L.RuleId) :
    (L.appendRules rules).RuleId :=
  Fin.cast List.length_append.symm (Fin.castAdd rules.length i)

private def appendedId (rules : List (Rule Case Norm)) (i : Fin rules.length) :
    (L.appendRules rules).RuleId :=
  Fin.cast List.length_append.symm (Fin.natAdd L.rules.length i)

private theorem rule_retainedId (rules : List (Rule Case Norm)) (i : L.RuleId) :
    (L.appendRules rules).rule (L.retainedId rules i) = L.rule i :=
  List.getElem_append_left i.isLt

private theorem rule_appendedId (rules : List (Rule Case Norm)) (i : Fin rules.length) :
    (L.appendRules rules).rule (L.appendedId rules i) = rules[i] := by
  change (L.rules ++ rules)[L.rules.length + i.val] = rules[i]
  rw [List.getElem_append_right (Nat.le_add_right _ _)]
  simp

/-- 원문을 인용하지 않는 보충 규칙을 모델의 적용 범위 안에 둔다. -/
def residual (mode : Closure) : Rule Case Norm where
  cite := "기본 규칙"
  words := ""
  condition c := L.domain c && !(L.rules.any (·.condition c))
  outcome _ := mode.outcome

/-- 원래 규칙 뒤에 보충 규칙 한 개를 붙인다. -/
def close (mode : Closure) : Law Case Norm Meaning := L.appendRules [L.residual mode]

def closeRuleId (mode : Closure) (i : L.RuleId) : (L.close mode).RuleId :=
  L.retainedId [L.residual mode] i

def residualId (mode : Closure) : (L.close mode).RuleId :=
  L.appendedId [L.residual mode] 0

theorem rule_closeRuleId (mode : Closure) (i : L.RuleId) :
    (L.close mode).rule (L.closeRuleId mode i) = L.rule i :=
  L.rule_retainedId _ _

theorem rule_residualId (mode : Closure) :
    (L.close mode).rule (L.residualId mode) = L.residual mode :=
  L.rule_appendedId [L.residual mode] 0

/-- 보충 규칙은 원래 법의 적용 범위 안에 남은 빈틈에서 작동한다. -/
theorem residual_applies_iff (mode : Closure) (c : Case) :
    (L.close mode).Applies c (L.residualId mode) ↔
      L.domain c = true ∧ ∀ i, ¬ L.Applies c i := by
  rw [Applies, L.rule_residualId]
  simp only [residual, Bool.and_eq_true, Bool.not_eq_true', List.any_eq_false]
  apply and_congr_right
  intro _
  constructor
  · intro none i
    exact none (L.rule i) (List.getElem_mem i.isLt)
  · intro none r hr
    obtain ⟨i, hi, rfl⟩ := List.mem_iff_getElem.mp hr
    exact none ⟨i, hi⟩

/-- 어느 기본값을 택해도 적용 범위 안의 모든 사례에 결과가 있다. -/
theorem close_complete (mode : Closure) : (L.close mode).Complete := by
  intro c inScope
  change L.domain c = true at inScope
  cases covered : L.rules.any (·.condition c) with
  | false =>
    refine ⟨L.residualId mode, ?_⟩
    rw [Applies, L.rule_residualId]
    simp [residual, inScope, covered]
  | true =>
    obtain ⟨r, hr, applies⟩ := List.any_eq_true.mp covered
    obtain ⟨i, hi, rfl⟩ := List.mem_iff_getElem.mp hr
    refine ⟨L.closeRuleId mode ⟨i, hi⟩, ?_⟩
    rw [Applies, L.rule_closeRuleId]
    exact applies

theorem closedDefault_prohibits (c : Case) (inScope : L.domain c = true)
    (uncovered : ∀ i, ¬ L.Applies c i) :
    (L.close .closedDefault).Applies c (L.residualId .closedDefault) ∧
      ((L.close .closedDefault).rule (L.residualId .closedDefault)).outcome c = .mustNot := by
  refine ⟨(L.residual_applies_iff .closedDefault c).mpr ⟨inScope, uncovered⟩, ?_⟩
  rw [L.rule_residualId]
  rfl

/-- 원문에 명시된 목적이 그 금지를 배척할 때 보충 규칙은 목적을 거스른다. -/
theorem closedDefault_inverted (c : Case) (inScope : L.domain c = true)
    (uncovered : ∀ i, ¬ L.Applies c i) (againstPurpose : L.purpose c .mustNot = false) :
    (Fault.inverted (L := L.close .closedDefault) c (L.residualId .closedDefault)).Holds := by
  obtain ⟨applies, prohibits⟩ := L.closedDefault_prohibits c inScope uncovered
  refine ⟨applies, ?_⟩
  rw [prohibits]
  exact againstPurpose

/-- 허용 목록의 기본 금지를 먼저 정하고, 별도 조항의 의무를 뒤에 붙인다. -/
def closeWithDuties (duties : List (Rule Case Norm)) : Law Case Norm Meaning :=
  (L.close .closedDefault).appendRules duties

theorem closeWithDuties_complete (duties : List (Rule Case Norm)) :
    (L.closeWithDuties duties).Complete := by
  intro c inScope
  obtain ⟨i, applies⟩ := L.close_complete .closedDefault c inScope
  refine ⟨(L.close .closedDefault).retainedId duties i, ?_⟩
  simpa only [Applies, closeWithDuties, rule_retainedId] using applies

/-- 별도 의무와 허용 목록의 보충 규칙이 같은 행위에 적용될 때 검사할 모순. -/
def dutyOutsidePermissionsFault (duties : List (Rule Case Norm)) (c : Case)
    (i : Fin duties.length) : Fault (L.closeWithDuties duties) :=
  let closed := L.close .closedDefault
  .contradiction c (closed.appendedId duties i)
    (closed.retainedId duties (L.residualId .closedDefault))

theorem duty_outside_permissions (duties : List (Rule Case Norm)) (c : Case)
    (i : Fin duties.length) (inScope : L.domain c = true)
    (uncovered : ∀ j, ¬ L.Applies c j) (dutyApplies : duties[i].condition c = true)
    (requires : duties[i].outcome c = .must) (normClash : L.clash = Norm.clash) :
    (L.dutyOutsidePermissionsFault duties c i).Holds := by
  obtain ⟨residualApplies, prohibits⟩ := L.closedDefault_prohibits c inScope uncovered
  simp only [dutyOutsidePermissionsFault, Fault.Holds, Applies, closeWithDuties,
    rule_appendedId, rule_retainedId]
  refine ⟨dutyApplies, residualApplies, ?_⟩
  change L.clash (duties[i].outcome c)
    (((L.close .closedDefault).rule (L.residualId .closedDefault)).outcome c) = true
  rw [requires, prohibits, normClash]
  rfl

end Law

end KrLaw.Sound
