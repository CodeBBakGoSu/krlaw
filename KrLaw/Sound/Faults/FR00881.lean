import KrLaw.Sound.Search
import KrLaw.Sound.Resolution

namespace KrLaw.Sound.Faults.FR00881

/-!
감염병의 예방 및 관리에 관한 법률 (법령ID 001792) 제39조의3제1항 단서와 제2항.
제1항 단서는 의료기관을 감염병의심자 격리시설로 지정하지 못하게 한다. 그런데 의료기관은
바로 그 단서 때문에 “제1항에 따라 감염병의심자 격리시설로 지정되지 아니한 시설”이고, 제2항은
의심자가 대량으로 발생하면 그런 시설을 격리시설로 지정할 수 있다고 한다. 어느 쪽이 앞서는지
정하는 문구는 없다.
-/

/-- 시ㆍ도지사가 한 시설을 감염병의심자 격리시설로 지정하는 행위에 관한 사례. -/
structure Case where
  /-- 그 시설이 「의료법」 제3조에 따른 의료기관이다. -/
  medical : Bool
  /-- 감염병의심자가 대량으로 발생했거나 지정된 시설만으로 모두 수용하기 어렵다. -/
  emergency : Bool
  /-- 그 시설이 이미 제1항에 따라 감염병의심자 격리시설로 지정되어 있다. -/
  designated : Bool
  deriving DecidableEq

def cases : Enumeration Case where
  values := (Enumeration.bools 3).values.map fun flags => ⟨flags 0, flags 1, flags 2⟩
  complete c := by
    obtain ⟨a, b, d⟩ := c
    let flags : Fin 3 → Bool := Fin.cases a (Fin.cases b (fun _ => d))
    exact List.mem_map.mpr ⟨flags, (Enumeration.bools 3).complete flags, rfl⟩

/-- “다만, 「의료법」 제3조에 따른 의료기관은 감염병의심자 격리시설로 지정할 수 없다.” -/
def r1 : Rule Case Norm where
  cite := "감염병의 예방 및 관리에 관한 법률 제39조의3제1항 단서"
  words := "다만, 「의료법」 제3조에 따른 의료기관은 감염병의심자 격리시설로 지정할 수 없다."
  condition := Case.medical
  outcome := fun _ => .mustNot

/-- “질병관리청장 또는 시ㆍ도지사는 감염병의심자가 대량으로 발생하거나 제1항에 따라 지정된 감염병의심자 격리시설만으로 감염병의심자를 모두 수용하기 어려운 경우에는 제1항에 따라 감염병의심자 격리시설로 지정되지 아니한 시설을 일정기간 동안 감염병의심자 격리시설로 지정할 수 있다.” -/
def r2 : Rule Case Norm where
  cite := "감염병의 예방 및 관리에 관한 법률 제39조의3제2항"
  words := "질병관리청장 또는 시ㆍ도지사는 감염병의심자가 대량으로 발생하거나 제1항에 따라 지정된 감염병의심자 격리시설만으로 감염병의심자를 모두 수용하기 어려운 경우에는 제1항에 따라 감염병의심자 격리시설로 지정되지 아니한 시설을 일정기간 동안 감염병의심자 격리시설로 지정할 수 있다."
  condition c := c.emergency && !c.designated
  outcome := fun _ => .may

/-- 이 결함은 두 규칙의 충돌만 다루며 빈틈은 주장하지 않는다. -/
def law : Law Case Norm Unit where
  rules := [r1, r2]
  clash := Norm.clash
  domain := fun _ => false

def ban : law.RuleId := ⟨0, by decide +kernel⟩
def emergencyDesignation : law.RuleId := ⟨1, by decide +kernel⟩

/-- 의심자가 대량으로 발생했을 때 아직 지정되지 않은 병원. -/
def witness : Case := ⟨true, true, false⟩

def fault : Fault law := .contradiction witness ban emergencyDesignation

/-- `law.find`가 여덟 사례를 모두 검사해 이 충돌을 찾는다. -/
theorem found : fault ∈ law.find cases Enumeration.unit := by decide +kernel

theorem witnessed : fault.Holds := (law.mem_find_iff cases Enumeration.unit fault).1 found

theorem broken : ¬ law.Consistent := by
  intro consistent
  have ok := consistent witness ban emergencyDesignation witnessed.1 witnessed.2.1
  rw [witnessed.2.2] at ok
  contradiction

theorem unsound : ¬ law.Sound := fault.unsound witnessed

/-- 두 항 어디에도 한쪽을 앞세우는 문구(예: 제1항에도 불구하고)가 없고,
같은 조의 같은 판본이므로 신법 우선도 적용할 수 없다. -/
def precedence : Precedence law := {}

private theorem indexCases (i : law.RuleId) : i = ban ∨ i = emergencyDesignation := by
  have bound : i.val < 2 := i.isLt
  have cases : i.val = ban.val ∨ i.val = emergencyDesignation.val := by
    change i.val = 0 ∨ i.val = 1
    omega
  exact cases.imp Fin.ext Fin.ext

/-- 평상시의 의료기관과 대량 발생 때의 일반 시설이 있어 어느 규칙도 다른 규칙보다 좁지 않다. -/
private theorem noSpecificity (i j : law.RuleId) : ¬ law.MoreSpecific i j := by
  rcases indexCases i with rfl | rfl <;> rcases indexCases j with rfl | rfl
  · exact law.not_moreSpecific_of_same_coverage fun _ => Iff.rfl
  · intro narrower
    have impossible := narrower.1 ⟨true, false, false⟩ rfl
    change false = true at impossible
    cases impossible
  · intro narrower
    have impossible := narrower.1 ⟨false, true, false⟩ rfl
    change false = true at impossible
    cases impossible
  · exact law.not_moreSpecific_of_same_coverage fun _ => Iff.rfl

private theorem noPreference (canon : Canon) (i j : law.RuleId) :
    ¬ precedence.Prefers canon witness i j := by
  rintro (⟨_, _, _, clauseMem, _⟩ | ⟨_, _, _, _, order⟩)
  · exact List.not_mem_nil clauseMem
  · cases canon with
    | express => exact order
    | lexSpecialis => exact noSpecificity i j order.2
    | lexPosterior => exact order.1

theorem genuine : precedence.grade ⟨fault, witnessed⟩ = .genuine := by
  apply (precedence.genuine_iff ⟨fault, witnessed⟩).2
  intro canon cure
  exact precedence.cured_clash_cannot_survive cure
    ⟨⟨witnessed.1, fun i => noPreference canon i ban⟩,
      ⟨witnessed.2.1, fun i => noPreference canon i emergencyDesignation⟩⟩

end KrLaw.Sound.Faults.FR00881
