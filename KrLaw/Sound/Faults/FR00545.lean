import KrLaw.Sound.Resolution
import KrLaw.Sound.Search

namespace KrLaw.Sound.Faults.FR00545

/-!
공직선거법 (법령ID 001725) 제190조제1항. 의원정수가 2명 이상인 지역구자치구ㆍ시ㆍ군의원선거에서
당선인은 “유효투표의 다수를 얻은 자 순으로 의원정수에 이르는 자”이고, 단서는
“최고득표자가 2인 이상인 때에는 연장자순에 의하여 당선인을 결정한다”고만 정한다.
예컨대 3석에 10ㆍ8ㆍ6ㆍ6표가 나오면 마지막 의석에서 동수가 생기는데 득표 순으로는 셋째를 정할 수 없고,
최고득표자는 한 명뿐이라 단서도 닿지 않는다. 단서의 ‘최고득표자’를 남은 의석마다의 최고득표자로 읽으면
메울 수 있으나 그 확장은 문언에 없다.
-/

structure Case where
  /-- 마지막 의석의 경계에서 득표가 같은 후보자가 있어 득표 순으로 의원정수에 이르는 자가 정해지지 않는다. -/
  cutoffTied : Bool
  /-- 최고득표자가 2인 이상이다. -/
  topTied : Bool
  deriving DecidableEq

def cases : Enumeration Case where
  values := (Enumeration.bools 2).values.map fun f => ⟨f 0, f 1⟩
  complete c := by
    obtain ⟨a, b⟩ := c
    let f : Fin 2 → Bool := Fin.cases a (fun _ => b)
    exact List.mem_map.mpr ⟨f, (Enumeration.bools 2).complete f, rfl⟩

/-- 결과는 당선인 결정 방법이다. -/
inductive Method where
  | byVotes
  | byAge
  deriving DecidableEq

/-- 본문: 득표 순으로 의원정수에 이르는 자가 정해지는 경우. -/
def r1 : Rule Case Method where
  cite := "공직선거법 제190조제1항 본문"
  words := "유효투표의 다수를 얻은 자 순으로 의원정수에 이르는 자를 말한다."
  condition := fun c => !c.cutoffTied
  outcome := fun _ => .byVotes

/-- 단서: 최고득표자가 2인 이상인 경우. -/
def r2 : Rule Case Method where
  cite := "공직선거법 제190조제1항 단서"
  words := "다만, 최고득표자가 2인 이상인 때에는 연장자순에 의하여 당선인을 결정한다."
  condition := fun c => c.topTied
  outcome := fun _ => .byAge

/-- 두 방법은 동시에 적용되면 단서가 본문을 바꾸는 관계이므로 여기서는 충돌로 세지 않는다. -/
def law : Law Case Method Unit where
  rules := [r1, r2]
  clash := fun _ _ => false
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

end KrLaw.Sound.Faults.FR00545
