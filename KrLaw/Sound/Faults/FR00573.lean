import KrLaw.Sound.Resolution
import KrLaw.Sound.Search

namespace KrLaw.Sound.Faults.FR00573

/-!
공직선거법 (법령ID 001725) 제218조의26제1항, 제268조제3항.
국외에서 범한 죄의 공소시효는 “제268조제1항 본문에도 불구하고” 선거일 후 5년이고,
공무원이 직무와 관련하여 범한 죄의 공소시효는 “제1항 및 제2항에도 불구하고” 선거일 후 10년이다.
공무원이 직무와 관련하여 국외에서 범한 죄에는 두 항이 모두 적용되고, 각 ‘불구하고’는
제268조제1항(ㆍ제2항)만 가리켜 서로 사이의 순서를 정하지 않는다.
-/

structure Case where
  /-- 국외에서 범한 이 법에 규정된 죄다. -/
  abroad : Bool
  /-- 공무원(제60조제1항제4호 단서의 사람 제외)이 직무와 관련하여 또는 지위를 이용하여 범한 죄다. -/
  officialDuty : Bool
  deriving DecidableEq

def cases : Enumeration Case where
  values := (Enumeration.bools 2).values.map fun f => ⟨f 0, f 1⟩
  complete c := by
    obtain ⟨a, b⟩ := c
    let f : Fin 2 → Bool := Fin.cases a (fun _ => b)
    exact List.mem_map.mpr ⟨f, (Enumeration.bools 2).complete f, rfl⟩

/-- 결과는 선거일 후 공소시효 기간(년)이다. 선거일 전에 행한 범죄를 본다. -/
def r1 : Rule Case Nat where
  cite := "공직선거법 제218조의26제1항"
  words := "제268조제1항 본문에도 불구하고 국외에서 범한 이 법에 규정된 죄의 공소시효는 해당 선거일 후 5년을 경과함으로써 완성한다."
  condition := fun c => c.abroad
  outcome := fun _ => 5

def r2 : Rule Case Nat where
  cite := "공직선거법 제268조제3항"
  words := "제1항 및 제2항에도 불구하고 공무원(제60조제1항제4호 단서에 따라 선거운동을 할 수 있는 사람은 제외한다)이 직무와 관련하여 또는 지위를 이용하여 범한 이 법에 규정된 죄의 공소시효는 해당 선거일 후 10년(선거일 후에 행하여진 범죄는 그 행위가 있는 날부터 10년)을 경과함으로써 완성된다."
  condition := fun c => c.officialDuty
  outcome := fun _ => 10

def law : Law Case Nat Unit where
  rules := [r1, r2]
  clash a b := decide (a ≠ b)
  domain := fun c => c.abroad || c.officialDuty

def abroadRule : law.RuleId := ⟨0, by decide +kernel⟩
def officialRule : law.RuleId := ⟨1, by decide +kernel⟩

def witness : Case := ⟨true, true⟩

def fault : Fault law := .contradiction witness abroadRule officialRule

theorem found : fault ∈ law.find cases Enumeration.unit := by decide +kernel

theorem witnessed : fault.Holds :=
  (law.mem_find_iff cases Enumeration.unit fault).1 found

theorem broken : ¬ law.Consistent := by
  intro consistent
  have noClash := consistent witness abroadRule officialRule witnessed.1 witnessed.2.1
  rw [witnessed.2.2] at noClash
  contradiction

theorem unsound : ¬ law.Sound := fault.unsound witnessed

/-- 두 ‘불구하고’는 서로를 가리키지 않으므로 명시 우선 조항은 없다.
제218조의26제1항은 2011.7.28. 개정, 제268조제3항은 2014.2.13. 신설이다. 제268조제3항을 신설할 때
기존의 국외범 특례를 두고 직무 관련 공무원 범죄의 시효를 다시 정했다고 읽어, 이 사례에서만
뒤의 항이 앞의 항에 신법으로 앞선다고 본다. -/
def precedence : Precedence law where
  comparable := fun _ later earlier => later = officialRule ∧ earlier = abroadRule
  applicableDate := fun _ i => if i = abroadRule then some 20110728 else some 20140213

private theorem indexCases (i : law.RuleId) : i = abroadRule ∨ i = officialRule := by
  have bound : i.val < 2 := i.isLt
  have cases : i.val = abroadRule.val ∨ i.val = officialRule.val := by
    change i.val = 0 ∨ i.val = 1
    omega
  exact cases.imp Fin.ext Fin.ext

private theorem noExpress (c : Case) (i j : law.RuleId) : ¬ precedence.Express c i j :=
  fun ⟨_, _, _, clauseMem, _⟩ => List.not_mem_nil clauseMem

private theorem noExpressChain (c : Case) (i j : law.RuleId) :
    ¬ Relation.TransGen (precedence.Express c) i j := by
  intro chain
  cases chain with
  | single h => exact noExpress c _ _ h
  | tail _ h => exact noExpress c _ _ h

private theorem prefers_only (i j : law.RuleId) (h : precedence.Prefers .lexPosterior witness i j) :
    i = officialRule ∧ j = abroadRule := by
  rcases h with express | ⟨_, _, _, _, later⟩
  · exact (noExpress _ _ _ express).elim
  · exact later.1

private theorem officialWins : precedence.Prefers .lexPosterior witness officialRule abroadRule := by
  refine Or.inr ⟨witnessed.2.1, witnessed.1, Or.inr (by decide +kernel), ?_, ⟨rfl, rfl⟩, ?_⟩
  · rintro (chain | chain) <;> exact noExpressChain _ _ _ chain
  · exact ⟨20110728, 20140213, rfl, rfl, by decide⟩

private theorem officialSurvives : precedence.Survives .lexPosterior witness officialRule :=
  ⟨witnessed.2.1, fun j h => by
    have := (prefers_only j officialRule h).2
    exact absurd (congrArg Fin.val this) (by decide)⟩

private theorem onlyOfficialSurvives (i : law.RuleId)
    (h : precedence.Survives .lexPosterior witness i) : i = officialRule := by
  rcases indexCases i with rfl | rfl
  · exact (h.2 officialRule officialWins).elim
  · rfl

theorem cure : precedence.Cures .lexPosterior fault := by
  refine ⟨witnessed, ?_, ⟨officialRule, officialSurvives⟩, ?_⟩
  · refine precedence.admissibleAt_of_rank (fun i => if i = officialRule then 0 else 1) ?_
    intro i j h
    obtain ⟨rfl, rfl⟩ := prefers_only i j h
    decide
  · intro i j hi hj
    rw [onlyOfficialSurvives i hi, onlyOfficialSurvives j hj]
    decide

/-- 신법 우선으로 10년이 남아 충돌이 풀리므로 문안의 결함이다. -/
theorem drafting : precedence.grade ⟨fault, witnessed⟩ = .drafting :=
  (precedence.drafting_iff ⟨fault, witnessed⟩).2 ⟨.lexPosterior, cure⟩

end KrLaw.Sound.Faults.FR00573
