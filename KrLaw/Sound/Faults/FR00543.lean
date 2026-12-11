import KrLaw.Sound.Search

namespace KrLaw.Sound.Faults.FR00543

/-!
공직선거법 (법령ID 001725) 제181조제2항·제10항. 게시 결과는 투표참관에 관한
제161조제8항을 가리키므로 검토표와 원문에서 개표참관 조항을 확인했다.
-/

/-- 선거관리위원회가 교대를 선택하면 `true`다. 제181조제2항은
“무소속후보자는 3인을 선정하여”라고 정한다. 다른 후보자나 정당의 참관인도 있고,
무소속후보자의 참관인에 추가 인원이 배정되지 않은 경우를 본다. -/
abbrev Case := Bool

def equalRotationPossible (observerCount : Nat) : Bool :=
  decide (observerCount % 2 = 0)

theorem equalRotationPossible_iff (observerCount : Nat) :
    equalRotationPossible observerCount = true ↔
      ∃ groupSize : Nat, 2 * groupSize = observerCount := by
  constructor
  · intro h
    have even : observerCount % 2 = 0 := of_decide_eq_true h
    exact ⟨observerCount / 2, by omega⟩
  · rintro ⟨groupSize, rfl⟩
    exact decide_eq_true (by omega)

/-- “원활한 개표관리를 위하여 필요한 경우에는 개표참관인을 교대하여 참관하게 할 수 있다. 이 경우 정당ㆍ후보자별로 참관인수의 2분의 1씩 교대하여 참관하게 하여야 한다.” -/
def r1 : Rule Case Norm where
  cite := "공직선거법 제181조제10항"
  words := "원활한 개표관리를 위하여 필요한 경우에는 개표참관인을 교대하여 참관하게 할 수 있다. 이 경우 정당ㆍ후보자별로 참관인수의 2분의 1씩 교대하여 참관하게 하여야 한다."
  condition := id
  outcome := fun _ => .must

def law : Law Case Norm Unit where
  rules := [r1]
  clash := Norm.clash
  domain := id
  feasible := fun _ outcome =>
    match outcome with
    | .must => equalRotationPossible 3
    | _ => true

def rotationDuty : law.RuleId := ⟨0, by decide +kernel⟩

private theorem applies : law.Applies true rotationDuty := rfl

def fault : Fault law := .unmeetableDuty true rotationDuty

theorem witnessed : fault.Holds := by
  exact ⟨applies, by decide +kernel⟩

theorem broken : ¬ law.Meetable := by
  intro meetable
  have h := meetable true rotationDuty applies
  change false = true at h
  cases h

theorem unsound : ¬ law.Sound := fault.unsound witnessed

theorem found : fault ∈ law.find Enumeration.bool Enumeration.unit := by decide +kernel

end KrLaw.Sound.Faults.FR00543
