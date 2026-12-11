import KrLaw.Sound.Grid
import KrLaw.Sound.Resolution

namespace KrLaw.Sound.Faults.FR00525

/-!
공직선거법 (법령ID 001725) 제56조제1항ㆍ제4항.
기탁금은 등록한 장애인이거나 29세 이하이면 각 호 금액의 100분의 50이고, 30세 이상 39세 이하이면
100분의 70이다. 30대의 등록 장애인은 두 괄호에 모두 들어 기탁금이 두 값이 된다. 제4항은
“감액비율은 중복하여 적용하지 아니한다”고만 하고 어느 비율을 쓸지는 정하지 않는다.
-/

/-- `0`: 선거일 현재 나이(세). `1`: 「장애인복지법」 제32조에 따라 등록한 장애인이면 1 이상. -/
abbrev Case := Measures 2

/-- 장애인이거나 29세 이하. -/
private def appliesHalf : Condition 2 := .either (.atLeast 1 1) (.under 0 30)
/-- 30세 이상 39세 이하. -/
private def appliesSeventy : Condition 2 := .both (.atLeast 0 30) (.atMost 0 39)

/-- 결과는 각 호 기탁금에 곱하는 백분율이다. -/
def r1 : Rule Case Nat where
  cite := "공직선거법 제56조제1항 각 호 외의 부분 괄호"
  words := "후보자등록을 신청하는 사람이 「장애인복지법」 제32조에 따라 등록한 장애인이거나 선거일 현재 29세 이하인 경우에는 다음 각 호에 따른 기탁금의 100분의 50에 해당하는 금액을 말하고"
  condition := appliesHalf.eval
  outcome := fun _ => 50

def r2 : Rule Case Nat where
  cite := "공직선거법 제56조제1항 각 호 외의 부분 괄호"
  words := "30세 이상 39세 이하인 경우에는 다음 각 호에 따른 기탁금의 100분의 70에 해당하는 금액을 말한다"
  condition := appliesSeventy.eval
  outcome := fun _ => 70

/-- 기탁금은 하나의 금액이어야 하므로 비율이 다르면 충돌이다. -/
def law : Law Case Nat Unit where
  rules := [r1, r2]
  clash a b := decide (a ≠ b)
  domain := fun _ => true

def halfRule : law.RuleId := ⟨0, by decide +kernel⟩
def seventyRule : law.RuleId := ⟨1, by decide +kernel⟩

/-- 35세의 등록 장애인. 지역구국회의원선거라면 750만원과 1,050만원이 된다. -/
def witness : Case := fun i => if i.val = 0 then 35 else 1

def fault : Fault law := .contradiction witness halfRule seventyRule

theorem witnessed : fault.Holds := by
  unfold fault Fault.Holds Law.Applies
  decide +kernel

theorem broken : ¬ law.Consistent := by
  intro consistent
  have noClash := consistent witness halfRule seventyRule witnessed.1 witnessed.2.1
  rw [witnessed.2.2] at noClash
  contradiction

theorem unsound : ¬ law.Sound := fault.unsound witnessed

private theorem indexCases (i : law.RuleId) : i = halfRule ∨ i = seventyRule := by
  have bound : i.val < 2 := i.isLt
  have cases : i.val = halfRule.val ∨ i.val = seventyRule.val := by
    change i.val = 0 ∨ i.val = 1
    omega
  exact cases.imp Fin.ext Fin.ext

/-- 나이는 30과 40에서, 장애인 등록은 1에서 조건이 바뀐다. -/
def thresholds : Thresholds 2 := fun i => if i.val = 0 then [30, 40] else [1]

theorem stable (c : Case) : law.Agrees (thresholds.representative c) c := by
  refine ⟨rfl, ?_, ?_, fun _ => rfl, fun i _ => i.elim0, fun _ => rfl⟩
  rotate_left
  · intro i j
    rcases indexCases i with rfl | rfl <;> rcases indexCases j with rfl | rfl <;> rfl
  intro i
  rcases indexCases i with rfl | rfl
  · exact appliesHalf.eval_representative thresholds c
      (by simp [appliesHalf, Condition.cuts, thresholds])
  · exact appliesSeventy.eval_representative thresholds c
      (by simp [appliesSeventy, Condition.atMost, Condition.cuts, thresholds])

/-- 격자 탐색은 30세의 등록 장애인에서 두 비율의 충돌을 찾는다. -/
theorem foundGrid : (law.findGrid thresholds stable Enumeration.unit).any (fun
    | .contradiction c i j => c 0 == 30 && c 1 == 1 && i.val == 0 && j.val == 1
    | _ => false) = true := by decide +kernel

/-- 제4항은 중복 적용을 막을 뿐 두 비율 사이의 순서를 정하지 않고, 두 괄호는 같은 문장에 있다.
장애인 요건과 나이 요건은 서로를 포함하지 않으므로 특별법 우선도 없다. -/
def precedence : Precedence law := {}

private theorem noSpecificity (i j : law.RuleId) : ¬ law.MoreSpecific i j := by
  rcases indexCases i with rfl | rfl <;> rcases indexCases j with rfl | rfl
  · exact law.not_moreSpecific_of_same_coverage fun _ => Iff.rfl
  · intro narrower
    have impossible := narrower.1 (fun _ => 1) rfl
    change false = true at impossible
    cases impossible
  · intro narrower
    have impossible := narrower.1 (fun i => if i.val = 0 then 35 else 0) rfl
    change false = true at impossible
    cases impossible
  · exact law.not_moreSpecific_of_same_coverage fun _ => Iff.rfl

private theorem noPreference (canon : Canon) (i j : law.RuleId) :
    ¬ precedence.Prefers canon witness i j := by
  rintro (⟨_, _, _, clauseMem, _⟩ | ⟨_, _, _, _, order⟩)
  · exact List.not_mem_nil clauseMem
  · cases canon with
    | express => exact order
    | lexSpecialis => exact noSpecificity i j order.2
    | lexPosterior => exact order.1

theorem genuine : precedence.grade ⟨fault, witnessed⟩ = .genuine := by
  apply (precedence.genuine_iff ⟨fault, witnessed⟩).2
  intro canon cure
  exact precedence.cured_clash_cannot_survive cure
    ⟨⟨witnessed.1, fun i => noPreference canon i halfRule⟩,
      ⟨witnessed.2.1, fun i => noPreference canon i seventyRule⟩⟩

end KrLaw.Sound.Faults.FR00525
