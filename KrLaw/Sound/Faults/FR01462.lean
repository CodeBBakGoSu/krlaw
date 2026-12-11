import KrLaw.Sound.Measures
import KrLaw.Sound.Search
import KrLaw.Sound.Resolution

namespace KrLaw.Sound.Faults.FR01462

/-!
지방세특례제한법 (법령ID 011178) 제153조제10항·제15항, 조세특례제한법 (법령ID 001584) 제121조의2제14항.
제10항과 제15항은 같은 감면기간의 같은 총합계액에 대해 각각 “감면한도”를 정의한다(“이하 이 조에서”).
투자 기준과 일반 상시근로자 1명당 금액은 제15항이 가리키는 국세 금액의 10분의 1과 같지만,
고용 기준 한도의 상한이 제10항은 외국인투자누계액의 100분의 40, 국세는 100분의 50(그 10분의 1은 100분의 5)이다.
그래서 고용 인원이 많으면 두 정의의 감면한도가 달라진다. 두 항은 같은 날(2016.12.27) 개정·신설되었고
어느 쪽도 다른 쪽을 앞세우는 문구가 없다.
-/

/-- 조세특례제한법 제121조의2제1항제1호·제2호 사업에서 제153조제2항·제8항의 감면을 받는 외국인투자기업.
`c 0`은 외국인투자누계액(원), `c 1`은 상시근로자 수(명)다. 산업수요맞춤형고등학교등 졸업생과
청년·장애인·60세 이상 근로자는 없다고 둔다. -/
abbrev Case := Measures 2

/-- 뜻의 배정은 감면한도(원)다.
제10항제1호가목(누계액의 1,000분의 50)과 제2호다목(1명당 100만원, 상한 누계액의 100분의 40)의 합.
양변에 1000을 곱해 정수로 적는다. -/
def d1 : Definition Case Nat where
  cite := "지방세특례제한법 제153조제10항"
  words := "제2항 및 제8항이 적용되는 감면기간 동안 감면받는 개인지방소득세의 총합계액이 다음 각 호의 금액을 합한 금액을 초과하는 경우에는 그 합한 금액을 한도(이하 이 조에서 \"감면한도\"라 한다)로 하여 세액을 감면한다."
  accepts c m := 1000 * m == 50 * c 0 + min (1000000000 * c 1) (400 * c 0)

/-- 조세특례제한법 제121조의2제14항제1호가목(누계액의 100분의 50)과 제2호다목(1명당 1천만원, 상한 누계액의
100분의 50)의 합의 100분의 10. 양변에 20을 곱해 정수로 적는다. -/
def d2 : Definition Case Nat where
  cite := "지방세특례제한법 제153조제15항"
  words := "제2항 및 제8항이 적용되는 감면기간 동안 감면받는 개인지방소득세의 총합계액이 「조세특례제한법」 제121조의2제14항 각 호의 금액을 합한 금액의 100분의 10을 초과하는 경우에는 그 합한 금액의 100분의 10을 한도(이하 이 조에서 \"감면한도\"라 한다)로 하여 개인지방소득세 세액을 경감하고"
  accepts c m := 20 * m == c 0 + min (20000000 * c 1) (c 0)

/-- 이 결함은 정의 두 개 사이의 것이므로 규칙은 두지 않는다. -/
def law : Law Case Nat Nat where
  rules := []
  clash _ _ := false
  domain _ := true
  definitions := [d1, d2]

/-- 외국인투자누계액 100억원, 일반 상시근로자 1,000명. 제10항은 15억원, 제15항은 10억원. -/
def witness : Case := fun i => if i = 0 then 10000000000 else 1000

def idx1 : law.DefinitionId := ⟨0, by decide +kernel⟩
def idx2 : law.DefinitionId := ⟨1, by decide +kernel⟩

def fault : Fault law := .conflictingDefinition witness idx1 idx2

theorem witnessed : fault.Holds := by
  refine ⟨⟨1500000000, rfl⟩, ⟨1000000000, rfl⟩, ?_⟩
  rintro ⟨m, h1, h2⟩
  -- 50 × 100억 + min(1,000 × 10억, 400 × 100억) = 1조 5천억, 100억 + min(1,000 × 2천만, 100억) = 200억
  have e1 : (1000 * m == 1500000000000) = true := h1
  have e2 : (20 * m == 20000000000) = true := h2
  have f1 : 1000 * (m : Nat) = 1500000000000 := beq_iff_eq.mp e1
  have f2 : 20 * (m : Nat) = 20000000000 := beq_iff_eq.mp e2
  omega

theorem broken : ¬ law.Defined := by
  intro defined
  obtain ⟨m, hm⟩ := defined witness
  exact witnessed.2.2 ⟨m, hm idx1, hm idx2⟩

theorem unsound : ¬ law.Sound := fault.unsound witnessed

/-- 명시 우선이나 신법 우선을 적용할 근거가 없고, 우선 적용은 정의의 충돌을 해소하지 않는다. -/
def precedence : Precedence law := {}

theorem genuine : precedence.grade ⟨fault, witnessed⟩ = .genuine :=
  (precedence.genuine_iff ⟨fault, witnessed⟩).2 fun _ cure => cure.2

end KrLaw.Sound.Faults.FR01462
