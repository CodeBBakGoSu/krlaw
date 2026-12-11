import KrLaw.Sound.Search
import KrLaw.Sound.Resolution

namespace KrLaw.Sound.Faults.FR00183

/-!
법인세법 제98조의6제1항·제3항·제5항 (`data/api/001563.json`). 게시 결과는 제98조의3제5항을
가리키지만 검토표의 R00183은 제98조의6제5항의 경정청구 기간을 다룬다.
-/

/-- 실질귀속자가 제98조의6제5항에 따라 제한세율을 적용받으려고 경정을 청구하는 사례. -/
structure Case where
  /-- “제1항 및 제2항에 따라 적용받은 제한세율에 오류가 있”다. 이때 세액은 제3항이 아니라
  제1항·제2항의 절차에 따라 원천징수되었다. -/
  wrongTreatyRate : Bool
  /-- “제3항에 따라 제한세율을 적용받지 못한” 경우다. -/
  withheldUnderParagraph3 : Bool
  /-- 단서의 “「국세기본법」 제45조의2제2항 각 호의 어느 하나에 해당하는 사유가 발생하였을 때”다. -/
  laterGround : Bool
  deriving DecidableEq

def cases : Enumeration Case where
  values := [false, true].flatMap fun a => [false, true].flatMap fun b =>
    [false, true].map fun d => ⟨a, b, d⟩
  complete c := by
    cases c with | mk a b d => cases a <;> cases b <;> cases d <;> decide

/-- 본문의 청구기간은 제3항에 따라 원천징수된 날을 기준으로 정해진다. -/
def r1 : Rule Case Unit where
  cite := "법인세법 제98조의6제5항 본문"
  words := "실질귀속자 또는 원천징수의무자가 제3항에 따라 세액이 원천징수된 날이 속하는 달의 다음 달 11일부터 5년 이내에 대통령령으로 정하는 바에 따라 원천징수의무자의 납세지 관할 세무서장에게 경정을 청구할 수 있다."
  condition c := c.withheldUnderParagraph3
  outcome _ := ()

/-- 단서의 청구기간은 후발적 사유를 안 날을 기준으로 정해진다. -/
def r2 : Rule Case Unit where
  cite := "법인세법 제98조의6제5항 단서"
  words := "다만, 「국세기본법」 제45조의2제2항 각 호의 어느 하나에 해당하는 사유가 발생하였을 때에는 본문에도 불구하고 그 사유가 발생한 것을 안 날부터 3개월 이내에 경정을 청구할 수 있다."
  condition c := c.laterGround
  outcome _ := ()

/-- 제5항이 청구를 허용하는 두 경우에는 청구기간이 정해져야 한다:
“제1항 및 제2항에 따라 적용받은 제한세율에 오류가 있거나 제3항에 따라 제한세율을 적용받지 못한 실질귀속자가
제한세율을 적용받으려는 경우에는” -/
def law : Law Case Unit Unit where
  rules := [r1, r2]
  clash _ _ := false
  domain c := c.wrongTreatyRate || c.withheldUnderParagraph3

/-- 제1항에 따라 잘못된 제한세율로 원천징수되었고 후발적 사유는 없는 경우. -/
def witness : Case := ⟨true, false, false⟩

def fault : Fault law := .gap witness

theorem found : fault ∈ law.find cases Enumeration.unit := by decide +kernel

theorem witnessed : fault.Holds :=
  (law.mem_find_iff cases Enumeration.unit fault).1 found

theorem broken : ¬ law.Complete := by
  intro complete
  obtain ⟨i, applies⟩ := complete witness rfl
  exact witnessed.2 i applies

theorem unsound : ¬ law.Sound := fault.unsound witnessed

/-- 단서의 “본문에도 불구하고”는 두 기간이 겹칠 때의 순서이고, 빈틈은 우선 적용으로 메워지지 않는다. -/
def precedence : Precedence law := {}

theorem genuine : precedence.grade ⟨fault, witnessed⟩ = .genuine :=
  (precedence.genuine_iff ⟨fault, witnessed⟩).2 fun _ cure => cure.2

end KrLaw.Sound.Faults.FR00183
