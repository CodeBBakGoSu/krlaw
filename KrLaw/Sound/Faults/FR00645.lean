import KrLaw.Sound.Resolution
import KrLaw.Sound.Search

namespace KrLaw.Sound.Faults.FR00645

/-!
관광진흥법 (법령ID 001744) 제11조의2제1항·제2항.
제1항은 사기 등으로 “금고 이상의 실형을 선고받고 … 2년이 지나지 아니한 자 또는 형의 집행유예 기간 중에 있는 자”의
여행업 등록을 막고, 제2항 본문은 “여행업자가 제1항에 해당하면” 등록을 취소하게 한다.
제2항 단서는 법인의 임원이 그 사유에 해당할 때 3개월 안에 바꾸면 취소하지 않는다고 정한다.
제7조제1항 후단(“법인의 경우 그 임원 중에 … 있는 경우에도 또한 같다”)과 달리 제11조의2제1항에는
임원으로 넓히는 문장이 없다. 금고형과 집행유예는 자연인만 받으므로 법인 여행업자는 제1항에 해당할 수 없고,
본문이 적용되지 않는 법인에 대한 단서는 작동할 사례가 없다.
검토표는 최초 등록의 빈틈으로 적었으나, 등록 거부 사유가 없으면 등록이 되므로 빈틈이 아니라
단서가 죽은 규칙이라는 형태로 확인된다.
-/

structure Case where
  /-- 여행업자가 법인이다. -/
  corporation : Bool
  /-- 여행업자 본인이 제1항의 형을 받아 그 기간 중에 있다. 금고형ㆍ집행유예는 자연인만 받는다. -/
  selfSentenced : Bool
  /-- 법인의 임원 중에 제1항의 사유에 해당하는 자가 있다. -/
  officerSentenced : Bool
  /-- 3개월 이내에 그 임원을 바꾸어 임명했다. -/
  replacedInTime : Bool
  deriving DecidableEq

def cases : Enumeration Case where
  values := (Enumeration.bools 4).values.map fun f => ⟨f 0, f 1, f 2, f 3⟩
  complete c := by
    obtain ⟨a, b, d, e⟩ := c
    let f : Fin 4 → Bool := Fin.cases a (Fin.cases b (Fin.cases d (fun _ => e)))
    exact List.mem_map.mpr ⟨f, (Enumeration.bools 4).complete f, rfl⟩

/-- 여행업자가 제1항에 해당한다. 법인은 금고형이나 집행유예를 받을 수 없으므로 자연인일 때만 성립한다.
“금고 이상의 실형을 선고받고 그 집행이 끝나거나(집행이 끝난 것으로 보는 경우를 포함한다) 집행을 받지 아니하기로 확정된 후 2년이 지나지 아니한 자 또는 형의 집행유예 기간 중에 있는 자는 여행업의 등록을 할 수 없다.” -/
def underParagraph1 (c : Case) : Bool := c.selfSentenced && !c.corporation

/-- 제2항 본문: 등록 취소 의무. -/
def r1 : Rule Case Norm where
  cite := "관광진흥법 제11조의2제2항 본문"
  words := "특별자치시장ㆍ특별자치도지사ㆍ시장ㆍ군수ㆍ구청장은 여행업자가 제1항에 해당하면 3개월 이내에 그 등록을 취소하여야 한다."
  condition := underParagraph1
  outcome := fun _ => .must

/-- 제2항 단서: 본문이 적용되는 사례 가운데 법인 임원을 바꾼 경우 취소 의무를 면한다. -/
def r2 : Rule Case Norm where
  cite := "관광진흥법 제11조의2제2항 단서"
  words := "다만, 법인의 임원 중 그 사유에 해당하는 자가 있는 경우 3개월 이내에 그 임원을 바꾸어 임명한 때에는 그러하지 아니하다."
  condition := fun c => underParagraph1 c && c.corporation && c.officerSentenced && c.replacedInTime
  outcome := fun _ => .need

def law : Law Case Norm Unit where
  rules := [r1, r2]
  clash := Norm.clash
  domain := underParagraph1

def proviso : law.RuleId := ⟨1, by decide +kernel⟩

def fault : Fault law := .deadRule proviso

theorem found : fault ∈ law.find cases Enumeration.unit := by decide +kernel

theorem witnessed : fault.Holds :=
  (law.mem_find_iff cases Enumeration.unit fault).1 found

theorem broken : ¬ law.Live := by
  intro live
  obtain ⟨c, applies⟩ := live proviso
  exact witnessed c applies

theorem unsound : ¬ law.Sound := fault.unsound witnessed

/-- 우선 적용은 적용되지 않는 단서를 살리지 못한다. -/
def precedence : Precedence law := {}

theorem genuine : precedence.grade ⟨fault, witnessed⟩ = .genuine :=
  (precedence.genuine_iff ⟨fault, witnessed⟩).2 fun _ cure => cure.2

end KrLaw.Sound.Faults.FR00645
