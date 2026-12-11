import KrLaw.Sound.Search
import KrLaw.Sound.Resolution

namespace KrLaw.Sound.Faults.FR00023

/-!
농어촌정비법 제29조제2호 (`data/api/000478.json`). 환지 업무와 관련하여 금고 이상의 실형을
선고받은 사람이 환지사가 될 수 있는지 살핀다.
-/

/-- 환지 업무와 관련하여 금고 이상의 실형을 선고받은 사람. -/
structure Case where
  /-- 형의 집행이 종료되었다(종료된 것으로 보는 경우를 포함한다). -/
  completed : Bool
  /-- 형의 집행이 면제되었다. -/
  remitted : Bool
  deriving DecidableEq

def cases : Enumeration Case where
  values := [false, true].flatMap fun a => [false, true].map fun b => ⟨a, b⟩
  complete c := by cases c with | mk a b => cases a <;> cases b <;> decide

/-- 글자대로 집행이 “되지 아니하였거나 집행이 면제되지 아니한 사람”, 곧 둘 중 하나라도 없는 사람은 결격이다. -/
def r1 : Rule Case Norm where
  cite := "농어촌정비법 제29조제2호"
  words := "2. 환지 업무와 관련하여 금고 이상의 실형을 선고받고 그 집행이 종료(집행이 종료된 것으로 보는 경우를 포함한다)되지 아니하였거나 집행이 면제되지 아니한 사람"
  condition c := !c.completed || !c.remitted
  outcome _ := .mustNot

/-- 같은 호가 결격의 끝으로 적은 기준: 집행의 “종료(집행이 종료된 것으로 보는 경우를 포함한다)”나
“집행이 면제”된 사람에게는 결격이 남지 않아야 한다. -/
def endsDisqualification (c : Case) : Bool := c.completed || c.remitted

def law : Law Case Norm Unit where
  rules := [r1]
  clash := Norm.clash
  domain _ := false
  purpose c
    | .mustNot => !endsDisqualification c
    | _ => true

def bar : law.RuleId := ⟨0, by decide +kernel⟩

/-- 형의 집행을 마쳤고 면제받은 적은 없는 사람. -/
def witness : Case := ⟨true, false⟩

def fault : Fault law := .inverted witness bar

theorem found : fault ∈ law.find cases Enumeration.unit := by decide +kernel

theorem witnessed : fault.Holds :=
  (law.mem_find_iff cases Enumeration.unit fault).1 found

theorem broken : ¬ law.Faithful := by
  intro faithful
  have ok := faithful witness bar witnessed.1
  rw [witnessed.2] at ok
  contradiction

theorem unsound : ¬ law.Sound := fault.unsound witnessed

/-- 집행의 종료와 면제가 함께 일어나지 않는 한, 한정하는 문구는 아무도 결격에서 빼지 못한다. -/
theorem limitIdle (c : Case) (notBoth : ¬ (c.completed = true ∧ c.remitted = true)) :
    law.Applies c bar := by
  cases c with
  | mk a b => cases a <;> cases b <;> simp_all [Law.Applies, Law.rule, law, bar, r1]

/-- 제29조에는 이 호의 결격을 다른 규칙에 양보하게 하는 문구가 없다. -/
def precedence : Precedence law := {}

private theorem onlyRule (i : law.RuleId) : i = bar := Fin.ext (by have := i.isLt; change i.val < 1 at this; change i.val = 0; omega)

private theorem barSurvives (canon : Canon) : precedence.Survives canon witness bar := by
  refine ⟨witnessed.1, fun j preferred => ?_⟩
  rw [onlyRule j] at preferred
  rcases preferred with ⟨_, _, clause, mem, _⟩ | ⟨_, _, clashes, _⟩
  · exact List.not_mem_nil mem
  · rcases clashes with h | h <;> exact absurd h (by decide +kernel)

theorem genuine : precedence.grade ⟨fault, witnessed⟩ = .genuine := by
  apply (precedence.genuine_iff ⟨fault, witnessed⟩).2
  intro canon cure
  have ok := cure.2.2 bar (barSurvives canon)
  rw [witnessed.2] at ok
  contradiction

end KrLaw.Sound.Faults.FR00023
