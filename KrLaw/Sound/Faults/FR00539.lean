import KrLaw.Sound.Grid
import KrLaw.Sound.Resolution

namespace KrLaw.Sound.Faults.FR00539

/-!
공직선거법 (법령ID 001725) 제161조제2항ㆍ제3항ㆍ제4항ㆍ제8항.
후보자가 8명에 미달하되 신고 인원이 8명을 넘으면 제4항에 따라 후보자별로 1명씩 먼저 지정하고 나머지를 추첨한다.
후보자마다 2명씩 신고했다면(제2항) 후보자가 5ㆍ6ㆍ7명일 때 나머지 자리는 8 - 후보자수로 후보자수보다 적어,
2 × 후보자수 - 8명의 후보자는 참관인이 1명뿐이다. 투표관리관이 교대를 정하면 제8항 후단은
“정당ㆍ후보자별로 참관인수의 2분의 1씩 교대하여 참관하게 하여야 한다.” 참관인 1명을 반으로 나눌 수는 없다.
-/

/-- `0`: 투표관리관이 교대 참관을 정했으면 1 이상. `1`: 후보자 수. 각 후보자는 2명씩 신고했다. -/
abbrev Case := Measures 2

/-- 교대를 정했고 제4항 후단(후보자 8명 미달, 신고 2 × 후보자수 > 8명)이 적용된다. -/
private def rotationInScope : Condition 2 :=
  .both (.atLeast 0 1) (.both (.atLeast 1 5) (.under 1 8))

/-- 모든 후보자의 참관인 수가 짝수일 때만 반씩 나눌 수 있다. 제4항 후단에서 참관인이 1명인 후보자는
2 × 후보자수 - 8명이므로 후보자가 4명 이하일 때만 그런 후보자가 없다. -/
private def evenSplit : Condition 2 := .under 1 5

def r1 : Rule Case Norm where
  cite := "공직선거법 제161조제8항"
  words := "투표관리관은 원활한 투표관리를 위하여 필요하다고 인정하는 경우에는 투표참관인을 교대로 참관하게 할 수 있다. 이 경우 정당ㆍ후보자별로 참관인수의 2분의 1씩 교대하여 참관하게 하여야 한다."
  condition := rotationInScope.eval
  outcome := fun _ => .must

def law : Law Case Norm Unit where
  rules := [r1]
  clash := Norm.clash
  domain := rotationInScope.eval
  feasible := fun c outcome =>
    match outcome with
    | .must => evenSplit.eval c
    | _ => true

def rotationDuty : law.RuleId := ⟨0, by decide +kernel⟩

/-- 교대를 정했고 후보자 5명, 신고 10명인 투표소. 1명씩 지정한 뒤 3명을 추첨하므로 두 후보자는 1명뿐이다. -/
def witness : Case := fun i => if i.val = 0 then 1 else 5

def fault : Fault law := .unmeetableDuty witness rotationDuty

theorem witnessed : fault.Holds := by
  unfold fault Fault.Holds Law.Applies
  decide +kernel

theorem broken : ¬ law.Meetable := by
  intro meetable
  have ok := meetable witness rotationDuty witnessed.1
  rw [witnessed.2] at ok
  contradiction

theorem unsound : ¬ law.Sound := fault.unsound witnessed

def thresholds : Thresholds 2 := fun i => if i.val = 0 then [1] else [5, 8]

theorem stable (c : Case) : law.Agrees (thresholds.representative c) c := by
  have scope := rotationInScope.eval_representative thresholds c
    (by simp [rotationInScope, Condition.cuts, thresholds])
  have even := evenSplit.eval_representative thresholds c
    (by simp [evenSplit, Condition.cuts, thresholds])
  refine ⟨scope, ?_, ?_, ?_, fun i _ => i.elim0, fun _ => rfl⟩
  · intro i
    match i with
    | ⟨0, _⟩ => exact scope
  · intro i j
    match i, j with
    | ⟨0, _⟩, ⟨0, _⟩ => rfl
  · intro i
    match i with
    | ⟨0, _⟩ => exact even

/-- 격자 탐색은 교대를 정한 후보자 5명의 투표소에서 지킬 수 없는 교대 의무를 찾는다. -/
theorem foundGrid : (law.findGrid thresholds stable Enumeration.unit).any (fun
    | .unmeetableDuty c i => c 0 == 1 && c 1 == 5 && i.val == 0
    | _ => false) = true := by decide +kernel

/-- 규칙이 하나뿐이라 우선 적용으로 의무를 없앨 수 없다. -/
def precedence : Precedence law := {}

theorem genuine : precedence.grade ⟨fault, witnessed⟩ = .genuine := by
  apply (precedence.genuine_iff ⟨fault, witnessed⟩).2
  intro canon cure
  have survives : precedence.Survives canon witness rotationDuty := by
    refine ⟨witnessed.1, fun j h => ?_⟩
    rcases h with ⟨_, _, _, clauseMem, _⟩ | ⟨_, _, clash, _⟩
    · exact List.not_mem_nil clauseMem
    · match j with
      | ⟨0, _⟩ => rcases clash with h | h <;> exact Bool.false_ne_true h
  have ok := cure.2.2 rotationDuty survives
  rw [witnessed.2] at ok
  contradiction

end KrLaw.Sound.Faults.FR00539
