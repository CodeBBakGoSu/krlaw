import KrLaw.Sound.Resolution

namespace KrLaw.Sound.Faults.FD0fdfee097c2263f2

/-!
자본시장과 금융투자업에 관한 법률 (법령ID 010513) 제5조제2항제3호, 제8조의2제1항.
제5조제2항제3호는 “금융투자상품시장에서 거래되는 파생상품”을 장내파생상품으로 넣고,
제8조의2제1항은 “증권 또는 장내파생상품의 매매를 하는 시장”을 금융투자상품시장으로 정한다.
증권은 거래하지 않고, 거래소의 파생상품시장(제1호)도 해외 파생상품시장(제2호)도 아닌 시장에서
운영자가 정한 기준과 방법에 따라 파생상품이 거래되면, 그 시장이 금융투자상품시장인지와
그 파생상품이 장내파생상품인지가 서로만을 전제로 한다. ‘금융투자상품시장이고 장내파생상품이다’와
‘금융투자상품시장이 아니고 장외파생상품이다’가 두 정의를 똑같이 만족한다.
허가받은 거래소의 시장은 제373조의2의 허가(시장개설 단위)로 따로 정해지지만, 허가 없는 시장이
제373조가 금지하는 금융투자상품시장인지는 이 두 정의로 정해지지 않는다.
-/

/-- 파생상품이 거래되는 한 시장. -/
structure Case where
  /-- 그 시장에서 증권도 매매된다. -/
  securities : Bool
  /-- 제8조의2제4항제2호에 따라 거래소가 개설한 파생상품시장이다(제5조제2항제1호). -/
  exchangeDerivativesMarket : Bool
  /-- 제5조제2항제2호의 해외 파생상품시장이다. -/
  overseas : Bool
  /-- 시장을 운영하는 자가 정한 기준과 방법에 따라 파생상품이 거래된다. -/
  operatorRules : Bool
  deriving DecidableEq, Repr

/-- 뜻의 배정: 그 시장이 금융투자상품시장인지, 그 파생상품이 장내파생상품인지. -/
structure Meaning where
  fiMarket : Bool
  listed : Bool
  deriving DecidableEq, Repr

def d1 : Definition Case Meaning where
  cite := "자본시장과 금융투자업에 관한 법률 제5조제2항"
  words := "3. 그 밖에 금융투자상품시장을 개설하여 운영하는 자가 정하는 기준과 방법에 따라 금융투자상품시장에서 거래되는 파생상품"
  accepts c m := m.listed ==
    (c.exchangeDerivativesMarket || c.overseas || (c.operatorRules && m.fiMarket))

def d2 : Definition Case Meaning where
  cite := "자본시장과 금융투자업에 관한 법률 제8조의2제1항"
  words := "이 법에서 \"금융투자상품시장\"이란 증권 또는 장내파생상품의 매매를 하는 시장을 말한다."
  accepts c m := m.fiMarket == (c.securities || m.listed)

/-- 이 결함은 정의 두 개 사이의 것이므로 규칙은 두지 않는다. -/
def law : Law Case Unit Meaning where
  rules := []
  clash _ _ := false
  domain _ := true
  definitions := [d1, d2]

/-- 증권은 거래하지 않고 거래소의 파생상품시장도 해외 시장도 아닌, 운영자 기준으로 파생상품을 거래하는 시장. -/
def witness : Case := ⟨false, false, false, true⟩

def fault : Fault law := .circular witness

/-- 금융투자상품시장이고 그 파생상품은 장내파생상품이다. -/
theorem satisfiesYes : law.Satisfies witness ⟨true, true⟩ := by
  intro i; unfold Law.Accepts Law.definition; revert i; decide +kernel

/-- 금융투자상품시장이 아니고 그 파생상품은 장외파생상품이다. -/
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

end KrLaw.Sound.Faults.FD0fdfee097c2263f2
