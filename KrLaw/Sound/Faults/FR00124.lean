import KrLaw.Sound.Search
import KrLaw.Sound.Resolution

namespace KrLaw.Sound.Faults.FR00124

/-!
관세법 제87조제1항·제2항·제4항 (`data/api/001556.json`). 게시 결과는 제77조제2항을 가리키지만
검토표의 R00124는 제87조제4항의 변경일을 다룬다.
-/

/-- 관세청장이 제87조제1항에 따라 품목분류를 변경한 사례. 제2항 본문에 따라 신청인이 있으면
통지하고, 단서에 해당하지 않으면 고시 또는 공표한다고 본다. -/
structure Case where
  /-- 제86조에 따른 신청인이 있다. 제1항의 “그 밖에 관세청장이 직권으로 한 품목분류를 변경하여야 할
  부득이한 사유가 생겼을 경우”처럼 신청인이 없는 변경도 있다. -/
  hasApplicant : Bool
  /-- 제2항 단서에 따라 고시 또는 공표하지 아니하였다. -/
  notPublished : Bool
  deriving DecidableEq

def cases : Enumeration Case where
  values := [false, true].flatMap fun a => [false, true].map fun b => ⟨a, b⟩
  complete c := by cases c with | mk a b => cases a <;> cases b <;> decide

/-- “신청인이 변경 내용을 통지받은 날과 변경 내용의 고시 또는 공표일 중 빠른 날(이하 "변경일"이라 한다)부터
변경된 품목분류를 적용한다.” 두 날 중 하나라도 있어야 변경일이 정해진다. -/
def r1 : Rule Case Unit where
  cite := "관세법 제87조제4항"
  words := "제1항 및 제3항에 따라 품목분류가 변경된 경우에는 제86조에 따른 신청인이 변경 내용을 통지받은 날과 변경 내용의 고시 또는 공표일 중 빠른 날(이하 \"변경일\"이라 한다)부터 변경된 품목분류를 적용한다."
  condition c := c.hasApplicant || !c.notPublished
  outcome _ := ()

/-- 제1항에 따라 변경된 모든 품목분류에는 적용을 시작할 날이 있어야 한다.
제2항 단서: “고시 또는 공표하는 것이 적당하지 아니하다고 인정되는 물품에 대해서는 고시 또는 공표하지 아니할 수 있다.” -/
def law : Law Case Unit Unit where
  rules := [r1]
  clash _ _ := false
  domain _ := true

/-- 신청인이 없는 직권 변경을 공표하지 않은 경우. -/
def witness : Case := ⟨false, true⟩

def fault : Fault law := .gap witness

theorem found : fault ∈ law.find cases Enumeration.unit := by decide +kernel

theorem witnessed : fault.Holds :=
  (law.mem_find_iff cases Enumeration.unit fault).1 found

theorem broken : ¬ law.Complete := by
  intro complete
  obtain ⟨i, applies⟩ := complete witness rfl
  exact witnessed.2 i applies

theorem unsound : ¬ law.Sound := fault.unsound witnessed

/-- 제87조에는 이 사례의 변경일을 대신 정하는 우선 규정이 없다. 우선 적용은 빈틈을 메우지 않는다. -/
def precedence : Precedence law := {}

theorem genuine : precedence.grade ⟨fault, witnessed⟩ = .genuine :=
  (precedence.genuine_iff ⟨fault, witnessed⟩).2 fun _ cure => cure.2

end KrLaw.Sound.Faults.FR00124
