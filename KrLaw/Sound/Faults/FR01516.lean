import KrLaw.Sound.Search
import KrLaw.Sound.Resolution

namespace KrLaw.Sound.Faults.FR01516

/-!
식물신품종 보호법 (법령ID 011633) 제32조제1항, 제37조제1항.
제32조제1항은 출원서가 제30조의 사항을 “모두 충족시키고” 동시에 “제9조제2호의 사유로 보정된 경우”에만
출원등록부에 등록하게 한다. 처음부터 흠 없이 낸 출원은 보정할 일이 없으므로 등록 의무가 생기지 않고,
제37조제1항의 출원공개도 “제32조제1항에 따라 품종보호 출원등록부에 등록된 품종보호 출원”만 대상으로 한다.
-/

structure Case where
  /-- 제30조제1항에 따라 낸 출원서가 제30조의 사항을 모두 갖추었다. -/
  complete : Bool
  /-- 제9조제2호(방식 위반)의 사유로 보정되었다. -/
  corrected : Bool
  deriving DecidableEq

def cases : Enumeration Case where
  values := (Enumeration.bools 2).values.map fun flags => ⟨flags 0, flags 1⟩
  complete c := by
    obtain ⟨a, b⟩ := c
    let flags : Fin 2 → Bool := Fin.cases a (fun _ => b)
    exact List.mem_map.mpr ⟨flags, (Enumeration.bools 2).complete flags, rfl⟩

/-- 결과는 장관이 출원등록부에 등록해야 한다는 의무다. -/
def r1 : Rule Case Norm where
  cite := "식물신품종 보호법 제32조제1항"
  words := "품종보호 출원서가 제30조의 사항을 모두 충족시키고 제9조제2호의 사유로 보정된 경우에는 공동부령으로 정하는 품종보호 출원등록부에 등록하여야 한다."
  condition c := c.complete && c.corrected
  outcome _ := .must

/-- 제30조의 사항을 모두 갖춘 출원은 등록 여부가 정해져야 하는 범위다. -/
def law : Law Case Norm Unit where
  rules := [r1]
  clash := Norm.clash
  domain c := c.complete

/-- 처음부터 제30조의 사항을 모두 갖추어 보정할 필요가 없었던 출원. -/
def witness : Case := ⟨true, false⟩

def fault : Fault law := .gap witness

theorem witnessed : fault.Holds := by
  refine ⟨rfl, fun i h => ?_⟩
  match i, h with
  | ⟨0, _⟩, h => exact Bool.false_ne_true h

theorem broken : ¬ law.Complete := by
  intro complete
  obtain ⟨i, applies⟩ := complete witness rfl
  exact witnessed.2 i applies

theorem unsound : ¬ law.Sound := fault.unsound witnessed

/-- 모든 예·아니오 사례를 검사해 찾는다. -/
theorem found : fault ∈ law.find cases Enumeration.unit := by decide +kernel

/-- 우선 적용은 적용 규칙이 없는 빈틈을 메우지 않는다. -/
def precedence : Precedence law := {}

theorem genuine : precedence.grade ⟨fault, witnessed⟩ = .genuine :=
  (precedence.genuine_iff ⟨fault, witnessed⟩).2 fun _ cure => cure.2

end KrLaw.Sound.Faults.FR01516
