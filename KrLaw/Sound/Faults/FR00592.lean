import KrLaw.Sound.Resolution
import KrLaw.Sound.Search

namespace KrLaw.Sound.Faults.FR00592

/-!
항만법 (법령ID 001737) 제60조제1항, 제15조제1항, 제16조제1항, 제61조제1항.
제60조제1항은 항만배후단지개발사업으로 개발된 토지의 귀속에 제15조제1항을 준용하므로 토지는
“준공과 동시에 국가 또는 시ㆍ도에 귀속된다.” 비관리청의 항만개발사업에 관한 제16조제1항은
“국가 또는 시ㆍ도가 취득한 토지” 모두에 매도청구를 허용하지만, 항만배후단지에 관한 제61조제1항은
“국가가 취득한 토지”만 정한다. 시ㆍ도에 귀속된 항만배후단지 토지의 매도청구에는 어느 규칙도 답하지 않는다.
위임받은 항만법 시행령 제63조는 “"대통령령으로 정하는 토지"란 제55조제1항제8호에 따른 계획서에 항만배후단지개발사업의
목적을 달성하기 위한 매도청구에 관한 계획이 명시된 토지를 말한다.”고 정해 토지의 종류만 고르고 귀속 주체를 넓히지 않는다.
-/

structure Case where
  /-- 토지가 항만배후단지개발사업으로 개발되었다(아니면 비관리청의 항만개발사업). -/
  backland : Bool
  /-- 토지가 국가에 귀속되었다(아니면 시ㆍ도에 귀속). -/
  vestedInState : Bool
  deriving DecidableEq

def cases : Enumeration Case where
  values := (Enumeration.bools 2).values.map fun f => ⟨f 0, f 1⟩
  complete c := by
    obtain ⟨a, b⟩ := c
    let f : Fin 2 → Bool := Fin.cases a (fun _ => b)
    exact List.mem_map.mpr ⟨f, (Enumeration.bools 2).complete f, rfl⟩

/-- 모든 사례는 준공확인증명서 발급 후 1년 안에 대통령령으로 정하는 토지의 매도를 청구하는 경우다.
결과는 사업시행자(비관리청)의 매도청구에 대한 허용이다. -/
def r1 : Rule Case Norm where
  cite := "항만법 제16조제1항"
  words := "비관리청은 제12조제3항에 따른 준공확인증명서를 발급받은 날부터 1년 이내에 제15조제1항 본문에 따라 국가 또는 시ㆍ도가 취득한 토지 중 대통령령으로 정하는 토지의 매도를 청구할 수 있다."
  condition := fun c => !c.backland
  outcome := fun _ => .may

def r2 : Rule Case Norm where
  cite := "항만법 제61조제1항"
  words := "사업시행자는 제58조제2항에 따른 준공확인증명서를 발급받은 날부터 1년 이내에 제60조제1항에 따라 준용되는 제15조제1항 본문에 따라 국가가 취득한 토지 중 대통령령으로 정하는 토지의 매도를 청구할 수 있다."
  condition := fun c => c.backland && c.vestedInState
  outcome := fun _ => .may

/-- 제60조제1항이 제15조제1항을 준용해 국가와 시ㆍ도 귀속을 모두 받아들이므로 네 사례 모두 답이 필요하다.
“준공과 동시에 국가 또는 시ㆍ도에 귀속된다.” -/
def law : Law Case Norm Unit where
  rules := [r1, r2]
  clash := Norm.clash
  domain := fun _ => true

def witness : Case := ⟨true, false⟩

def fault : Fault law := .gap witness

theorem found : fault ∈ law.find cases Enumeration.unit := by decide +kernel

theorem witnessed : fault.Holds :=
  (law.mem_find_iff cases Enumeration.unit fault).1 found

theorem broken : ¬ law.Complete := by
  intro complete
  obtain ⟨i, applies⟩ := complete witness rfl
  exact witnessed.2 i applies

theorem unsound : ¬ law.Sound := fault.unsound witnessed

/-- 우선 적용은 적용되는 규칙이 없는 사례를 메우지 못한다. -/
def precedence : Precedence law := {}

theorem genuine : precedence.grade ⟨fault, witnessed⟩ = .genuine :=
  (precedence.genuine_iff ⟨fault, witnessed⟩).2 fun _ cure => cure.2

end KrLaw.Sound.Faults.FR00592
