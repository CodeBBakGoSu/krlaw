import KrLaw.Sound.Resolution

namespace KrLaw.Sound.Faults.FD6013ff2563fab9e6

/-!
전자무역 촉진에 관한 법률 (법령ID 000346) 제2조제1호·제4호.
제1호는 “전자무역”을 무역의 일부 또는 전부가 “전자무역문서로 처리되는 거래”로 정하고,
제4호는 “전자무역문서”를 “전자무역에 사용되는” 전자문서로 정한다. 두 정의는 서로를 전제로 하므로,
전자문서로 처리되는 무역 거래 하나를 놓고 ‘전자무역이고 그 문서는 전자무역문서다’와
‘전자무역이 아니고 그 문서도 전자무역문서가 아니다’가 두 정의를 똑같이 만족한다.
대외무역법의 무역과 전자문서법의 전자문서는 바탕 범주만 주고 이 둘을 가르지 못한다.
-/

/-- 거래 하나와 그 거래를 처리하는 데 쓰인 문서. 그 문서는 이 거래에만 쓰였다고 둔다. -/
structure Case where
  /-- 「대외무역법」 제2조제1호에 따른 무역에 해당하는 거래다. -/
  trade : Bool
  /-- 그 처리에 「전자문서 및 전자거래 기본법」 제2조제1호의 전자문서를 사용했다. -/
  electronicDocs : Bool
  deriving DecidableEq, Repr

/-- 뜻의 배정: 이 거래가 전자무역인지, 그 문서가 전자무역문서인지. -/
structure Meaning where
  eTrade : Bool
  eTradeDoc : Bool
  deriving DecidableEq, Repr

def d1 : Definition Case Meaning where
  cite := "전자무역 촉진에 관한 법률 제2조제1호"
  words := "\"전자무역\"이란 「대외무역법」 제2조제1호에 따른 무역의 일부 또는 전부가 전자무역문서로 처리되는 거래를 말한다."
  accepts c m := m.eTrade == (c.trade && m.eTradeDoc)

def d4 : Definition Case Meaning where
  cite := "전자무역 촉진에 관한 법률 제2조제4호"
  words := "\"전자무역문서\"란 전자무역에 사용되는 「전자문서 및 전자거래 기본법」 제2조제1호에 따른 전자문서를 말한다."
  accepts c m := m.eTradeDoc == (c.electronicDocs && m.eTrade)

/-- 이 결함은 정의 두 개 사이의 것이므로 규칙은 두지 않는다. -/
def law : Law Case Unit Meaning where
  rules := []
  clash _ _ := false
  domain _ := true
  definitions := [d1, d4]

/-- 전자문서로 처리되는 무역 거래. -/
def witness : Case := ⟨true, true⟩

def fault : Fault law := .circular witness

/-- 전자무역이고 그 문서는 전자무역문서다. -/
theorem satisfiesYes : law.Satisfies witness ⟨true, true⟩ := by
  intro i; unfold Law.Accepts Law.definition; revert i; decide +kernel

/-- 전자무역이 아니고 그 문서도 전자무역문서가 아니다. -/
theorem satisfiesNo : law.Satisfies witness ⟨false, false⟩ := by
  intro i; unfold Law.Accepts Law.definition; revert i; decide +kernel

theorem witnessed : fault.Holds := .inr ⟨_, _, satisfiesYes, satisfiesNo, by decide⟩

theorem broken : ¬ law.Determined := fun determined =>
  absurd (determined witness _ _ satisfiesYes satisfiesNo) (by decide)

theorem unsound : ¬ law.Sound := fault.unsound witnessed

/-- 정의의 순환은 규칙의 우선 적용으로 풀리지 않는다. -/
def precedence : Precedence law := {}

theorem genuine : precedence.grade ⟨fault, witnessed⟩ = .genuine :=
  (precedence.genuine_iff ⟨fault, witnessed⟩).2 fun _ cure => cure.2

end KrLaw.Sound.Faults.FD6013ff2563fab9e6
