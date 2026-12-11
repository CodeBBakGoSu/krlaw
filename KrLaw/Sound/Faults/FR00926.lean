import KrLaw.Sound.Search
import KrLaw.Sound.Resolution

namespace KrLaw.Sound.Faults.FR00926

/-!
하수도법 (법령ID 001815) 제46조제1항·제2항, 제48조제5호.
제46조제1항은 영업 양수인, 상속인, 합병 법인이 분뇨수집ㆍ운반업자의 지위를 승계하게 하고, 그 단서는
제48조제1호부터 제4호까지에 해당하는 양수인만 배제한다. 그래서 임원 중에 결격자가 있는(제48조제5호)
법인도 영업을 양수하면 지위를 승계한다. 제46조제2항은 그 법인에게 6개월 이내에 양도하거나 임원을
교체하라고 하지만, 기간의 시작을 “상속개시일 또는 합병일”로만 정한다. 영업 양수로 승계한 법인에게는
둘 다 없어 기한이 시작되지 않는다.
-/

/-- 지위를 승계한 경로. -/
inductive Route where
  | inheritance
  | transfer
  | merger
  deriving DecidableEq

/-- 제46조제1항에 따라 지위를 승계한 자에 관한 사례. -/
structure Case where
  /-- 상속, 영업 양수, 법인 합병 중 승계 경로. -/
  route : Route
  /-- 승계한 자가 제46조제2항의 결격에 해당한다. 상속인은 제48조제1호부터 제4호까지,
  법인은 “임원 중에 제1호부터 제4호까지의 어느 하나에 해당하는 사람이 있는 법인”이다. -/
  disqualified : Bool
  deriving DecidableEq

def cases : Enumeration Case where
  values := [Route.inheritance, Route.transfer, Route.merger].flatMap fun r => [⟨r, false⟩, ⟨r, true⟩]
  complete c := by
    obtain ⟨r, d⟩ := c
    cases r <;> cases d <;> decide

/-- 6개월 기간을 세는 시작일. -/
inductive Start where
  | inheritanceDate
  | mergerDate
  deriving DecidableEq

/-- “제1항의 규정에 따라 영업자의 지위를 승계한 상속인이 제48조제1호부터 제4호까지의 어느 하나에 해당하는 경우나 그 지위를 승계한 법인이 제48조제5호에 해당하는 경우에는 상속개시일 또는 합병일부터 6개월 이내에 다른 사람에게 이를 양도하거나 그 임원을 교체 임명하여야 한다.” 중 상속개시일. -/
def r1 : Rule Case Start where
  cite := "하수도법 제46조제2항"
  words := "제1항의 규정에 따라 영업자의 지위를 승계한 상속인이 제48조제1호부터 제4호까지의 어느 하나에 해당하는 경우나 그 지위를 승계한 법인이 제48조제5호에 해당하는 경우에는 상속개시일 또는 합병일부터 6개월 이내에 다른 사람에게 이를 양도하거나 그 임원을 교체 임명하여야 한다."
  condition c := c.route == .inheritance && c.disqualified
  outcome := fun _ => .inheritanceDate

/-- 같은 문장 중 합병일. -/
def r2 : Rule Case Start where
  cite := "하수도법 제46조제2항"
  words := "상속개시일 또는 합병일부터 6개월 이내에"
  condition c := c.route == .merger && c.disqualified
  outcome := fun _ => .mergerDate

/-- 제46조제2항의 의무를 지는 승계인마다 기한의 시작일이 정해져야 한다. -/
def law : Law Case Start Unit where
  rules := [r1, r2]
  clash := fun _ _ => false
  domain := Case.disqualified

/-- 임원 중 결격자가 있는 법인이 영업을 양수해 지위를 승계한 경우. -/
def witness : Case := ⟨.transfer, true⟩

def fault : Fault law := .gap witness

/-- `law.find`가 여섯 사례를 모두 검사해 이 빈틈을 찾는다. -/
theorem found : fault ∈ law.find cases Enumeration.unit := by decide +kernel

theorem witnessed : fault.Holds := (law.mem_find_iff cases Enumeration.unit fault).1 found

theorem broken : ¬ law.Complete := by
  intro complete
  obtain ⟨i, applies⟩ := complete witness witnessed.1
  exact witnessed.2 i applies

theorem unsound : ¬ law.Sound := fault.unsound witnessed

/-- 우선 적용은 적용되는 규칙이 없는 사례를 채우지 못한다. -/
def precedence : Precedence law := {}

theorem genuine : precedence.grade ⟨fault, witnessed⟩ = .genuine :=
  (precedence.genuine_iff ⟨fault, witnessed⟩).2 fun _ cure => cure.2

end KrLaw.Sound.Faults.FR00926
