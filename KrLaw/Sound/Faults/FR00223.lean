import KrLaw.Sound.Search
import KrLaw.Sound.Resolution

namespace KrLaw.Sound.Faults.FR00223

/-!
조세특례제한법 제34조의2제1항제2호·제2항제2호 (`data/api/001584.json`). 게시 결과는 제30조의6제8항을
가리키지만 검토표의 R00223은 제34조의2제2항을 다룬다. 출자법인이 제1항제2호에 따라 양도대금을
피출자법인에 대여해 제1항을 적용받은 사례에서, 대여한 사업연도 종료일부터 1년이 지난 뒤를 본다.
-/

/-- 제1항제2호를 적용받은 출자법인의 대여금. -/
structure Case where
  /-- 기한 안에 대여금을 출자전환하였다. -/
  toEquity : Bool
  /-- 기한 안에 대여금을 대통령령으로 정하는 채권으로 전환하였다. -/
  toBond : Bool
  deriving DecidableEq

def cases : Enumeration Case where
  values := [false, true].flatMap fun a => [false, true].map fun b => ⟨a, b⟩
  complete c := by cases c with | mk a b => cases a <;> cases b <;> decide

/-- 둘 중 하나라도 하지 않았으면 익금에 산입하지 아니한 금액을 익금에 산입하여야 한다. -/
def r1 : Rule Case Norm where
  cite := "조세특례제한법 제34조의2제2항제2호"
  words := "2. 출자법인이 제1항제2호 또는 같은 항 제3호나목에 따라 대여한 날이 속하는 사업연도의 종료일부터 1년 이내에 그 대여금을 출자전환하지 아니하거나 대통령령으로 정하는 채권으로 전환하지 아니한 경우"
  condition c := !c.toEquity || !c.toBond
  outcome _ := .must

/-- 제1항제2호가 과세이연의 요건으로 적은 기준: “그 대여금을 출자전환하거나 대통령령으로 정하는 채권으로 전환한 경우”.
둘 중 하나를 한 출자법인에게서 이연된 금액을 거두어들이는 것은 이 기준에 어긋난다. -/
def converted (c : Case) : Bool := c.toEquity || c.toBond

def law : Law Case Norm Unit where
  rules := [r1]
  clash := Norm.clash
  domain _ := false
  purpose c
    | .must => !converted c
    | _ => true

def recapture : law.RuleId := ⟨0, by decide +kernel⟩

/-- 대여금을 출자전환했고 채권으로는 전환하지 않은 경우. -/
def witness : Case := ⟨true, false⟩

def fault : Fault law := .inverted witness recapture

theorem found : fault ∈ law.find cases Enumeration.unit := by decide +kernel

theorem witnessed : fault.Holds :=
  (law.mem_find_iff cases Enumeration.unit fault).1 found

theorem broken : ¬ law.Faithful := by
  intro faithful
  have ok := faithful witness recapture witnessed.1
  rw [witnessed.2] at ok
  contradiction

theorem unsound : ¬ law.Sound := fault.unsound witnessed

/-- 대여금은 한 가지 방식으로만 전환된다. 그러면 전환을 마친 출자법인도 언제나 제2호에 해당한다. -/
theorem convertedStillRecaptured (c : Case) (oneWay : ¬ (c.toEquity = true ∧ c.toBond = true)) :
    law.Applies c recapture := by
  cases c with
  | mk a b => cases a <;> cases b <;> simp_all [Law.Applies, Law.rule, law, recapture, r1]

/-- 제2항은 하나의 환입 규칙이며 이를 다른 규칙에 양보하게 하는 문구가 없다. -/
def precedence : Precedence law := {}

private theorem onlyRule (i : law.RuleId) : i = recapture :=
  Fin.ext (by have := i.isLt; change i.val < 1 at this; change i.val = 0; omega)

private theorem recaptureSurvives (canon : Canon) : precedence.Survives canon witness recapture := by
  refine ⟨witnessed.1, fun j preferred => ?_⟩
  rw [onlyRule j] at preferred
  rcases preferred with ⟨_, _, clause, mem, _⟩ | ⟨_, _, clashes, _⟩
  · exact List.not_mem_nil mem
  · rcases clashes with h | h <;> exact absurd h (by decide +kernel)

theorem genuine : precedence.grade ⟨fault, witnessed⟩ = .genuine := by
  apply (precedence.genuine_iff ⟨fault, witnessed⟩).2
  intro canon cure
  have ok := cure.2.2 recapture (recaptureSurvives canon)
  rw [witnessed.2] at ok
  contradiction

end KrLaw.Sound.Faults.FR00223
