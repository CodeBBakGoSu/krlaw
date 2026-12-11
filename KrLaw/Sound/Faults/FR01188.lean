import KrLaw.Sound.Search
import KrLaw.Sound.Resolution

namespace KrLaw.Sound.Faults.FR01188

/-!
제주특별자치도 설치 및 국제자유도시 조성을 위한 특별법 (법령ID 010162) 제134조제1항·제2항.
제1항 단서는 자치감사 실시 중에도 감사계획을 변경할 수 있게 하고, 제2항은 변경된 감사계획의 내용을
감사예정일 30일 이전에 감사대상 기관의 장에게 통보하라고 한다. 감사가 이미 시작된 뒤에 바꾼 계획은
그 감사예정일 30일 전까지 통보할 수 없다. 제2항 단서(급박한 사정, 부득이한 때)에 해당하지 않으면
의무를 지킬 방법이 없다.
-/

/-- 감사위원회가 한 자치감사의 계획을 바꾼 사례. 날짜는 같은 기준일부터 센 날수다. -/
structure Case where
  /-- 그 자치감사의 감사예정일. -/
  auditDay : Nat
  /-- 변경된 감사계획을 정한 날. -/
  changeDay : Nat
  /-- “신속히 자치감사를 실시하여야 할 급박한 사정이 있거나 자치감사의 실효성을 거두기 위하여 부득이한 때”에 해당한다. -/
  excepted : Bool
  deriving DecidableEq

/-- “다만, 자치감사계획의 변경이 필요한 경우에는 자치감사 실시 중에도 자치감사계획을 변경할 수 있다.” -/
def r1 : Rule Case Norm where
  cite := "제주특별자치도 설치 및 국제자유도시 조성을 위한 특별법 제134조제1항 단서"
  words := "다만, 자치감사계획의 변경이 필요한 경우에는 자치감사 실시 중에도 자치감사계획을 변경할 수 있다."
  condition c := decide (c.auditDay ≤ c.changeDay)
  outcome := fun _ => .may

/-- “감사위원회는 제1항에 따른 자치감사계획의 주요내용과 변경된 자치감사계획의 내용을 감사예정일 30일 이전에 자치감사대상 기관의 장에게 통보하여야 한다. 다만, 신속히 자치감사를 실시하여야 할 급박한 사정이 있거나 자치감사의 실효성을 거두기 위하여 부득이한 때에는 그러하지 아니하다.” -/
def r2 : Rule Case Norm where
  cite := "제주특별자치도 설치 및 국제자유도시 조성을 위한 특별법 제134조제2항"
  words := "감사위원회는 제1항에 따른 자치감사계획의 주요내용과 변경된 자치감사계획의 내용을 감사예정일 30일 이전에 자치감사대상 기관의 장에게 통보하여야 한다. 다만, 신속히 자치감사를 실시하여야 할 급박한 사정이 있거나 자치감사의 실효성을 거두기 위하여 부득이한 때에는 그러하지 아니하다."
  condition c := !c.excepted
  outcome := fun _ => .must

/-- 변경된 계획은 정한 날 이후에만 통보할 수 있으므로, 통보 기한을 지킬 수 있으려면 변경일이
감사예정일보다 30일 이상 앞서야 한다. -/
def notifiable (c : Case) : Bool := decide (c.changeDay + 30 ≤ c.auditDay)

theorem notifiable_iff (c : Case) :
    notifiable c = true ↔ ∃ day, c.changeDay ≤ day ∧ day + 30 ≤ c.auditDay := by
  unfold notifiable
  constructor
  · intro h
    exact ⟨c.changeDay, Nat.le_refl _, of_decide_eq_true h⟩
  · rintro ⟨day, after, before⟩
    exact decide_eq_true (by omega)

def law : Law Case Norm Unit where
  rules := [r1, r2]
  clash := Norm.clash
  domain := fun _ => false
  feasible c outcome :=
    match outcome with
    | .must => notifiable c
    | _ => true

def change : law.RuleId := ⟨0, by decide +kernel⟩
def notice : law.RuleId := ⟨1, by decide +kernel⟩

/-- 감사 시작 이후에 정한 변경은, 예외에 해당하지 않으면 언제나 통보 의무를 지킬 수 없다. -/
theorem neverMet (c : Case) (during : c.auditDay ≤ c.changeDay) (ordinary : c.excepted = false) :
    (Fault.unmeetableDuty c notice : Fault law).Holds := by
  refine ⟨?_, ?_⟩
  · change (!c.excepted) = true
    rw [ordinary]
    rfl
  · change notifiable c = false
    unfold notifiable
    exact decide_eq_false (by omega)

/-- 30일째에 시작한 감사를 35일째에 범위를 조정해 바꾼 경우. -/
def witness : Case := ⟨30, 35, false⟩

def fault : Fault law := .unmeetableDuty witness notice

theorem witnessed : fault.Holds := neverMet witness (by decide) rfl

theorem broken : ¬ law.Meetable := by
  intro meetable
  have ok := meetable witness notice witnessed.1
  rw [witnessed.2] at ok
  contradiction

theorem unsound : ¬ law.Sound := fault.unsound witnessed

/-- 제1항 단서와 제2항 사이에 우선을 정하는 문구가 없고, 두 결과(변경 허용, 통보 의무)는 충돌하지
않으므로 해석 원칙으로 한쪽을 물릴 근거도 없다. -/
def precedence : Precedence law := {}

private theorem indexCases (i : law.RuleId) : i = change ∨ i = notice := by
  have bound : i.val < 2 := i.isLt
  have cases : i.val = change.val ∨ i.val = notice.val := by
    change i.val = 0 ∨ i.val = 1
    omega
  exact cases.imp Fin.ext Fin.ext

private theorem noPreference (canon : Canon) (i j : law.RuleId) :
    ¬ precedence.Prefers canon witness i j := by
  rintro (⟨_, _, _, clauseMem, _⟩ | ⟨_, _, clashes, _, _⟩)
  · exact List.not_mem_nil clauseMem
  · rcases indexCases i with rfl | rfl <;> rcases indexCases j with rfl | rfl <;>
      exact absurd clashes (by decide +kernel)

theorem genuine : precedence.grade ⟨fault, witnessed⟩ = .genuine := by
  apply (precedence.genuine_iff ⟨fault, witnessed⟩).2
  intro canon cure
  have ok := cure.2.2 notice ⟨witnessed.1, fun j => noPreference canon j notice⟩
  rw [witnessed.2] at ok
  contradiction

end KrLaw.Sound.Faults.FR01188
