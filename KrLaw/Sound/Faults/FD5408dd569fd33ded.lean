import KrLaw.Sound.Resolution

namespace KrLaw.Sound.Faults.FD5408dd569fd33ded

/-!
농촌공간 재구조화 및 재생지원에 관한 법률 (법령ID 014414) 제2조제12호, 제22조제1항.
제2조제12호는 “주민협정”을 “지역 주민들이 자발적으로 체결하는 협정”으로 정하고,
제22조제1항은 농촌특화지구 내 주민뿐 아니라 “토지 소유자, 그 밖에 해당 지방자치단체의 조례로 정하는 자”
(주민등)가 체결하는 협정을 다시 “주민협정”이라 부른다. 지구 밖에 사는 토지 소유자들만 체결한 협정은
제22조제1항의 주민협정이지만 제2조제12호의 주민협정은 아니다. 두 정의가 같은 낱말에 다른 범위를 준다.
조례가 주민의 참여를 요구하는지는 읽지 못했다(조례는 체결할 수 있는 자를 더할 뿐이다).
-/

/-- 농촌특화지구의 지정, 개발 및 관리를 위한 협정 하나. -/
structure Case where
  /-- 그 지역 주민이 체결 당사자에 있다. -/
  residentParty : Bool
  /-- 농촌특화지구의 토지 소유자가 체결 당사자에 있다. -/
  ownerParty : Bool
  /-- 당사자들이 자발적으로 체결했다. -/
  voluntary : Bool
  deriving DecidableEq, Repr

/-- 뜻의 배정: 그 협정이 “주민협정”인지. -/
def d1 : Definition Case Bool where
  cite := "농촌공간 재구조화 및 재생지원에 관한 법률 제2조제12호"
  words := "\"주민협정\"이란 농촌특화지구 등의 지정, 개발 및 관리 등을 위하여 지역 주민들이 자발적으로 체결하는 협정을 말한다."
  accepts c m := m == (c.residentParty && c.voluntary)

def d2 : Definition Case Bool where
  cite := "농촌공간 재구조화 및 재생지원에 관한 법률 제22조제1항"
  words := "제13조에 따른 농촌특화지구 내 주민, 토지 소유자, 그 밖에 해당 지방자치단체의 조례로 정하는 자(이하 \"주민등\"이라 한다)는 농촌특화지구의 지정, 개발 및 관리에 필요한 주민 자치규약 등을 마련ㆍ이행하기 위한 협정(이하 \"주민협정\"이라 한다)을 체결할 수 있다."
  accepts c m := m == (c.residentParty || c.ownerParty)

/-- 이 결함은 정의 두 개 사이의 것이므로 규칙은 두지 않는다. -/
def law : Law Case Unit Bool where
  rules := []
  clash _ _ := false
  domain _ := true
  definitions := [d1, d2]

/-- 지구 밖에 사는 토지 소유자들만 자발적으로 체결한 협정. -/
def witness : Case := ⟨false, true, true⟩

def idx1 : law.DefinitionId := ⟨0, by decide +kernel⟩
def idx2 : law.DefinitionId := ⟨1, by decide +kernel⟩

def fault : Fault law := .conflictingDefinition witness idx1 idx2

theorem witnessed : fault.Holds := by
  refine ⟨⟨false, rfl⟩, ⟨true, rfl⟩, ?_⟩
  rintro ⟨m, h1, h2⟩
  cases m
  · exact Bool.false_ne_true h2
  · exact Bool.false_ne_true h1

theorem broken : ¬ law.Defined := by
  intro defined
  obtain ⟨m, hm⟩ := defined witness
  exact witnessed.2.2 ⟨m, hm idx1, hm idx2⟩

theorem unsound : ¬ law.Sound := fault.unsound witnessed

/-- 정의의 충돌은 규칙의 우선 적용으로 풀리지 않는다. -/
def precedence : Precedence law := {}

theorem genuine : precedence.grade ⟨fault, witnessed⟩ = .genuine :=
  (precedence.genuine_iff ⟨fault, witnessed⟩).2 fun _ cure => cure.2

end KrLaw.Sound.Faults.FD5408dd569fd33ded
