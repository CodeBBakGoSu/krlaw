import KrLaw.Sound.Resolution
import KrLaw.Sound.Search

namespace KrLaw.Sound.Faults.FR00500

/-!
출입국관리법 (법령ID 001707) 제93조의2제2항, 제93조의3제3호.
제93조의3제3호는 “제93조의2제2항 각 호의 어느 하나에 해당하는 죄를 범한 사람(영리를 목적으로 한 사람은 제외한다)”을
처벌한다. 제93조의2제2항의 죄는 “다음 각 호의 어느 하나에 해당하는 사람으로서 영리를 목적으로 한 사람”에게만
성립한다. 문언대로 그 죄를 범하면서 영리 목적이 없는 사람은 있을 수 없다.
실무처럼 ‘죄’를 각 호의 행위로 읽으면 이 갈래는 살아나지만, 그 독해는 문언 밖에 있다.
-/

/-- 행위자의 사정. -/
structure Case where
  /-- 제93조의2제2항 각 호의 행위(집단 불법입국 알선 등)를 했다. -/
  listedConduct : Bool
  /-- 영리를 목적으로 했다. -/
  forProfit : Bool
  deriving DecidableEq

def cases : Enumeration Case where
  values := (Enumeration.bools 2).values.map fun f => ⟨f 0, f 1⟩
  complete c := by
    obtain ⟨a, b⟩ := c
    let f : Fin 2 → Bool := Fin.cases a (fun _ => b)
    exact List.mem_map.mpr ⟨f, (Enumeration.bools 2).complete f, rfl⟩

/-- 제93조의2제2항의 죄가 성립한다.
“다음 각 호의 어느 하나에 해당하는 사람으로서 영리를 목적으로 한 사람은” -/
def crime93_2_2 (c : Case) : Bool := c.listedConduct && c.forProfit

/-- 제93조의2제2항: 7년 이하의 징역 또는 7천만원 이하의 벌금. -/
def r1 : Rule Case Norm where
  cite := "출입국관리법 제93조의2제2항"
  words := "다음 각 호의 어느 하나에 해당하는 사람으로서 영리를 목적으로 한 사람은 7년 이하의 징역 또는 7천만원 이하의 벌금에 처한다."
  condition := crime93_2_2
  outcome := fun _ => .must

/-- 제93조의3제3호: 그 죄를 범했으나 영리 목적이 없는 사람. -/
def r2 : Rule Case Norm where
  cite := "출입국관리법 제93조의3제3호"
  words := "3. 제93조의2제2항 각 호의 어느 하나에 해당하는 죄를 범한 사람(영리를 목적으로 한 사람은 제외한다)"
  condition := fun c => crime93_2_2 c && !c.forProfit
  outcome := fun _ => .must

def law : Law Case Norm Unit where
  rules := [r1, r2]
  clash := Norm.clash
  domain := crime93_2_2

def nonProfitBranch : law.RuleId := ⟨1, by decide +kernel⟩

def fault : Fault law := .deadRule nonProfitBranch

theorem found : fault ∈ law.find cases Enumeration.unit := by decide +kernel

theorem witnessed : fault.Holds :=
  (law.mem_find_iff cases Enumeration.unit fault).1 found

theorem broken : ¬ law.Live := by
  intro live
  obtain ⟨c, applies⟩ := live nonProfitBranch
  exact witnessed c applies

theorem unsound : ¬ law.Sound := fault.unsound witnessed

/-- 우선 적용은 적용되지 않는 갈래를 살리지 못한다. -/
def precedence : Precedence law := {}

theorem genuine : precedence.grade ⟨fault, witnessed⟩ = .genuine :=
  (precedence.genuine_iff ⟨fault, witnessed⟩).2 fun _ cure => cure.2

end KrLaw.Sound.Faults.FR00500
