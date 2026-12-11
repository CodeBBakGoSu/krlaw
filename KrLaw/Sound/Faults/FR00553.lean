import KrLaw.Sound.Resolution
import KrLaw.Sound.Search

namespace KrLaw.Sound.Faults.FR00553

/-!
공직선거법 (법령ID 001725) 제218조제1항ㆍ제9항.
제9항은 종전 재외선거관리위원회의 “운영기간 중 또는 운영기간 만료 후 6개월 이내에” 다른 선거의 설치ㆍ운영기간이
시작되면 “제1항에도 불구하고” 새 위원회를 설치하지 않고 “운영 중인 재외선거관리위원회”를 다른 선거의 위원회로 본다.
만료 후 6개월 이내에 시작하는 경우에는 운영 중인 위원회가 없으므로 그렇게 볼 대상이 없고,
제9항이 제1항에 앞서므로 새로 설치할 수도 없다.
-/

structure Case where
  /-- 그 시점에 종전 재외선거관리위원회가 운영기간 중이다. -/
  operating : Bool
  /-- 종전 위원회의 운영기간이 끝난 뒤 6개월 이내다. -/
  withinSixMonthsAfter : Bool
  deriving DecidableEq

def cases : Enumeration Case where
  values := (Enumeration.bools 2).values.map fun f => ⟨f 0, f 1⟩
  complete c := by
    obtain ⟨a, b⟩ := c
    let f : Fin 2 → Bool := Fin.cases a (fun _ => b)
    exact List.mem_map.mpr ⟨f, (Enumeration.bools 2).complete f, rfl⟩

/-- 다른 선거의 재외선거관리위원회를 무엇으로 두는가. -/
inductive Committee where
  /-- 새로 설치해 운영한다. -/
  | fresh
  /-- 운영 중인 위원회를 그 선거의 위원회로 본다. -/
  | reused
  deriving DecidableEq

/-- 모든 사례는 대통령선거나 임기만료 국회의원선거의 설치ㆍ운영기간이 시작되는 경우다. -/
def r1 : Rule Case Committee where
  cite := "공직선거법 제218조제1항"
  words := "중앙선거관리위원회는 대통령선거와 임기만료에 따른 국회의원선거를 실시하는 때마다 선거일 전 180일부터 선거일 후 30일까지"
  condition := fun _ => true
  outcome := fun _ => .fresh

def r2 : Rule Case Committee where
  cite := "공직선거법 제218조제9항"
  words := "중앙선거관리위원회는 재외선거관리위원회의 운영기간 중 또는 운영기간 만료 후 6개월 이내에 다른 선거의 재외선거관리위원회 설치ㆍ운영기간이 시작되는 경우에는 제1항에도 불구하고 다른 선거의 재외선거관리위원회를 설치하지 아니하고, 운영 중인 재외선거관리위원회를 다른 선거의 재외선거관리위원회로 본다."
  condition := fun c => c.operating || c.withinSixMonthsAfter
  outcome := fun _ => .reused

/-- 새 설치와 재사용은 함께 할 수 없다. 재사용은 운영 중인 위원회가 있어야 실현된다. -/
def law : Law Case Committee Unit where
  rules := [r1, r2]
  clash a b := a != b
  domain := fun _ => true
  feasible := fun c outcome =>
    match outcome with
    | .reused => c.operating
    | .fresh => true

def establish : law.RuleId := ⟨0, by decide +kernel⟩
def reuse : law.RuleId := ⟨1, by decide +kernel⟩

/-- 종전 위원회가 만료된 뒤 두 달 만에 새 선거의 기간이 시작되는 사례. -/
def witness : Case := ⟨false, true⟩

def fault : Fault law := .unmeetableDuty witness reuse

theorem found : fault ∈ law.find cases Enumeration.unit := by decide +kernel

theorem witnessed : fault.Holds :=
  (law.mem_find_iff cases Enumeration.unit fault).1 found

theorem broken : ¬ law.Meetable := by
  intro meetable
  have ok := meetable witness reuse witnessed.1
  rw [witnessed.2] at ok
  contradiction

theorem unsound : ¬ law.Sound := fault.unsound witnessed

/-- “제1항에도 불구하고”: 제9항이 제1항에 앞선다. -/
def precedence : Precedence law where
  clauses := [{
    form := .notwithstanding
    rule := reuse
    reference := establish
    scope := fun _ => true
    cite := "공직선거법 제218조제9항"
    words := "제1항에도 불구하고"
    note := "제9항이 적용되는 모든 사례에서 제1항의 새 설치를 밀어낸다." }]

private theorem indexCases (i : law.RuleId) : i = establish ∨ i = reuse := by
  have bound : i.val < 2 := i.isLt
  have cases : i.val = establish.val ∨ i.val = reuse.val := by
    change i.val = 0 ∨ i.val = 1
    omega
  exact cases.imp Fin.ext Fin.ext

private theorem expressWinner {c : Case} {i j : law.RuleId} (h : precedence.Express c i j) :
    i = reuse ∧ j = establish := by
  obtain ⟨_, _, clause, clauseMem, _, hw, hl⟩ := h
  simp only [precedence, List.mem_singleton] at clauseMem
  subst clauseMem
  exact ⟨hw.symm, hl.symm⟩

/-- 어느 해석 원칙을 써도 제9항은 밀리지 않는다. -/
private theorem reuseSurvives (canon : Canon) : precedence.Survives canon witness reuse := by
  refine ⟨witnessed.1, fun j h => ?_⟩
  rcases h with express | ⟨hj, _, clash, neither, _⟩
  · exact absurd (congrArg Fin.val (expressWinner express).2) (by decide)
  · rcases indexCases j with rfl | rfl
    · apply neither
      refine Or.inr (.single ⟨witnessed.1, hj, ?_⟩)
      exact ⟨_, List.mem_singleton_self _, rfl, rfl, rfl⟩
    · rcases clash with h | h <;> exact absurd h (by decide)

/-- 우선 적용 뒤에도 남는 규칙이 실현될 수 없으므로 문안이 아니라 내용의 결함이다. -/
theorem genuine : precedence.grade ⟨fault, witnessed⟩ = .genuine := by
  apply (precedence.genuine_iff ⟨fault, witnessed⟩).2
  intro canon cure
  have ok := cure.2.2 reuse (reuseSurvives canon)
  rw [witnessed.2] at ok
  contradiction

end KrLaw.Sound.Faults.FR00553
