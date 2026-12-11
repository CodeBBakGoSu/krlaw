import KrLaw.Sound.Search
import KrLaw.Sound.Resolution

namespace KrLaw.Sound.Faults.FR00948

/-!
도로법 (법령ID 001821) 제106조제1항제3호·제2항.
제106조제1항은 허가ㆍ승인으로 생긴 권리ㆍ의무를 “다음 각 호의 구분에 따른 자가 승계한다”고 하고,
법인이 분할ㆍ합병한 경우의 승계인은 “분할ㆍ합병 후 존속하는 법인이나 합병에 따라 새로 설립되는
법인”뿐이다. 허가를 가진 법인이 소멸하면서 단순분할로 새 회사를 세우면 존속하는 법인도, 합병으로
설립되는 법인도 없어 승계인이 정해지지 않는다. 「상법」 제530조의10의 일반 승계 규정이 공법상 허가에도
미치는지는 이 모델 밖이다.
-/

/-- 도로법상 허가 또는 승인을 가진 법인의 분할ㆍ합병에 관한 사례. -/
structure Case where
  /-- 그 조직 변경이 합병(분할합병 포함)이다. 아니면 단순분할이다. -/
  merger : Bool
  /-- 분할ㆍ합병 뒤에도 존속하는 법인(분할회사, 흡수하는 회사 등)이 있다. -/
  survivor : Bool
  /-- 분할ㆍ합병으로 새 법인이 설립된다. -/
  newCompany : Bool
  deriving DecidableEq

def cases : Enumeration Case where
  values := (Enumeration.bools 3).values.map fun flags => ⟨flags 0, flags 1, flags 2⟩
  complete c := by
    obtain ⟨a, b, d⟩ := c
    let flags : Fin 3 → Bool := Fin.cases a (Fin.cases b (fun _ => d))
    exact List.mem_map.mpr ⟨flags, (Enumeration.bools 3).complete flags, rfl⟩

/-- 제106조제1항제3호가 정하는 승계인. -/
inductive Successor where
  | surviving
  | newByMerger
  deriving DecidableEq

/-- “3. 이 법에 따른 허가 또는 승인으로 발생한 권리나 의무를 가진 법인이 분할ㆍ합병한 경우: 분할ㆍ합병 후 존속하는 법인이나 합병에 따라 새로 설립되는 법인” 중 존속하는 법인. -/
def r1 : Rule Case Successor where
  cite := "도로법 제106조제1항제3호"
  words := "3. 이 법에 따른 허가 또는 승인으로 발생한 권리나 의무를 가진 법인이 분할ㆍ합병한 경우: 분할ㆍ합병 후 존속하는 법인이나 합병에 따라 새로 설립되는 법인"
  condition := Case.survivor
  outcome := fun _ => .surviving

/-- 같은 호 중 합병에 따라 새로 설립되는 법인. -/
def r2 : Rule Case Successor where
  cite := "도로법 제106조제1항제3호"
  words := "합병에 따라 새로 설립되는 법인"
  condition c := c.merger && c.newCompany
  outcome := fun _ => .newByMerger

/-- “이 법에 따른 허가 또는 승인을 받은 자의 사망, 그 지위의 양도, 합병이나 분할 등의 사유가 있으면 이 법에 따른 허가 또는 승인으로 인하여 발생한 권리ㆍ의무는 다음 각 호의 구분에 따른 자가 승계한다.”
그 결과를 넘겨받을 법인이 하나라도 있는 분할ㆍ합병에서는 승계인이 정해져야 한다. -/
def law : Law Case Successor Unit where
  rules := [r1, r2]
  clash := fun _ _ => false
  domain c := c.survivor || c.newCompany

/-- 허가를 가진 법인이 소멸하면서 단순분할로 새 회사를 세운 경우. -/
def witness : Case := ⟨false, false, true⟩

def fault : Fault law := .gap witness

/-- `law.find`가 여덟 사례를 모두 검사해 이 빈틈을 찾는다. -/
theorem found : fault ∈ law.find cases Enumeration.unit := by decide +kernel

theorem witnessed : fault.Holds := (law.mem_find_iff cases Enumeration.unit fault).1 found

theorem broken : ¬ law.Complete := by
  intro complete
  obtain ⟨i, applies⟩ := complete witness witnessed.1
  exact witnessed.2 i applies

theorem unsound : ¬ law.Sound := fault.unsound witnessed

/-- 우선 적용은 적용되는 규칙이 없는 사례를 채우지 못한다. -/
def precedence : Precedence law := {}

theorem genuine : precedence.grade ⟨fault, witnessed⟩ = .genuine :=
  (precedence.genuine_iff ⟨fault, witnessed⟩).2 fun _ cure => cure.2

end KrLaw.Sound.Faults.FR00948
