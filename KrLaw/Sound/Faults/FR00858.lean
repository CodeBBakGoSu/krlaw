import KrLaw.Sound.Search
import KrLaw.Sound.Resolution

namespace KrLaw.Sound.Faults.FR00858

/-!
의료법 (법령ID 001788) 제56조제1항. 금지의 수범자는 의료인등이 아닌 자이고, 괄호 정의는
의료광고를 의료인등이 정보를 소비자에게 알리는 행위로 정한다. 정의를 본문에 그대로 넣으면 의료인등이 아닌
사람이 의료인등으로서 광고해야 금지에 해당하므로, 금지가 적용되는 사람이 없다.
광고의 내용만을 정의로 보는 독해는 이 모델 밖이다.
-/

/-- 한 사람이 매체로 의료 정보를 알리는 행위에 관한 사례. -/
structure Case where
  /-- 광고하는 사람이 의료기관 개설자, 의료기관의 장 또는 의료인(“의료인등”)이다. -/
  medicalPerson : Bool
  /-- 신문ㆍ인터넷 등의 방법으로 의료행위, 의료기관 및 의료인등에 대한 정보를 소비자에게 알린다. -/
  publicizes : Bool
  deriving DecidableEq

def cases : Enumeration Case where
  values := (Enumeration.bools 2).values.map fun flags => ⟨flags 0, flags 1⟩
  complete c := by
    obtain ⟨a, b⟩ := c
    let flags : Fin 2 → Bool := Fin.cases a (fun _ => b)
    exact List.mem_map.mpr ⟨flags, (Enumeration.bools 2).complete flags, rfl⟩

/-- 괄호 정의: “의료인등이 신문ㆍ잡지ㆍ음성ㆍ음향ㆍ영상ㆍ인터넷ㆍ인쇄물ㆍ간판, 그 밖의 방법에 의하여 의료행위, 의료기관 및 의료인등에 대한 정보를 소비자에게 나타내거나 알리는 행위를 말한다.” -/
def medicalAd (c : Case) : Bool := c.medicalPerson && c.publicizes

/-- “의료기관 개설자, 의료기관의 장 또는 의료인(이하 "의료인등"이라 한다)이 아닌 자는 의료에 관한 광고(의료인등이 신문ㆍ잡지ㆍ음성ㆍ음향ㆍ영상ㆍ인터넷ㆍ인쇄물ㆍ간판, 그 밖의 방법에 의하여 의료행위, 의료기관 및 의료인등에 대한 정보를 소비자에게 나타내거나 알리는 행위를 말한다. 이하 "의료광고"라 한다)를 하지 못한다.” -/
def r1 : Rule Case Norm where
  cite := "의료법 제56조제1항"
  words := "의료기관 개설자, 의료기관의 장 또는 의료인(이하 \"의료인등\"이라 한다)이 아닌 자는 의료에 관한 광고(의료인등이 신문ㆍ잡지ㆍ음성ㆍ음향ㆍ영상ㆍ인터넷ㆍ인쇄물ㆍ간판, 그 밖의 방법에 의하여 의료행위, 의료기관 및 의료인등에 대한 정보를 소비자에게 나타내거나 알리는 행위를 말한다. 이하 \"의료광고\"라 한다)를 하지 못한다."
  condition c := !c.medicalPerson && medicalAd c
  outcome := fun _ => .mustNot

/-- 이 결함은 규칙의 적용 가능성만 다루며 빈틈은 주장하지 않는다. -/
def law : Law Case Norm Unit where
  rules := [r1]
  clash := Norm.clash
  domain := fun _ => false

def ban : law.RuleId := ⟨0, by decide +kernel⟩

def fault : Fault law := .deadRule ban

/-- `law.find`가 네 사례를 모두 검사해 금지가 적용되는 사례가 없음을 찾는다. -/
theorem found : fault ∈ law.find cases Enumeration.unit := by decide +kernel

theorem witnessed : fault.Holds := (law.mem_find_iff cases Enumeration.unit fault).1 found

theorem broken : ¬ law.Live := by
  intro live
  obtain ⟨c, applies⟩ := live ban
  exact witnessed c applies

theorem unsound : ¬ law.Sound := fault.unsound witnessed

/-- 우선 적용은 이미 적용되는 규칙의 순서를 정할 뿐 적용되지 않는 규칙을 살리지 못한다. -/
def precedence : Precedence law := {}

theorem genuine : precedence.grade ⟨fault, witnessed⟩ = .genuine :=
  (precedence.genuine_iff ⟨fault, witnessed⟩).2 fun _ cure => cure.2

end KrLaw.Sound.Faults.FR00858
