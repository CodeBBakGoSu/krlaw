import KrLaw.Sound.Search
import KrLaw.Sound.Resolution

namespace KrLaw.Sound.Faults.FR00839

/-!
약사법 (법령ID 001783) 제86조의3제2항제2호와 제86조의4제8항.
제86조의4제8항은 식품의약품안전처장의 재결정이 있으면 그 내용을 묻지 않고 30일 이내에
피해구제급여를 지급하라고 한다. 재결정이 예방접종 피해라는 지급제한 사유를 확인한 경우에도
같은 급여의 지급이 의무이면서 금지된다.
-/

/-- 의약품안전관리원의 장이 한 신청인에게 피해구제급여를 지급하는 행위에 관한 사례. -/
structure Case where
  /-- 질병, 장애 또는 사망이 「감염병의 예방 및 관리에 관한 법률」에 따른 예방접종으로 인한 것이다. -/
  vaccination : Bool
  /-- 같은 신청에 관하여 식품의약품안전처장의 재결정이 있었다. -/
  redetermined : Bool
  deriving DecidableEq

def cases : Enumeration Case where
  values := (Enumeration.bools 2).values.map fun flags => ⟨flags 0, flags 1⟩
  complete c := by
    obtain ⟨a, b⟩ := c
    let flags : Fin 2 → Bool := Fin.cases a (fun _ => b)
    exact List.mem_map.mpr ⟨flags, (Enumeration.bools 2).complete flags, rfl⟩

/-- “제1항에도 불구하고 다음 각 호의 어느 하나에 해당하는 경우에는 피해구제급여를 지급하지 아니한다.”
“2. 의약품 부작용으로 인한 질병, 장애 또는 사망이 「감염병의 예방 및 관리에 관한 법률」에 따른 예방접종으로 인한 것인 경우” -/
def r1 : Rule Case Norm where
  cite := "약사법 제86조의3제2항"
  words := "제1항에도 불구하고 다음 각 호의 어느 하나에 해당하는 경우에는 피해구제급여를 지급하지 아니한다."
  condition := Case.vaccination
  outcome := fun _ => .mustNot

/-- “의약품안전관리원의 장은 식품의약품안전처장의 재결정이 있은 날부터 30일 이내에 피해구제급여를 지급하여야 한다.” -/
def r2 : Rule Case Norm where
  cite := "약사법 제86조의4제8항"
  words := "의약품안전관리원의 장은 식품의약품안전처장의 재결정이 있은 날부터 30일 이내에 피해구제급여를 지급하여야 한다."
  condition := Case.redetermined
  outcome := fun _ => .must

/-- 이 결함은 두 규칙의 충돌만 다루며 빈틈은 주장하지 않는다. -/
def law : Law Case Norm Unit where
  rules := [r1, r2]
  clash := Norm.clash
  domain := fun _ => false

def bar : law.RuleId := ⟨0, by decide +kernel⟩
def payment : law.RuleId := ⟨1, by decide +kernel⟩

/-- 예방접종 피해로 지급하지 않기로 재결정한 경우. -/
def witness : Case := ⟨true, true⟩

def fault : Fault law := .contradiction witness bar payment

/-- `law.find`가 네 사례를 모두 검사해 이 충돌을 찾는다. -/
theorem found : fault ∈ law.find cases Enumeration.unit := by decide +kernel

theorem witnessed : fault.Holds := (law.mem_find_iff cases Enumeration.unit fault).1 found

theorem broken : ¬ law.Consistent := by
  intro consistent
  have ok := consistent witness bar payment witnessed.1 witnessed.2.1
  rw [witnessed.2.2] at ok
  contradiction

theorem unsound : ¬ law.Sound := fault.unsound witnessed

/-- 제86조의3제2항의 “제1항에도 불구하고”는 제86조의3제1항만 가리키고 제86조의4제8항과의
순서는 정하지 않는다. 두 규정은 같은 법 같은 판본이므로 신법 우선도 적용할 수 없다. -/
def precedence : Precedence law := {}

private theorem indexCases (i : law.RuleId) : i = bar ∨ i = payment := by
  have bound : i.val < 2 := i.isLt
  have cases : i.val = bar.val ∨ i.val = payment.val := by
    change i.val = 0 ∨ i.val = 1
    omega
  exact cases.imp Fin.ext Fin.ext

/-- 예방접종 피해만 있는 사례와 재결정만 있는 사례가 있어 어느 규칙도 다른 규칙보다 좁지 않다. -/
private theorem noSpecificity (i j : law.RuleId) : ¬ law.MoreSpecific i j := by
  rcases indexCases i with rfl | rfl <;> rcases indexCases j with rfl | rfl
  · exact law.not_moreSpecific_of_same_coverage fun _ => Iff.rfl
  · intro narrower
    have impossible := narrower.1 ⟨true, false⟩ rfl
    change false = true at impossible
    cases impossible
  · intro narrower
    have impossible := narrower.1 ⟨false, true⟩ rfl
    change false = true at impossible
    cases impossible
  · exact law.not_moreSpecific_of_same_coverage fun _ => Iff.rfl

private theorem noPreference (canon : Canon) (i j : law.RuleId) :
    ¬ precedence.Prefers canon witness i j := by
  rintro (⟨_, _, _, clauseMem, _⟩ | ⟨_, _, _, _, order⟩)
  · exact List.not_mem_nil clauseMem
  · cases canon with
    | express => exact order
    | lexSpecialis => exact noSpecificity i j order.2
    | lexPosterior => exact order.1

theorem genuine : precedence.grade ⟨fault, witnessed⟩ = .genuine := by
  apply (precedence.genuine_iff ⟨fault, witnessed⟩).2
  intro canon cure
  exact precedence.cured_clash_cannot_survive cure
    ⟨⟨witnessed.1, fun i => noPreference canon i bar⟩, ⟨witnessed.2.1, fun i => noPreference canon i payment⟩⟩

end KrLaw.Sound.Faults.FR00839
