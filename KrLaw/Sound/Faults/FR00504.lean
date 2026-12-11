import KrLaw.Sound.Resolution
import KrLaw.Sound.Search

namespace KrLaw.Sound.Faults.FR00504

/-!
변호사법 (법령ID 001708) 제8조제1항ㆍ제3항.
제3항은 “등록신청을 받은 날부터 3개월이 지날 때까지 등록을 하지 아니하거나 등록을 거부하지 아니할 때에는
등록이 된 것으로 본다.” ‘하지 아니하거나’는 둘 중 하나만 하지 않아도 된다는 뜻이므로,
3개월 안에 적법하게 등록을 거부해 등록하지 않은 사례도 ‘등록을 하지 아니’한 경우에 들어 등록이 의제된다.
제1항에 따른 거부와 제3항의 등록 의제가 한 사례에서 부딪친다. 의도는 ‘등록도 거부도 하지 아니할 때’로 보인다.
-/

structure Case where
  /-- 대한변호사협회가 3개월 안에 제1항에 따라 등록을 거부했다. -/
  refused : Bool
  /-- 3개월 안에 등록을 했다. -/
  registered : Bool
  /-- 등록신청을 받은 날부터 3개월이 지났다. -/
  threeMonthsPassed : Bool
  deriving DecidableEq

def cases : Enumeration Case where
  values := (Enumeration.bools 3).values.map fun f => ⟨f 0, f 1, f 2⟩
  complete c := by
    obtain ⟨a, b, d⟩ := c
    let f : Fin 3 → Bool := Fin.cases a (Fin.cases b (fun _ => d))
    exact List.mem_map.mpr ⟨f, (Enumeration.bools 3).complete f, rfl⟩

/-- 결과는 신청인이 변호사로 등록된 상태인지다. -/
def r1 : Rule Case Bool where
  cite := "변호사법 제8조제1항"
  words := "대한변호사협회는 제7조제2항에 따라 등록을 신청한 자가 다음 각 호의 어느 하나에 해당하면 제9조에 따른 등록심사위원회의 의결을 거쳐 등록을 거부할 수 있다."
  condition := fun c => c.refused
  outcome := fun _ => false

def r2 : Rule Case Bool where
  cite := "변호사법 제8조제3항"
  words := "대한변호사협회가 제7조제2항에 따른 등록신청을 받은 날부터 3개월이 지날 때까지 등록을 하지 아니하거나 등록을 거부하지 아니할 때에는 등록이 된 것으로 본다."
  condition := fun c => c.threeMonthsPassed && (!c.registered || !c.refused)
  outcome := fun _ => true

def law : Law Case Bool Unit where
  rules := [r1, r2]
  clash := (· != ·)
  domain := fun c => c.refused

def refusal : law.RuleId := ⟨0, by decide +kernel⟩
def deemed : law.RuleId := ⟨1, by decide +kernel⟩

/-- 3개월 안에 거부했고 등록하지 않았으며 3개월이 지난 사례. -/
def witness : Case := ⟨true, false, true⟩

def fault : Fault law := .contradiction witness refusal deemed

theorem found : fault ∈ law.find cases Enumeration.unit := by decide +kernel

theorem witnessed : fault.Holds :=
  (law.mem_find_iff cases Enumeration.unit fault).1 found

theorem broken : ¬ law.Consistent := by
  intro consistent
  have noClash := consistent witness refusal deemed witnessed.1 witnessed.2.1
  rw [witnessed.2.2] at noClash
  contradiction

theorem unsound : ¬ law.Sound := fault.unsound witnessed

/-- 제3항에는 제1항에 대한 ‘불구하고’나 단서가 없고 두 항은 같은 날 같은 조에 있다. -/
def precedence : Precedence law := {}

private theorem indexCases (i : law.RuleId) : i = refusal ∨ i = deemed := by
  have bound : i.val < 2 := i.isLt
  have cases : i.val = refusal.val ∨ i.val = deemed.val := by
    change i.val = 0 ∨ i.val = 1
    omega
  exact cases.imp Fin.ext Fin.ext

private theorem noSpecificity (i j : law.RuleId) : ¬ law.MoreSpecific i j := by
  rcases indexCases i with rfl | rfl <;> rcases indexCases j with rfl | rfl
  · exact law.not_moreSpecific_of_same_coverage fun _ => Iff.rfl
  · intro narrower
    have impossible := narrower.1 ⟨true, false, false⟩ rfl
    change false = true at impossible
    cases impossible
  · intro narrower
    have impossible := narrower.1 ⟨false, false, true⟩ rfl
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
    ⟨⟨witnessed.1, fun i => noPreference canon i refusal⟩,
      ⟨witnessed.2.1, fun i => noPreference canon i deemed⟩⟩

end KrLaw.Sound.Faults.FR00504
