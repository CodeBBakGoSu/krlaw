import KrLaw.Sound.Resolution

namespace KrLaw.Sound.Faults.FD1e1259957ea70d84

/-!
수산과학기술진흥을 위한 시험연구 등에 관한 법률 (법령ID 011360) 제2조제1항제5호가목.
가목은 “교육훈련사업에 종사하는 자에 대한 교육훈련 사업”을 교육훈련사업에 넣는다. 시험연구사업(제3호)ㆍ
기술보급사업(제4호)과 나목ㆍ다목ㆍ라목의 사업은 따로 정해지므로, 그 종사자를 교육하는 사업은 정해진다.
남는 것은 가목만으로 서로(또는 스스로)를 받치는 사업이다. 국가 등이 하는 사업으로서 자기 종사자만
교육하는 사업은 ‘교육훈련사업이다’와 ‘아니다’가 모두 정의를 만족한다.
그런 사업이 실제로 있는지는 확인하지 못했고, 재귀 정의를 가장 작은 고정점(기초 사업에서 쌓아 올린 것)으로
읽으면 이 사례는 교육훈련사업이 아니게 정해진다. 이 증명은 문언이 그 독해를 고르지 않는다는 것만 보인다.
-/

/-- 국가 또는 지방자치단체가 수산과학기술의 진흥을 위하여 하는 교육 사업 하나. -/
structure Case where
  /-- 시험연구사업 또는 기술보급사업 종사자를 교육한다. -/
  trainsResearchOrExtensionStaff : Bool
  /-- 나목ㆍ다목ㆍ라목의 교육훈련 사업 종사자를 교육한다. -/
  trainsOtherTrainingStaff : Bool
  /-- 이 사업 자신의 종사자를 교육한다. -/
  trainsOwnStaff : Bool
  /-- 나목ㆍ다목ㆍ라목의 사업에 직접 해당한다. -/
  listedOtherwise : Bool
  deriving DecidableEq, Repr

/-- 뜻의 배정: 그 사업이 교육훈련사업인지. -/
def d5 : Definition Case Bool where
  cite := "수산과학기술진흥을 위한 시험연구 등에 관한 법률 제2조제1항제5호"
  words := "가. 시험연구사업ㆍ기술보급사업 및 교육훈련사업에 종사하는 자에 대한 교육훈련 사업"
  accepts c m := m == (c.listedOtherwise || c.trainsResearchOrExtensionStaff ||
    c.trainsOtherTrainingStaff || (c.trainsOwnStaff && m))

/-- 이 결함은 정의 하나의 자기 참조이므로 규칙은 두지 않는다. -/
def law : Law Case Unit Bool where
  rules := []
  clash _ _ := false
  domain _ := true
  definitions := [d5]

/-- 자기 종사자만 교육하는 사업. -/
def witness : Case := ⟨false, false, true, false⟩

def fault : Fault law := .circular witness

theorem satisfiesYes : law.Satisfies witness true := by
  intro i; unfold Law.Accepts Law.definition; revert i; decide +kernel

theorem satisfiesNo : law.Satisfies witness false := by
  intro i; unfold Law.Accepts Law.definition; revert i; decide +kernel

theorem witnessed : fault.Holds := .inr ⟨_, _, satisfiesYes, satisfiesNo, by decide⟩

theorem broken : ¬ law.Determined := fun determined =>
  absurd (determined witness _ _ satisfiesYes satisfiesNo) (by decide)

theorem unsound : ¬ law.Sound := fault.unsound witnessed

/-- 기초 사업에 닿는 사업은 정의로 정해진다: 이 경우 뜻은 하나뿐이다. -/
theorem grounded (c : Case) (m : Bool)
    (base : (c.listedOtherwise || c.trainsResearchOrExtensionStaff || c.trainsOtherTrainingStaff) = true)
    (h : law.Satisfies c m) : m = true := by
  have e : (m == (c.listedOtherwise || c.trainsResearchOrExtensionStaff ||
      c.trainsOtherTrainingStaff || (c.trainsOwnStaff && m))) = true := h ⟨0, by decide⟩
  rw [base, Bool.true_or] at e
  exact beq_iff_eq.mp e

end KrLaw.Sound.Faults.FD1e1259957ea70d84
