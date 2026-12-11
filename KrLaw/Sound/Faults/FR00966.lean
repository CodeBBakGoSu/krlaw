import KrLaw.Sound.Search
import KrLaw.Sound.Resolution

namespace KrLaw.Sound.Faults.FR00966

/-!
국가통합교통체계효율화법 (법령ID 001968) 제18조제1항·제2항, 제19조제1항.
제18조제1항의 괄호는 「사회기반시설에 대한 민간투자법」에 따른 사업시행자(제안자 포함)만을
“교통시설개발사업 시행자”라 부르고, 제18조제2항도 “공공기관의 장 및 교통시설개발사업 시행자”로
둘을 나눈다. 민간투자법의 사업시행자와 제안자는 언제나 민간투자사업을 하므로, 제19조제1항 본문
(국토교통부장관 등에게 제출)은 단서(주무관청에 제출)에 모두 넘어가고 적용되는 사례가 없다.
공공기관의 장이 마친 평가서를 제출하라는 규정도 없다.

시행령 제19조제2항(`data/decree/002624.json`)도 “교통시설개발사업 시행자는 법 제19조제1항에 따라
타당성 평가서 20부와” 로 같은 주체만 정하고 공공기관의 장을 더하지 않는다. 괄호가 공공기관의
장까지 덮는다고 읽으면 이 결함은 없어진다.
-/

/-- 제18조제1항에 따라 타당성 평가를 마친 한 주체와 그 사업에 관한 사례. -/
structure Case where
  /-- 평가 주체가 공공기관의 장이다. -/
  publicHead : Bool
  /-- 그 사업이 「사회기반시설에 대한 민간투자법」에 따른 민간투자사업이다. -/
  privateInvestment : Bool
  deriving DecidableEq

def cases : Enumeration Case where
  values := (Enumeration.bools 2).values.map fun flags => ⟨flags 0, flags 1⟩
  complete c := by
    obtain ⟨a, b⟩ := c
    let flags : Fin 2 → Bool := Fin.cases a (fun _ => b)
    exact List.mem_map.mpr ⟨flags, (Enumeration.bools 2).complete flags, rfl⟩

/-- “「사회기반시설에 대한 민간투자법」에 따른 사업시행자(같은 법 제9조제1항에 따라 사업을 제안한 자를 포함한다. 이하 "교통시설개발사업 시행자"라 한다)”.
공공기관의 장이 아니면서 민간투자사업을 시행하거나 제안하는 자다. -/
def implementer (c : Case) : Bool := !c.publicHead && c.privateInvestment

/-- “교통시설개발사업 시행자는 제18조제1항에 따라 공공교통시설 개발사업의 타당성 평가를 하였을 때에는 대통령령으로 정하는 바에 따라 그 사업의 타당성 평가서(이하 "타당성 평가서"라 한다)를 작성하여 평가가 완료된 즉시 국토교통부장관 및 해양수산부장관(해양수산부장관은 항만에 대한 공공교통시설 개발사업인 경우에만 해당한다. 이하 제4항에서 같다)에게 제출하여야 한다.” 단서가 민간투자사업을 가져가므로 그 밖의 사업에 적용된다. -/
def r1 : Rule Case Norm where
  cite := "국가통합교통체계효율화법 제19조제1항 본문"
  words := "교통시설개발사업 시행자는 제18조제1항에 따라 공공교통시설 개발사업의 타당성 평가를 하였을 때에는 대통령령으로 정하는 바에 따라 그 사업의 타당성 평가서(이하 \"타당성 평가서\"라 한다)를 작성하여 평가가 완료된 즉시 국토교통부장관 및 해양수산부장관(해양수산부장관은 항만에 대한 공공교통시설 개발사업인 경우에만 해당한다. 이하 제4항에서 같다)에게 제출하여야 한다."
  condition c := implementer c && !c.privateInvestment
  outcome := fun _ => .must

/-- “다만, 「사회기반시설에 대한 민간투자법」에 따른 민간투자사업의 경우에는 같은 법 제2조제4호에 따른 주무관청에 타당성 평가서(사업계획서나 제안서를 포함한다)를 제출하여야 한다.” -/
def r2 : Rule Case Norm where
  cite := "국가통합교통체계효율화법 제19조제1항 단서"
  words := "다만, 「사회기반시설에 대한 민간투자법」에 따른 민간투자사업의 경우에는 같은 법 제2조제4호에 따른 주무관청에 타당성 평가서(사업계획서나 제안서를 포함한다)를 제출하여야 한다."
  condition c := implementer c && c.privateInvestment
  outcome := fun _ => .must

/-- 이 결함은 본문의 적용 가능성만 다루며, 공공기관의 장의 제출 의무가 비어 있다는 빈틈은 주장하지 않는다. -/
def law : Law Case Norm Unit where
  rules := [r1, r2]
  clash := Norm.clash
  domain := fun _ => false

def mainRule : law.RuleId := ⟨0, by decide +kernel⟩

def fault : Fault law := .deadRule mainRule

/-- `law.find`가 네 사례를 모두 검사해 본문이 적용되는 사례가 없음을 찾는다. -/
theorem found : fault ∈ law.find cases Enumeration.unit := by decide +kernel

theorem witnessed : fault.Holds := (law.mem_find_iff cases Enumeration.unit fault).1 found

theorem broken : ¬ law.Live := by
  intro live
  obtain ⟨c, applies⟩ := live mainRule
  exact witnessed c applies

theorem unsound : ¬ law.Sound := fault.unsound witnessed

/-- 우선 적용은 이미 적용되는 규칙의 순서를 정할 뿐 적용되지 않는 규칙을 살리지 못한다. -/
def precedence : Precedence law := {}

theorem genuine : precedence.grade ⟨fault, witnessed⟩ = .genuine :=
  (precedence.genuine_iff ⟨fault, witnessed⟩).2 fun _ cure => cure.2

end KrLaw.Sound.Faults.FR00966
