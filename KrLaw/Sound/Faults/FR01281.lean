import KrLaw.Sound.Grid
import KrLaw.Sound.Resolution

namespace KrLaw.Sound.Faults.FR01281

/-!
자본시장과 금융투자업에 관한 법률 (법령ID 010513) 제161조제1항제9호.
사업보고서 제출대상법인이 전환사채·교환사채·신주인수권부사채의 발행을 결정하면
“그 사실이 발생한 다음 날과 납입기일의 1주 전 중 먼저 도래하는 날까지” 주요사항보고서를 내야 한다.
보고서는 이미 발생한 결정의 내용을 적으므로 결정일보다 앞서 낼 수 없다.
-/

/-- `c 0`: 사채 발행 결정일부터 그 결정에서 정한 납입기일까지의 일수.
비상장 사업보고서 제출대상법인이며, 제9호 단서(모집·매출로 제119조제1항 신고서 제출)에 해당하지 않는 경우로 고정한다. -/
abbrev Case := Measures 1

/-- 결정일을 0으로 둔 제출기한. 다음 날(1)과 납입기일 1주 전(납입일수 - 7) 중 먼저 오는 날이다. -/
def deadline (c : Case) : Int := min 1 ((c 0 : Int) - 7)

/-- 결정일(0) 이후이면서 제출기한 이전인 제출일이 있다. -/
def canFile (c : Case) : Bool := decide (0 ≤ deadline c)

theorem canFile_iff (c : Case) : canFile c = true ↔ 7 ≤ c 0 := by
  unfold canFile deadline
  rw [decide_eq_true_iff]
  omega

/-- 제9호의 결정이 있은 때 정해진 기한까지 주요사항보고서를 제출해야 한다. -/
def r1 : Rule Case Norm where
  cite := "자본시장과 금융투자업에 관한 법률 제161조제1항"
  words := "제9호의 경우에는 그 사실이 발생한 다음 날과 납입기일의 1주 전 중 먼저 도래하는 날까지로 한다"
  condition := fun _ => true
  outcome := fun _ => .must

def law : Law Case Norm Unit where
  rules := [r1]
  clash := Norm.clash
  domain := fun _ => true
  feasible := fun c outcome =>
    match outcome with
    | .must => canFile c
    | _ => true

def reportDuty : law.RuleId := ⟨0, by decide +kernel⟩

private theorem only (i : law.RuleId) : i = reportDuty :=
  Fin.ext (by have := i.isLt; change i.val < 1 at this; change i.val = 0; omega)

/-- 납입기일이 결정 3일 뒤이면 제출기한은 결정 4일 전이다. -/
def witness : Case := fun _ => 3

theorem deadlineBeforeDecision : deadline witness = -4 := by decide +kernel

def fault : Fault law := .unmeetableDuty witness reportDuty

theorem witnessed : fault.Holds := ⟨rfl, by decide +kernel⟩

theorem broken : ¬ law.Meetable := by
  intro meetable
  have h := meetable witness reportDuty rfl
  rw [witnessed.2] at h
  contradiction

theorem unsound : ¬ law.Sound := fault.unsound witnessed

/-- 기한이 결정일 이후가 되는 경계는 납입기일까지 7일이다. -/
def thresholds : Thresholds 1 := fun _ => [7]

theorem stable (c : Case) : law.Agrees (thresholds.representative c) c := by
  have same : canFile (thresholds.representative c) = canFile c := by
    have h := Thresholds.representative_ge_iff (K := thresholds) (x := c) (i := 0) (k := 7)
      (by decide +kernel)
    cases hc : canFile c <;> cases hr : canFile (thresholds.representative c) <;> try rfl
    · exact absurd ((canFile_iff c).2 (h.1 ((canFile_iff _).1 hr))) (by simp [hc])
    · exact absurd ((canFile_iff _).2 (h.2 ((canFile_iff c).1 hc))) (by simp [hr])
  refine ⟨rfl, fun i => by rw [only i]; rfl, fun i j => ?_, fun i => ?_, fun i _ => i.elim0, fun _ => rfl⟩
  · rw [only i, only j]; rfl
  · rw [only i]; exact same

/-- 격자 탐색은 납입기일까지 0일(7일 미만 구간의 대표값)에서 이행할 수 없는 제출 의무를 찾는다. -/
theorem foundGrid : (law.findGrid thresholds stable Enumeration.unit).any (fun
    | .unmeetableDuty c i => c 0 == 0 && i.val == 0
    | _ => false) = true := by decide +kernel

theorem representativeFound :
    fault.mapCase thresholds.representative ∈ law.findGrid thresholds stable Enumeration.unit :=
  (law.findGrid_complete thresholds stable Enumeration.unit fault).2 witnessed

/-- 규칙이 하나뿐이고 우선 문구도 없다. 남는 규칙의 의무는 여전히 이행할 수 없다. -/
def precedence : Precedence law := {}

private theorem noPreference (canon : Canon) (i j : law.RuleId) :
    ¬ precedence.Prefers canon witness i j := by
  rw [only i, only j]
  rintro (⟨_, _, _, clauseMem, _⟩ | ⟨_, _, clash, _⟩)
  · exact List.not_mem_nil clauseMem
  · rcases clash with h | h <;> exact absurd h (by decide +kernel)

theorem genuine : precedence.grade ⟨fault, witnessed⟩ = .genuine := by
  apply (precedence.genuine_iff ⟨fault, witnessed⟩).2
  intro canon cure
  have ok := cure.2.2 reportDuty ⟨rfl, fun j => noPreference canon j reportDuty⟩
  rw [witnessed.2] at ok
  contradiction

end KrLaw.Sound.Faults.FR01281
