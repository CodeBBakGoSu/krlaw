import KrLaw.Sound.Resolution

namespace KrLaw.Sound.Faults.FDd37cfba253648005

/-!
예술인의 지위와 권리의 보장에 관한 법률 (법령ID 014150) 제2조제4호·제6호.
제4호는 국가기관등 “또는 제6호에 따른 예술지원기관”이 지원하는 사업을 예술지원사업으로 정하고,
제6호는 가목부터 라목까지의 기관 “중 예술지원사업을 수행하는 기관”을 예술지원기관으로 정한다.
국가기관등의 지원이 없고 공공기관 등이 자기 예산으로 처음 하는 예술 지원 사업 하나만 있으면,
그 사업이 예술지원사업인지와 그 기관이 예술지원기관인지가 서로만을 전제로 한다.
‘예술지원사업이고 예술지원기관이다’와 ‘둘 다 아니다’가 두 정의를 똑같이 만족한다.
-/

/-- 한 기관이 하는 예술 지원 사업 하나. 그 기관의 예술 지원 사업은 이것뿐이라고 둔다. -/
structure Case where
  /-- 국가기관ㆍ지방자치단체가 이 사업을 지원한다. -/
  stateFunded : Bool
  /-- 사업을 하는 기관이 제6호 가목부터 다목까지의 기관(공공기관, 지방공기업, 출자ㆍ출연 기관)이다. -/
  publicBody : Bool
  /-- 예술 활동 또는 예술교육활동 지원을 목적으로 예산 또는 보조금 등을 지원한다. -/
  supportsArts : Bool
  deriving DecidableEq, Repr

/-- 뜻의 배정: 그 사업이 예술지원사업인지, 그 기관이 예술지원기관인지. -/
structure Meaning where
  project : Bool
  agency : Bool
  deriving DecidableEq, Repr

def d4 : Definition Case Meaning where
  cite := "예술인의 지위와 권리의 보장에 관한 법률 제2조제4호"
  words := "\"예술지원사업\"이란 국가기관ㆍ지방자치단체(이하 \"국가기관등\"이라 한다) 또는 제6호에 따른 예술지원기관이 예술 활동 또는 예술교육활동 지원을 목적으로 예산 또는 보조금 등을 지원하는 일체의 사업을 말한다."
  accepts c m := m.project == (c.supportsArts && (c.stateFunded || m.agency))

def d6 : Definition Case Meaning where
  cite := "예술인의 지위와 권리의 보장에 관한 법률 제2조제6호"
  words := "\"예술지원기관\"이란 다음 각 목의 어느 하나에 해당하는 기관 중 예술지원사업을 수행하는 기관을 말한다."
  accepts c m := m.agency == (c.publicBody && m.project)

/-- 이 결함은 정의 두 개 사이의 것이므로 규칙은 두지 않는다. -/
def law : Law Case Unit Meaning where
  rules := []
  clash _ _ := false
  domain _ := true
  definitions := [d4, d6]

/-- 국가기관등의 지원 없이 공공기관이 자체 예산으로 하는 예술 지원 사업. -/
def witness : Case := ⟨false, true, true⟩

def fault : Fault law := .circular witness

/-- 예술지원사업이고 그 기관은 예술지원기관이다. -/
theorem satisfiesYes : law.Satisfies witness ⟨true, true⟩ := by
  intro i; unfold Law.Accepts Law.definition; revert i; decide +kernel

/-- 예술지원사업이 아니고 그 기관도 예술지원기관이 아니다. -/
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

end KrLaw.Sound.Faults.FDd37cfba253648005
