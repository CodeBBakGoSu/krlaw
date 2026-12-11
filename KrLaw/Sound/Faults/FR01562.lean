import KrLaw.Sound.Search
import KrLaw.Sound.Resolution

namespace KrLaw.Sound.Faults.FR01562

/-!
국제항해선박 등에 대한 해적행위 피해예방에 관한 법률 제45조제2항·제46조, 형법 제258조제1항.
양벌규정은 법인에 "해당 조문의 벌금형"을 과하라고 하지만, 제45조제2항이 가중하는
형법 제258조제1항에는 징역형만 있어 부과할 벌금형이 없다.
-/

/-- 종업원 등의 위반행위 한 건. -/
structure Case where
  /-- 행위자가 법인의 대표자·종업원 등으로서 그 업무에 관하여 위반행위를 했다. -/
  workNexus : Bool
  /-- 법인 또는 개인이 위반행위를 방지하기 위한 상당한 주의와 감독을 게을리하지 않았다. -/
  dueCare : Bool
  /-- 위반행위가 제45조제2항(해상특수경비원의 흉기 휴대 범죄)에 해당한다. `false`면 벌금형이 있는 제43조·제44조다. -/
  article45 : Bool
  /-- 제45조제2항이 가중하는 죄가 형법 제258조제1항(중상해)이다. -/
  base258 : Bool
  deriving DecidableEq

def cases : Enumeration Case where
  values := (Enumeration.bools 4).values.map fun f => ⟨f 0, f 1, f 2, f 3⟩
  complete c := by
    obtain ⟨a, b, d, e⟩ := c
    let f : Fin 4 → Bool := Fin.cases a (Fin.cases b (Fin.cases d (fun _ => e)))
    exact List.mem_map.mpr ⟨f, (Enumeration.bools 4).complete f, rfl⟩

/-- 제45조제2항이 가중하는 형의 출처. 법의 규칙이 아니라 `law.feasible`의 근거로만 적는다.
형법 제258조제1항의 형은 징역뿐이므로 “그 죄에 정한 형의 2분의 1까지 가중처벌한다”고 해도 벌금형이 생기지 않는다. -/
def source258 : Rule Case Norm where
  cite := "형법 제258조제1항"
  words := "사람의 신체를 상해하여 생명에 대한 위험을 발생하게 한 자는 1년 이상 10년 이하의 징역에 처한다."
  condition := fun c => c.article45 && c.base258
  outcome := fun _ => .must

/-- 제45조제2항: “그 죄에 정한 형의 2분의 1까지 가중처벌한다.” -/
def source45 : Rule Case Norm where
  cite := "국제항해선박 등에 대한 해적행위 피해예방에 관한 법률 제45조제2항"
  words := "그 죄에 정한 형의 2분의 1까지 가중처벌한다."
  condition := fun c => c.article45
  outcome := fun _ => .must

/-- 법인 또는 개인에게 해당 조문의 벌금형을 과해야 한다. -/
def r1 : Rule Case Norm where
  cite := "국제항해선박 등에 대한 해적행위 피해예방에 관한 법률 제46조 본문"
  words := "법인의 대표자나 법인 또는 개인의 대리인, 사용인, 그 밖의 종업원이 그 법인 또는 개인의 업무에 관하여 제43조부터 제45조까지의 어느 하나에 해당하는 위반행위를 하면 그 행위자를 벌하는 외에 그 법인 또는 개인에게도 해당 조문의 벌금형에 처한다."
  condition := fun c => c.workNexus && !c.dueCare
  outcome := fun _ => .must

/-- 주의·감독을 다했으면 벌하지 않는다. -/
def r2 : Rule Case Norm where
  cite := "국제항해선박 등에 대한 해적행위 피해예방에 관한 법률 제46조 단서"
  words := "다만, 법인 또는 개인이 그 위반행위를 방지하기 위하여 해당 업무에 관하여 상당한 주의와 감독을 게을리하지 아니한 경우에는 그러하지 아니하다."
  condition := fun c => c.workNexus && c.dueCare
  outcome := fun _ => .need

/-- 벌금형을 과하라는 의무는 해당 조문의 형에 벌금형이 있어야 지킬 수 있다. -/
def fineExists (c : Case) : Bool := !(c.article45 && c.base258)

def law : Law Case Norm Unit where
  rules := [r1, r2]
  clash := Norm.clash
  domain := fun c => c.workNexus
  feasible := fun c outcome =>
    match outcome with
    | .must => fineExists c
    | _ => true

def finePenalty : law.RuleId := ⟨0, by decide +kernel⟩
def exemption : law.RuleId := ⟨1, by decide +kernel⟩

def witness : Case := ⟨true, false, true, true⟩

def fault : Fault law := .unmeetableDuty witness finePenalty

theorem found : fault ∈ law.find cases Enumeration.unit := by decide +kernel

theorem witnessed : fault.Holds := (law.mem_find_iff cases Enumeration.unit fault).1 found

theorem broken : ¬ law.Meetable := by
  intro meetable
  have h := meetable witness finePenalty witnessed.1
  rw [witnessed.2] at h
  contradiction

theorem unsound : ¬ law.Sound := fault.unsound witnessed

/-- 본문과 단서 외에 벌금형을 정하는 다른 규정이나 우선 조항은 없다. -/
def precedence : Precedence law := {}

private theorem indexCases (i : law.RuleId) : i = finePenalty ∨ i = exemption := by
  have bound : i.val < 2 := i.isLt
  have h : i.val = 0 ∨ i.val = 1 := by omega
  exact h.imp Fin.ext Fin.ext

private theorem exemption_inactive : ¬ law.Applies witness exemption := by
  intro h; cases h

private theorem noPreference (canon : Canon) (j : law.RuleId) :
    ¬ precedence.Prefers canon witness j finePenalty := by
  rintro (⟨_, _, _, clauseMem, _⟩ | ⟨hj, _, clash, _⟩)
  · exact List.not_mem_nil clauseMem
  · rcases indexCases j with rfl | rfl
    · revert clash; decide +kernel
    · exact exemption_inactive hj

/-- 사례에 남는 규칙은 벌금형 부과 의무뿐이고 여전히 지킬 수 없으므로 어떤 우선 원칙으로도 해소되지 않는다. -/
theorem genuine : precedence.grade ⟨fault, witnessed⟩ = .genuine := by
  apply (precedence.genuine_iff ⟨fault, witnessed⟩).2
  intro canon cure
  have ok := cure.2.2 finePenalty ⟨witnessed.1, fun j => noPreference canon j⟩
  rw [witnessed.2] at ok
  contradiction

end KrLaw.Sound.Faults.FR01562
