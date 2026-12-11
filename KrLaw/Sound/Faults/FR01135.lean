import KrLaw.Sound.Search
import KrLaw.Sound.Resolution

namespace KrLaw.Sound.Faults.FR01135

/-!
채무자 회생 및 파산에 관한 법률 (법령ID 009930) 제413조 단서와 제525조.
제525조는 “권리포기의 의사를 표시하지 아니하거나” “채권액을 증명하지 아니한 때” 별제권자를
최후배당에서 제외한다. 두 부정 조건이 ‘또는’으로 이어져 있어, 기간 안에 별제권 포기를
통지했지만 부족액을 증명하지 않은 별제권자도 제외된다. 제413조 단서는 포기한 채권액에 관하여
파산채권자로서 권리를 행사할 수 있다고 한다. 검토표는 이를 목적 위반으로 적었지만 두 조문의
결과가 직접 충돌하므로 모순으로 옮겼다.
-/

/-- 별제권자가 같은 채권액으로 최후배당에 참가하는 일에 관한 사례. -/
structure Case where
  /-- 최후배당의 배당제외기간 안에 파산관재인에게 별제권 포기의 의사를 표시했다. -/
  waived : Bool
  /-- 같은 기간 안에 별제권 행사로 변제받을 수 없었던 채권액을 증명했다. -/
  shortfallProven : Bool
  deriving DecidableEq

def cases : Enumeration Case where
  values := (Enumeration.bools 2).values.map fun flags => ⟨flags 0, flags 1⟩
  complete c := by
    obtain ⟨a, b⟩ := c
    let flags : Fin 2 → Bool := Fin.cases a (fun _ => b)
    exact List.mem_map.mpr ⟨flags, (Enumeration.bools 2).complete flags, rfl⟩

/-- “다만, 별제권을 포기한 채권액에 관하여 파산채권자로서 그 권리를 행사하는 것에 영향을 미치지 아니한다.” -/
def r1 : Rule Case Norm where
  cite := "채무자 회생 및 파산에 관한 법률 제413조 단서"
  words := "다만, 별제권을 포기한 채권액에 관하여 파산채권자로서 그 권리를 행사하는 것에 영향을 미치지 아니한다."
  condition := Case.waived
  outcome := fun _ => .may

/-- “별제권자가 최후의 배당에 관한 배당제외기간 안에 파산관재인에 대하여 그 권리포기의 의사를 표시하지 아니하거나 그 권리의 행사에 의하여 변제를 받을 수 없었던 채권액을 증명하지 아니한 때에는 배당에서 제외된다.” -/
def r2 : Rule Case Norm where
  cite := "채무자 회생 및 파산에 관한 법률 제525조"
  words := "별제권자가 최후의 배당에 관한 배당제외기간 안에 파산관재인에 대하여 그 권리포기의 의사를 표시하지 아니하거나 그 권리의 행사에 의하여 변제를 받을 수 없었던 채권액을 증명하지 아니한 때에는 배당에서 제외된다."
  condition c := !c.waived || !c.shortfallProven
  outcome := fun _ => .mustNot

/-- 이 결함은 두 규칙의 충돌만 다루며 빈틈은 주장하지 않는다. -/
def law : Law Case Norm Unit where
  rules := [r1, r2]
  clash := Norm.clash
  domain := fun _ => false

def waiverRight : law.RuleId := ⟨0, by decide +kernel⟩
def exclusion : law.RuleId := ⟨1, by decide +kernel⟩

/-- 별제권을 전부 포기했으므로 행사 후 부족액을 증명할 일이 없는 별제권자. -/
def witness : Case := ⟨true, false⟩

def fault : Fault law := .contradiction witness waiverRight exclusion

/-- `law.find`가 네 사례를 모두 검사해 이 충돌을 찾는다. -/
theorem found : fault ∈ law.find cases Enumeration.unit := by decide +kernel

theorem witnessed : fault.Holds := (law.mem_find_iff cases Enumeration.unit fault).1 found

theorem broken : ¬ law.Consistent := by
  intro consistent
  have ok := consistent witness waiverRight exclusion witnessed.1 witnessed.2.1
  rw [witnessed.2.2] at ok
  contradiction

theorem unsound : ¬ law.Sound := fault.unsound witnessed

/-- 제525조에는 제413조를 배제하는 문구가 없고, 같은 법 같은 판본이므로 신법 우선도 없다. -/
def precedence : Precedence law := {}

private theorem indexCases (i : law.RuleId) : i = waiverRight ∨ i = exclusion := by
  have bound : i.val < 2 := i.isLt
  have cases : i.val = waiverRight.val ∨ i.val = exclusion.val := by
    change i.val = 0 ∨ i.val = 1
    omega
  exact cases.imp Fin.ext Fin.ext

/-- 포기와 증명을 모두 한 경우와 둘 다 하지 않은 경우가 있어 어느 규칙도 다른 규칙보다 좁지 않다. -/
private theorem noSpecificity (i j : law.RuleId) : ¬ law.MoreSpecific i j := by
  rcases indexCases i with rfl | rfl <;> rcases indexCases j with rfl | rfl
  · exact law.not_moreSpecific_of_same_coverage fun _ => Iff.rfl
  · intro narrower
    have impossible := narrower.1 ⟨true, true⟩ rfl
    change false = true at impossible
    cases impossible
  · intro narrower
    have impossible := narrower.1 ⟨false, false⟩ rfl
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
    ⟨⟨witnessed.1, fun i => noPreference canon i waiverRight⟩,
      ⟨witnessed.2.1, fun i => noPreference canon i exclusion⟩⟩

end KrLaw.Sound.Faults.FR01135
