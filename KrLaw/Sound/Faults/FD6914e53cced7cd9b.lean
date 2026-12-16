import KrLaw.Sound.Resolution

namespace KrLaw.Sound.Faults.FD6914e53cced7cd9b

/-!
무인도서의 보전 및 관리에 관한 법률 (법령ID 010510) 제2조제1호, 제5조제2항.
제2조제1호는 “무인도서”를 바다로 둘러싸여 만조 시에 드러나는 땅으로서 사람이 거주하지 않는 곳으로 정한다.
제5조제2항은 “무인도서 및 그 주변해역(이하 "무인도서"라 한다)”이라고 하여, 범위를 이 조로 한정하지 않고
같은 낱말을 땅과 그 주변해역(제2조제2호: 만조수위선에서 1킬로미터 이내의 바다 중 시행령 제3조의 바다를 뺀 것)
전체의 약칭으로 다시 정한다. 그래서 제5조 뒤의 조문에서 주변해역 안의 바다 한 지점이 “무인도서”인지에 대해
제2조제1호는 ‘아니다’, 제5조제2항은 ‘그렇다’를 요구한다. 제6조제1항이 “무인도서와 그 주변해역”을
나란히 쓰는 것은 땅의 뜻을 전제하므로, 어느 한쪽 정의가 쓰이지 않는다고 볼 수도 없다.
-/

/-- 제5조 뒤의 조문이 “무인도서”라고 부르는 범위에 드는지 물을 한 장소. -/
structure Case where
  /-- 바다로 둘러싸여 있고 만조 시에 해수면 위로 드러나는 자연적으로 형성된 땅이며 사람이 거주하지 않는다. -/
  uninhabitedLand : Bool
  /-- 그런 무인도서의 만조수위선에서 1킬로미터 이내의 바다다. -/
  withinOneKm : Bool
  /-- 시행령 제3조가 주변해역에서 빼는 바다(항만구역 등)다. -/
  excludedSea : Bool
  deriving DecidableEq, Repr

def surroundingSea (c : Case) : Bool := c.withinOneKm && !c.excludedSea

/-- 뜻의 배정: 그 장소가 “무인도서”의 범위에 드는지. -/
def d1 : Definition Case Bool where
  cite := "무인도서의 보전 및 관리에 관한 법률 제2조제1호"
  words := "\"무인도서\"란 바다로 둘러싸여 있고 만조 시에 해수면 위로 드러나는 자연적으로 형성된 땅으로서 사람이 거주(정착하여 지속적으로 경제활동을 하는 것을 말한다. 이하 같다)하지 아니하는 곳을 말한다."
  accepts c m := m == c.uninhabitedLand

def d2 : Definition Case Bool where
  cite := "무인도서의 보전 및 관리에 관한 법률 제5조제2항"
  words := "무인도서 및 그 주변해역(이하 \"무인도서\"라 한다)의 보전 및 이용ㆍ개발에 관하여 다른 법률에 특별한 규정이 있는 경우를 제외하고는 이 법에 따른다."
  accepts c m := m == (c.uninhabitedLand || surroundingSea c)

/-- 이 결함은 정의 두 개 사이의 것이므로 규칙은 두지 않는다. -/
def law : Law Case Unit Bool where
  rules := []
  clash _ _ := false
  domain _ := true
  definitions := [d1, d2]

/-- 무인도서에서 500미터 떨어진, 항만구역 등이 아닌 바다. -/
def witness : Case := ⟨false, true, false⟩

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

end KrLaw.Sound.Faults.FD6914e53cced7cd9b
