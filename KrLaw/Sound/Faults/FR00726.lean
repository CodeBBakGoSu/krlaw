import KrLaw.Sound.Resolution
import KrLaw.Sound.Search

namespace KrLaw.Sound.Faults.FR00726

/-!
화물자동차 운수사업법 (법령ID 001748) 제26조제6항, 제70조제2항제12호.
제70조제2항제12호는 “제26조제1항, 제2항, 제4항 및 제6항의 준수사항을 위반한 운송주선사업자”에게
과태료를 부과한다. 그런데 제26조제6항은 운송주선사업자에게 지킬 일을 정하지 않고,
가맹사업자에 대한 주선을 제1항·제2항의 재계약·중개·대리로 “보지 아니한다”고만 정한다.
제7항이 국토교통부령에 맡기는 준수사항은 “제1항부터 제4항까지에서 규정한 사항 외에” 정하는 것이어서
제6항의 준수사항을 채우는 위임이 아니다.
-/

/-- 운송주선사업자가 운송가맹사업자에게 화물 운송을 주선했으면 `true`다. -/
abbrev Case := Bool

/-- 제26조제6항이 그 사례에서 운송주선사업자에게 지우는 준수사항.
“운송주선사업자가 운송가맹사업자에게 화물의 운송을 주선하는 행위는 제1항 및 제2항에 따른 재계약ㆍ중개 또는 대리로 보지 아니한다.”
이 문장은 의제 규정이므로 주선했든 하지 않았든 지킬 행위가 없다. -/
def paragraph6Duty (_ : Case) : Option Norm := none

/-- 준수사항이 있고 그것을 어겼을 때만 위반이다. 지킬 행위가 없으면 위반도 없다. -/
def violatesParagraph6 (c : Case) : Bool := (paragraph6Duty c).isSome

/-- “제26조제1항, 제2항, 제4항 및 제6항의 준수사항을 위반한 운송주선사업자” 가운데 제6항 갈래. -/
def r1 : Rule Case Norm where
  cite := "화물자동차 운수사업법 제70조제2항제12호"
  words := "제26조제1항, 제2항, 제4항 및 제6항의 준수사항을 위반한 운송주선사업자"
  condition := violatesParagraph6
  outcome := fun _ => .must

/-- 제26조제6항 자체: 가맹사업자에 대한 주선은 재계약ㆍ중개ㆍ대리로 보지 않는다. 이 효과는 금지가 아니라 허용 쪽이다. -/
def r2 : Rule Case Norm where
  cite := "화물자동차 운수사업법 제26조제6항"
  words := "운송주선사업자가 운송가맹사업자에게 화물의 운송을 주선하는 행위는 제1항 및 제2항에 따른 재계약ㆍ중개 또는 대리로 보지 아니한다."
  condition := id
  outcome := fun _ => .may

def law : Law Case Norm Unit where
  rules := [r1, r2]
  clash := Norm.clash
  -- 주선이 있었던 사례에서 제6항의 효과를 정한다.
  domain := id

def fineBranch : law.RuleId := ⟨0, by decide +kernel⟩

def fault : Fault law := .deadRule fineBranch

theorem found : fault ∈ law.find Enumeration.bool Enumeration.unit := by decide +kernel

theorem witnessed : fault.Holds :=
  (law.mem_find_iff Enumeration.bool Enumeration.unit fault).1 found

theorem broken : ¬ law.Live := by
  intro live
  obtain ⟨c, applies⟩ := live fineBranch
  exact witnessed c applies

theorem unsound : ¬ law.Sound := fault.unsound witnessed

/-- 우선 적용은 이미 적용되는 규칙의 순서만 정하므로 적용되지 않는 갈래를 살리지 못한다. -/
def precedence : Precedence law := {}

theorem genuine : precedence.grade ⟨fault, witnessed⟩ = .genuine :=
  (precedence.genuine_iff ⟨fault, witnessed⟩).2 fun _ cure => cure.2

end KrLaw.Sound.Faults.FR00726
