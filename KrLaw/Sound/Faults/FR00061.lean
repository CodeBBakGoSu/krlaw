import KrLaw.Sound.Search
import KrLaw.Sound.Resolution

namespace KrLaw.Sound.Faults.FR00061

/-!
보조금 관리에 관한 법률 제2조제4호·제7호, 제27조의2제1항 (`data/api/000729.json`)과
국가재정법 제6조제2항 (`data/api/010301.json`).
제27조의2제1항의 “중앙관서의 장으로부터 교부받은 보조금 또는 간접보조금”을 글자대로 읽는다.
-/

/-- 사업자가 같은 회계연도에 받은 급부금 하나. -/
structure Case where
  /-- 급부금을 교부한 자가 국가(중앙관서의 장)다. 제2조제7호: “"중앙관서의 장"이란 「국가재정법」 제6조제2항에
  따른 중앙관서의 장을 말한다.” 국가재정법 제6조제2항: “「헌법」 또는 「정부조직법」 그 밖의 법률에 따라 설치된
  중앙행정기관을 말한다.” -/
  grantedByState : Bool
  /-- 보조금을 재원으로 하여 상당한 반대급부 없이 그 교부 목적에 따라 다시 교부한 급부금이다. -/
  regranted : Bool
  /-- 같은 회계연도 총액이 10억원 이상이다. -/
  atLeastBillion : Bool
  deriving DecidableEq

def cases : Enumeration Case where
  values := [false, true].flatMap fun a => [false, true].flatMap fun b =>
    [false, true].map fun d => ⟨a, b, d⟩
  complete c := by
    cases c with | mk a b d => cases a <;> cases b <;> cases d <;> decide

/-- 제2조제4호: “"간접보조금"이란 국가 외의 자가 보조금을 재원(財源)의 전부 또는 일부로 하여 상당한
반대급부를 받지 아니하고 그 보조금의 교부 목적에 따라 다시 교부하는 급부금을 말한다.” -/
def indirectGrant (c : Case) : Bool := !c.grantedByState && c.regranted

/-- 중앙관서의 장으로부터 교부받았다. -/
def fromCentralHead (c : Case) : Bool := c.grantedByState

/-- 간접보조사업자가 중앙관서의 장으로부터 교부받은 간접보조금이 10억원 이상이면 감사보고서를 제출한다. -/
def r1 : Rule Case Norm where
  cite := "보조금 관리에 관한 법률 제27조의2제1항 본문(간접보조금 부분)"
  words := "같은 회계연도 중 중앙관서의 장으로부터 교부받은 보조금 또는 간접보조금의 총액이 10억원 이상인 보조사업자 또는 간접보조사업자"
  condition c := indirectGrant c && fromCentralHead c && c.atLeastBillion
  outcome _ := .must

/-- 같은 문구의 보조금 부분. 국가가 교부한 보조금이면 적용된다. -/
def r2 : Rule Case Norm where
  cite := "보조금 관리에 관한 법률 제27조의2제1항 본문(보조금 부분)"
  words := "보조금 또는 간접보조금을 교부한 중앙관서의 장에게 제출하여야 한다."
  condition c := !c.regranted && fromCentralHead c && c.atLeastBillion
  outcome _ := .must

def law : Law Case Norm Unit where
  rules := [r1, r2]
  clash := Norm.clash
  domain _ := false

def indirectBranch : law.RuleId := ⟨0, by decide +kernel⟩

def fault : Fault law := .deadRule indirectBranch

/-- 간접보조금을 교부한 자는 국가 외의 자이므로 중앙관서의 장으로부터 받은 간접보조금은 없다. -/
theorem neverApplies (c : Case) : ¬ law.Applies c indirectBranch := by
  intro applies
  change (indirectGrant c && fromCentralHead c && c.atLeastBillion) = true at applies
  cases c with
  | mk s r b => cases s <;> cases r <;> cases b <;> simp [indirectGrant, fromCentralHead] at applies

theorem witnessed : fault.Holds := neverApplies

theorem found : fault ∈ law.find cases Enumeration.unit := by decide +kernel

theorem broken : ¬ law.Live := by
  intro live
  obtain ⟨c, applies⟩ := live indirectBranch
  exact neverApplies c applies

theorem unsound : ¬ law.Sound := fault.unsound witnessed

/-- 적용되지 않는 규칙은 우선 적용으로 살아나지 않는다. -/
def precedence : Precedence law := {}

theorem genuine : precedence.grade ⟨fault, witnessed⟩ = .genuine :=
  (precedence.genuine_iff ⟨fault, witnessed⟩).2 fun _ cure => cure.2

end KrLaw.Sound.Faults.FR00061
