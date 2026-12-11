import KrLaw.Sound.Grid
import KrLaw.Sound.Resolution

namespace KrLaw.Sound.Faults.FR00490

/-!
출입국관리법 제55조, 제66조의11, 부칙 <제20794호,2025.3.18> 제1조 (`data/api/001707.json`).
게시 결과는 제55조제1항을 가리킨다. 보호명령서에 따라 보호된 사람의 심사청구가
외국인보호위원회에 접수되어 결정을 기다리는 날을 본다.
-/

/-- 심사청구가 접수되어 결정을 기다리는 날(yyyymmdd). -/
abbrev Case := Measures 1

/-- 부칙 제1조: “이 법은 2025년 6월 1일부터 시행한다.” -/
private def inForce : Condition 1 := .atLeast 0 20250601

/-- 제66조의11: “외국인보호위원회는 2025년 6월 1일부터 2030년 5월 31일까지 존속한다.” -/
private def boardExists : Condition 1 := .both (.atLeast 0 20250601) (.atMost 0 20300531)

/-- 위원회는 청구를 받으면 지체 없이 결정하여야 한다. -/
def r1 : Rule Case Norm where
  cite := "출입국관리법 제55조제2항"
  words := "외국인보호위원회는 제1항에 따른 심사청구를 받으면 지체 없이 관계 서류를 심사하여 그 청구가 이유 없는 경우에는 기각하는 결정을 하고, 그 청구가 이유 있는 경우에는 보호된 사람을 보호해제하는 결정을 한다."
  condition := inForce.eval
  outcome _ := .must

/-- 결정은 존속하는 위원회만 할 수 있다. -/
def law : Law Case Norm Unit where
  rules := [r1]
  clash := Norm.clash
  domain := inForce.eval
  feasible c
    | .must => boardExists.eval c
    | _ => true

def decide55 : law.RuleId := ⟨0, by decide +kernel⟩

/-- 2030년 5월 30일에 접수된 청구가 6월 1일에도 결정되지 않은 경우. -/
def witness : Case := fun _ => 20300601

def fault : Fault law := .unmeetableDuty witness decide55

theorem witnessed : fault.Holds := by
  unfold fault Fault.Holds Law.Applies
  decide +kernel

theorem broken : ¬ law.Meetable := by
  intro meetable
  have ok := meetable witness decide55 witnessed.1
  rw [witnessed.2] at ok
  contradiction

theorem unsound : ¬ law.Sound := fault.unsound witnessed

/-- 법률 제20794호 부칙 제6조·제7조의 경과조치는 2025년 시행 당시의 사건만 다룬다.
존속기한 뒤의 결정을 다른 기관에 맡기는 규정이 없다. -/
def precedence : Precedence law := {}

private theorem onlyRule (i : law.RuleId) : i = decide55 :=
  Fin.ext (by have := i.isLt; change i.val < 1 at this; change i.val = 0; omega)

private theorem dutySurvives (canon : Canon) : precedence.Survives canon witness decide55 := by
  refine ⟨witnessed.1, fun j preferred => ?_⟩
  rw [onlyRule j] at preferred
  rcases preferred with ⟨_, _, clause, mem, _⟩ | ⟨_, _, clashes, _⟩
  · exact List.not_mem_nil mem
  · rcases clashes with h | h <;> exact absurd h (by decide +kernel)

theorem genuine : precedence.grade ⟨fault, witnessed⟩ = .genuine := by
  apply (precedence.genuine_iff ⟨fault, witnessed⟩).2
  intro canon cure
  have ok := cure.2.2 decide55 (dutySurvives canon)
  rw [witnessed.2] at ok
  contradiction

/-- “2030년 5월 31일까지”는 20300532에서 값이 바뀐다. 그 격자점은 2030년 6월 1일 이후의 모든 날을 대표한다. -/
def thresholds : Thresholds 1 := fun _ => [20250601, 20300532]

theorem stable (c : Case) : law.Agrees (thresholds.representative c) c := by
  have sameForce : inForce.eval (thresholds.representative c) = inForce.eval c :=
    inForce.eval_representative thresholds c (by decide +kernel)
  have sameBoard : boardExists.eval (thresholds.representative c) = boardExists.eval c :=
    boardExists.eval_representative thresholds c (by decide +kernel)
  refine ⟨sameForce, ?_, fun i j => by rw [onlyRule i, onlyRule j]; rfl, ?_, fun i _ => i.elim0, fun _ => rfl⟩
  · intro i
    rw [onlyRule i]
    exact sameForce
  · intro i
    rw [onlyRule i]
    exact sameBoard

theorem representativeFound :
    fault.mapCase thresholds.representative ∈ law.findGrid thresholds stable Enumeration.unit :=
  (law.findGrid_complete thresholds stable Enumeration.unit fault).2 witnessed

/-- 격자 탐색은 존속기한 다음 구간(2030년 6월 1일부터)에서 지킬 수 없는 결정 의무를 찾는다. -/
theorem foundGrid : (law.findGrid thresholds stable Enumeration.unit).any (fun
    | .unmeetableDuty c i => c 0 == 20300532 && i.val == 0
    | _ => false) = true := by decide +kernel

end KrLaw.Sound.Faults.FR00490
