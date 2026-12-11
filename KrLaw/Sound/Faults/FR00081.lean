import KrLaw.Sound.Search
import KrLaw.Sound.Resolution

namespace KrLaw.Sound.Faults.FR00081

/-!
자연재해대책법 제42조제1항·제42조의2 (`data/api/000959.json`).
대행자가 사업을 양도해 제42조에 따른 행정처분의 효과가 양수인에게 승계되는 사례에서
승계 기간의 기산점을 살핀다. 양수인이 선의를 증명한 경우(단서)는 범위에서 뺀다.
-/

/-- 종전 대행자에게 한 제42조제1항의 처분이 등록취소이면 `true`, 업무정지이면 `false`다.
제42조제1항: “그 등록을 취소하거나 6개월 이내의 기간을 정하여 업무의 전부 또는 일부의 정지를 명할 수 있다.”
기간을 정하는 것은 업무정지뿐이다. -/
abbrev Case := Bool

def revocation (c : Case) : Bool := c

/-- 승계 기간은 처분기간이 끝난 날부터 센다. 처분기간이 있는 처분은 업무정지다. -/
def r1 : Rule Case Unit where
  cite := "자연재해대책법 제42조의2 본문"
  words := "대행자가 사업을 양도하거나 사망한 경우 또는 대행자인 법인이 분할ㆍ합병한 경우에는 종전의 대행자에게 한 제42조에 따른 행정처분의 효과는 그 처분기간이 끝난 날부터 2년간 양수인이나 상속인 또는 분할ㆍ합병 후 존속하는 법인이나 분할ㆍ합병에 따라 설립되는 법인에 승계되며"
  condition c := !revocation c
  outcome _ := ()

/-- 제42조의2는 “제42조에 따른 행정처분의 효과”를 모두 승계 대상으로 삼으므로 두 처분 모두 기간이 정해져야 한다. -/
def law : Law Case Unit Unit where
  rules := [r1]
  clash _ _ := false
  domain _ := true

def fault : Fault law := .gap true

theorem found : fault ∈ law.find Enumeration.bool Enumeration.unit := by decide +kernel

theorem witnessed : fault.Holds :=
  (law.mem_find_iff Enumeration.bool Enumeration.unit fault).1 found

theorem broken : ¬ law.Complete := by
  intro complete
  obtain ⟨i, applies⟩ := complete true rfl
  exact witnessed.2 i applies

theorem unsound : ¬ law.Sound := fault.unsound witnessed

/-- 등록취소의 승계 기간을 따로 정하는 규정이 없다. 우선 적용은 빈틈을 메우지 않는다. -/
def precedence : Precedence law := {}

theorem genuine : precedence.grade ⟨fault, witnessed⟩ = .genuine :=
  (precedence.genuine_iff ⟨fault, witnessed⟩).2 fun _ cure => cure.2

end KrLaw.Sound.Faults.FR00081
