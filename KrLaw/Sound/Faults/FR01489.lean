import KrLaw.Sound.Search
import KrLaw.Sound.Resolution

namespace KrLaw.Sound.Faults.FR01489

/-!
석면안전관리법 (법령ID 011384) 제30조의4제2항.
감리인은 기준을 “지키기 어렵다고 판단하면” 각 호의 조치를 요청해야 하는데, 각 호는 모두 기준을
이미 “초과하는 경우만 해당한다”. 아직 초과하지는 않았지만 지키기 어렵다고 판단한 경우에는 요청 의무가
생기지만 요청할 수 있는 조치가 하나도 없다. 본문의 판단을 실제 초과의 판단으로 좁혀 읽으면 이 결함은 없다.
-/

structure Case where
  /-- 감리인이 사업장주변석면배출허용기준 또는 석면농도기준을 지키기 어렵다고 판단했다. -/
  atRisk : Bool
  /-- 사업장주변석면배출허용기준을 실제로 초과했다(제1호·제2호의 조건). -/
  ambientExceeded : Bool
  /-- 석면농도기준을 실제로 초과했다(제3호의 조건). -/
  workplaceExceeded : Bool
  deriving DecidableEq

def cases : Enumeration Case where
  values := (Enumeration.bools 3).values.map fun flags => ⟨flags 0, flags 1, flags 2⟩
  complete c := by
    obtain ⟨a, b, d⟩ := c
    let flags : Fin 3 → Bool := Fin.cases a (Fin.cases b (fun _ => d))
    exact List.mem_map.mpr ⟨flags, (Enumeration.bools 3).complete flags, rfl⟩

/-- 요청 의무. 결과는 감리인이 각 호의 조치를 요청해야 한다는 의무다. -/
def r1 : Rule Case Norm where
  cite := "석면안전관리법 제30조의4제2항"
  words := "석면해체작업감리인은 석면해체ㆍ제거작업이 사업장주변석면배출허용기준 또는 석면농도기준을 지키기 어렵다고 판단하면 석면해체ㆍ제거업자에게 다음 각 호의 조치를 요청하여야 한다."
  condition c := c.atRisk
  outcome _ := .must

/-- 제1호(제2호도 같은 조건): “석면해체ㆍ제거작업의 시정(사업장주변석면배출허용기준을 초과하는 경우만 해당한다)”
제3호: “건축물이나 설비의 철거 또는 해체 중지(석면농도기준을 초과하는 경우만 해당한다)”
요청 의무는 요청할 수 있는 조치가 하나라도 있을 때에만 지킬 수 있다. -/
def requestable (c : Case) : Bool := c.ambientExceeded || c.workplaceExceeded

def law : Law Case Norm Unit where
  rules := [r1]
  clash := Norm.clash
  domain c := c.atRisk
  feasible c o := match o with
    | .must => requestable c
    | _ => true

/-- 지키기 어렵다고 판단했지만 두 기준 모두 아직 초과하지 않았다. -/
def witness : Case := ⟨true, false, false⟩

def duty : law.RuleId := ⟨0, by decide +kernel⟩

def fault : Fault law := .unmeetableDuty witness duty

theorem witnessed : fault.Holds := ⟨rfl, rfl⟩

theorem broken : ¬ law.Meetable := fun meetable =>
  Bool.false_ne_true (meetable witness duty witnessed.1)

theorem unsound : ¬ law.Sound := fault.unsound witnessed

/-- 모든 예·아니오 사례를 검사해 찾는다. -/
theorem found : fault ∈ law.find cases Enumeration.unit := by decide +kernel

/-- 규칙이 하나이므로 우선 적용으로 의무를 물릴 규칙이 없다. -/
def precedence : Precedence law := {}

theorem genuine : precedence.grade ⟨fault, witnessed⟩ = .genuine := by
  apply (precedence.genuine_iff ⟨fault, witnessed⟩).2
  intro canon cure
  have survives : precedence.Survives canon witness duty := by
    refine ⟨witnessed.1, fun j pref => ?_⟩
    rcases pref with ⟨_, _, _, mem, _⟩ | ⟨_, _, clash, _⟩
    · exact List.not_mem_nil mem
    · match j, clash with
      | ⟨0, _⟩, c => exact c.elim Bool.false_ne_true Bool.false_ne_true
  exact Bool.false_ne_true (cure.2.2 duty survives)

end KrLaw.Sound.Faults.FR01489
