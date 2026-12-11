import KrLaw.Sound.Search
import KrLaw.Sound.Closure
import KrLaw.Sound.Resolution

namespace KrLaw.Sound.Faults.FR01416

/-!
지방세특례제한법 (법령ID 011178) 제36조의3제1항·제3항.
조문 제목은 “생애최초 주택 구입에 대한 취득세 감면”이다. 제1항은 본인과 배우자가
“주택을 소유한 사실이 없는 경우”의 취득을 감면하는데, 제3항은 이 말을 여섯 가지 경우로
“말한다”고 정의한다. 여섯 경우는 모두 주택이나 그 지분을 소유했던 사람에 관한 것이어서
한 번도 주택을 소유한 적이 없는 사람은 문언상 어느 호에도 들지 않는다.
감면은 법률에 정한 경우에만 받으므로 감면 규정이 적용되지 않는 사례에는 닫힌 기본값(감면 불가)을 붙인다.
-/

structure Case where
  /-- 제1항의 나머지 요건을 갖춘 취득이다: 대한민국 국민인 성년이 거주할 목적으로 취득당시가액 12억원 이하의
  주택을 유상거래로 2028년 12월 31일까지 취득한다. -/
  purchase : Bool
  /-- 본인과 배우자가 실제로 주택을 한 번도 소유한 적이 없다. -/
  neverOwned : Bool
  /-- 제3항제1호부터 제6호까지 중 어느 하나에 해당한다. -/
  listed : Bool
  deriving DecidableEq

def cases : Enumeration Case where
  values := (Enumeration.bools 3).values.map fun flags => ⟨flags 0, flags 1, flags 2⟩
  complete c := by
    obtain ⟨a, b, d⟩ := c
    let flags : Fin 3 → Bool := Fin.cases a (Fin.cases b (fun _ => d))
    exact List.mem_map.mpr ⟨flags, (Enumeration.bools 3).complete flags, rfl⟩

/-- 제1항 본문의 감면 요건. 제3항: “제1항에서 "주택을 소유한 사실이 없는 경우"란 다음 각 호의 어느 하나에 해당하는 경우를 말한다.”
따라서 이 요건은 제1항의 나머지 요건과 제3항 각 호 중 하나를 갖춘 경우에 충족된다. -/
def r1 : Rule Case Norm where
  cite := "지방세특례제한법 제36조의3제1항"
  words := "주택 취득일 현재 본인(대한민국 국민으로 한정한다) 및 배우자(「가족관계의 등록 등에 관한 법률」에 따른 가족관계등록부에서 혼인이 확인되는 외국인 배우자를 포함한다. 이하 이 조 및 제36조의5에서 같다)가 주택(「지방세법」 제11조제1항제8호에 따른 주택을 말한다. 이하 이 조에서 같다)을 소유한 사실이 없는 경우"
  condition c := c.purchase && c.listed
  outcome _ := .may

/-- 감면 여부를 정해야 하는 범위는 제1항의 나머지 요건을 갖춘 취득이다.
조문 제목이 밝힌 대상(생애최초 구입)인 무주택자에게 감면을 막는 결과는 목적에 어긋난다. -/
def law : Law Case Norm Unit where
  rules := [r1]
  clash := Norm.clash
  domain c := c.purchase
  purpose c o := !(c.purchase && c.neverOwned && o == .mustNot)

/-- 감면 규정이 적용되지 않으면 감면하지 않는다(닫힌 기본값). -/
def closed : Law Case Norm Unit := law.close .closedDefault

/-- 한 번도 주택을 소유한 적 없는 성년의 첫 주택 구입. -/
def witness : Case := ⟨true, true, false⟩

def fault : Fault closed := .inverted witness (law.residualId .closedDefault)

theorem uncovered : ∀ i, ¬ law.Applies witness i := by
  intro i h
  match i, h with
  | ⟨0, _⟩, h => exact Bool.false_ne_true h

theorem witnessed : fault.Holds :=
  law.closedDefault_inverted witness rfl uncovered (by decide +kernel)

theorem broken : ¬ closed.Faithful := fun faithful => by
  have h := faithful witness _ witnessed.1
  rw [witnessed.2] at h
  contradiction

theorem unsound : ¬ closed.Sound := fault.unsound witnessed

/-- 모든 예·아니오 사례를 검사해 무주택자 첫 구입에서 목적 위반을 찾는다. -/
theorem found : fault ∈ closed.find cases Enumeration.unit := by decide +kernel

/-- 제3항은 정의 규정이므로 감면 규정끼리의 우선 관계가 이 결과를 바꾸지 않는다. -/
def precedence : Precedence closed := {}

theorem genuine : precedence.grade ⟨fault, witnessed⟩ = .genuine := by
  apply (precedence.genuine_iff ⟨fault, witnessed⟩).2
  intro canon cure
  have survives : precedence.Survives canon witness (law.residualId .closedDefault) := by
    refine ⟨witnessed.1, fun j pref => ?_⟩
    rcases pref with ⟨_, _, _, mem, _⟩ | ⟨hj, _, clash, _⟩
    · exact List.not_mem_nil mem
    · match j, hj, clash with
      | ⟨0, _⟩, h, _ => exact Bool.false_ne_true h
      | ⟨1, _⟩, _, c => exact c.elim Bool.false_ne_true Bool.false_ne_true
  have ok := cure.2.2 _ survives
  rw [witnessed.2] at ok
  contradiction

end KrLaw.Sound.Faults.FR01416
