import KrLaw.Sound.Search
import KrLaw.Sound.Resolution

namespace KrLaw.Sound.Faults.FR01198

/-!
제주특별자치도 설치 및 국제자유도시 조성을 위한 특별법 (법령ID 010162) 제200조제1항.
운수업자 등의 의무는 “제198조제1항에 따라 허가받은 외국인”이 탑승하려 하는 경우에 생기는데,
그중 탑승 거부는 “그 외국인이 허가를 받지 아니한 경우”에 하라고 한다. 두 문구의 허가는
탑승 시점에 유효한 같은 체류지역 확대 허가로 읽는다.
-/

structure Case where
  /-- 외국인이 탑승 시점에 제198조제1항에 따른 체류지역 확대 허가를 받은 상태다. -/
  permitted : Bool
  /-- 그 외국인이 대한민국의 다른 지역으로 이동하기 위하여 선박등에 탑승하려 한다. -/
  boarding : Bool
  deriving DecidableEq

def cases : Enumeration Case where
  values := [false, true].flatMap fun p => [false, true].map fun b => ⟨p, b⟩
  complete c := by cases c with | mk p b => cases p <;> cases b <;> decide

/-- 탑승하려는 외국인이 허가받은 외국인이면 허가 여부를 확인해야 한다. -/
def r1 : Rule Case Norm where
  cite := "제주특별자치도 설치 및 국제자유도시 조성을 위한 특별법 제200조제1항"
  words := "제198조제1항에 따라 허가받은 외국인이 대한민국의 다른 지역으로 이동하기 위하여 선박등에 탑승하려 하는 경우 그 외국인에 대한 체류지역 확대 허가 여부를 확인하고"
  condition := fun c => c.boarding && c.permitted
  outcome := fun _ => .must

/-- 같은 경우 가운데 그 외국인이 허가를 받지 아니했으면 탑승을 거부해야 한다. -/
def r2 : Rule Case Norm where
  cite := "제주특별자치도 설치 및 국제자유도시 조성을 위한 특별법 제200조제1항"
  words := "그 외국인이 허가를 받지 아니한 경우에는 탑승을 거부하여야 한다."
  condition := fun c => (c.boarding && c.permitted) && !c.permitted
  outcome := fun _ => .must

def law : Law Case Norm Unit where
  rules := [r1, r2]
  clash := Norm.clash
  domain := fun _ => false

def refusalDuty : law.RuleId := ⟨1, by decide +kernel⟩

def fault : Fault law := .deadRule refusalDuty

/-- 허가를 받은 상태와 받지 아니한 상태를 함께 요구하므로 거부 의무는 어떤 사례에도 생기지 않는다. -/
theorem found : fault ∈ law.find cases Enumeration.unit := by decide +kernel

theorem witnessed : fault.Holds :=
  (law.mem_find_iff cases Enumeration.unit fault).1 found

theorem broken : ¬ law.Live := by
  intro live
  obtain ⟨c, applies⟩ := live refusalDuty
  exact witnessed c applies

theorem unsound : ¬ law.Sound := fault.unsound witnessed

/-- 같은 항 안의 두 문구 사이에 명시 우선 조항은 없고, 우선 적용은 적용되지 않는 규칙을 살리지 못한다. -/
def precedence : Precedence law := {}

theorem genuine : precedence.grade ⟨fault, witnessed⟩ = .genuine :=
  (precedence.genuine_iff ⟨fault, witnessed⟩).2 fun _ cure => cure.2

end KrLaw.Sound.Faults.FR01198
