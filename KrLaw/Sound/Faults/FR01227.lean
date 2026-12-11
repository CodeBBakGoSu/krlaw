import KrLaw.Sound.Search
import KrLaw.Sound.Resolution

namespace KrLaw.Sound.Faults.FR01227

/-!
제주특별자치도 설치 및 국제자유도시 조성을 위한 특별법 (법령ID 010162) 제470조제4항과 제200조.
제470조제4항은 “제200조를 위반한 자는 500만원 이하의 벌금에 처한다.”고 한다. 제200조에는
허가 여부 확인, 무허가 외국인의 탑승 거부(제1항), 무허가 탑승 사실의 통보(제2항)라는 세 의무가 있다.
탑승 거부 의무는 “제198조제1항에 따라 허가받은 외국인”이 “허가를 받지 아니한 경우”에만 생기므로
(R01198), 벌칙 가운데 탑승 거부 위반 부분은 적용될 사례가 없다. 확인·통보 위반 부분은 적용된다.
-/

structure Case where
  /-- 외국인이 탑승 시점에 제198조제1항에 따른 체류지역 확대 허가를 받은 상태다. -/
  permitted : Bool
  /-- 그 외국인이 대한민국의 다른 지역으로 이동하기 위하여 선박등에 탑승하려 한다. -/
  boarding : Bool
  /-- 운수업자 또는 선박등의 장이 그 의무를 이행하지 않았다(확인·거부를 하지 않음). -/
  failed : Bool
  /-- 무허가 외국인이 탑승한 사실을 알고도 통보하지 않았다. -/
  unreported : Bool
  deriving DecidableEq

def cases : Enumeration Case where
  values := [false, true].flatMap fun p => [false, true].flatMap fun b =>
    [false, true].flatMap fun f => [false, true].map fun u => ⟨p, b, f, u⟩
  complete c := by
    cases c with
    | mk p b f u => cases p <;> cases b <;> cases f <;> cases u <;> decide

/-- 제200조제1항의 탑승 거부 의무를 위반한 경우의 벌칙. 거부 의무의 조건(R01198)을 그대로 옮긴다. -/
def r1 : Rule Case Norm where
  cite := "제주특별자치도 설치 및 국제자유도시 조성을 위한 특별법 제470조제4항"
  words := "제200조를 위반한 자는 500만원 이하의 벌금에 처한다."
  condition := fun c => ((c.boarding && c.permitted) && !c.permitted) && c.failed
  outcome := fun _ => .must

/-- 제200조제1항의 허가 여부 확인 의무를 위반한 경우의 벌칙. -/
def r2 : Rule Case Norm where
  cite := "제주특별자치도 설치 및 국제자유도시 조성을 위한 특별법 제470조제4항"
  words := "제200조를 위반한 자는 500만원 이하의 벌금에 처한다."
  condition := fun c => (c.boarding && c.permitted) && c.failed
  outcome := fun _ => .must

/-- 제200조제2항의 통보 의무를 위반한 경우의 벌칙. -/
def r3 : Rule Case Norm where
  cite := "제주특별자치도 설치 및 국제자유도시 조성을 위한 특별법 제470조제4항"
  words := "제200조를 위반한 자는 500만원 이하의 벌금에 처한다."
  condition := fun c => !c.permitted && c.unreported
  outcome := fun _ => .must

def law : Law Case Norm Unit where
  rules := [r1, r2, r3]
  clash := Norm.clash
  domain := fun _ => false

def refusalPenalty : law.RuleId := ⟨0, by decide +kernel⟩

def fault : Fault law := .deadRule refusalPenalty

/-- 모든 사례를 검사하면 탑승 거부 위반에 대한 벌칙만 적용되는 사례가 없다. -/
theorem found : fault ∈ law.find cases Enumeration.unit := by decide +kernel

theorem witnessed : fault.Holds :=
  (law.mem_find_iff cases Enumeration.unit fault).1 found

theorem broken : ¬ law.Live := by
  intro live
  obtain ⟨c, applies⟩ := live refusalPenalty
  exact witnessed c applies

theorem unsound : ¬ law.Sound := fault.unsound witnessed

/-- 벌칙 조항에 우선 문구는 없고, 우선 적용은 적용되지 않는 규칙을 살리지 못한다. -/
def precedence : Precedence law := {}

theorem genuine : precedence.grade ⟨fault, witnessed⟩ = .genuine :=
  (precedence.genuine_iff ⟨fault, witnessed⟩).2 fun _ cure => cure.2

end KrLaw.Sound.Faults.FR01227
