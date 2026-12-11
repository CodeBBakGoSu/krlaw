import KrLaw.Sound.Resolution
import KrLaw.Sound.Measures

namespace KrLaw.Sound.Faults.FR00529

/-!
공직선거법 (법령ID 001725) 제35조제1항, 제49조제1항, 제82조의3제1항.
대통령 궐위선거의 정책토론회는 “그 선거의 실시사유가 확정된 날의 다음달”부터 “후보자등록신청개시일전일까지”
월 1회 이상 열어야 한다. 선거는 실시사유가 확정된 때부터 60일 안에 치르고(제35조제1항),
후보자등록신청개시일은 “선거일 전 24일”이다(제49조제1항). 9월 1일에 사유가 확정되어 10월 21일에 선거를 하면
토론 기간은 10월 1일부터 9월 26일까지가 되어 하루도 없다.
-/

/-- 날짜는 실시사유가 확정된 날을 0으로 센 날수다.
`0`: 확정된 날의 다음 달 첫날. `1`: 선거일. -/
abbrev Case := Measures 2

/-- 궐위선거의 일정이 법에 맞는 사례: 다음 달 첫날은 1~31일 뒤이고, 선거일은 60일 안이며
“선거일은 늦어도 선거일 전 50일까지 대통령 또는 대통령권한대행자가 공고하여야 한다”이므로 50일 뒤 이후다. -/
def lawfulSchedule (c : Case) : Bool :=
  decide (1 ≤ c 0 ∧ c 0 ≤ 31 ∧ 50 ≤ c 1 ∧ c 1 ≤ 60)

/-- 토론 기간은 다음 달 첫날부터 등록개시일(선거일 - 24) 전일까지, 곧 `c 1 - 25`일까지다. -/
def windowNonempty (c : Case) : Bool := decide (c 0 + 25 ≤ c 1)

def r1 : Rule Case Norm where
  cite := "공직선거법 제82조의3제1항"
  words := "중앙선거방송토론위원회는 정당이 방송을 통하여 정강ㆍ정책을 알릴 수 있도록 하기 위하여 임기만료에 의한 선거(대통령의 궐위로 인한 선거 및 재선거를 포함한다)의 선거일전 90일(대통령의 궐위로 인한 선거 및 재선거에 있어서는 그 선거의 실시사유가 확정된 날의 다음달)부터 후보자등록신청개시일전일까지 다음 각호에 해당하는 정당(선거에 참여하지 아니할 것을 공표한 정당을 제외한다)의 대표자 또는 그가 지정하는 자를 초청하여 정책토론회(이하 이 조에서 \"정책토론회\"라 한다)를 월 1회 이상 개최하여야 한다."
  condition := lawfulSchedule
  outcome := fun _ => .must

/-- 제49조제1항: “후보자의 등록은 대통령선거에서는 선거일 전 24일”부터 신청한다.
기간이 비면 토론회를 열 날이 없다. -/
def law : Law Case Norm Unit where
  rules := [r1]
  clash := Norm.clash
  domain := lawfulSchedule
  feasible := fun c outcome =>
    match outcome with
    | .must => windowNonempty c
    | _ => true

def debateDuty : law.RuleId := ⟨0, by decide +kernel⟩

/-- 9월 1일 확정ㆍ공고, 10월 1일이 다음 달 첫날(30일 뒤), 10월 21일 선거(50일 뒤). -/
def witness : Case := fun i => if i.val = 0 then 30 else 50

def fault : Fault law := .unmeetableDuty witness debateDuty

theorem witnessed : fault.Holds := by
  unfold fault Fault.Holds Law.Applies
  decide +kernel

theorem broken : ¬ law.Meetable := by
  intro meetable
  have ok := meetable witness debateDuty witnessed.1
  rw [witnessed.2] at ok
  contradiction

theorem unsound : ¬ law.Sound := fault.unsound witnessed

/-- 규칙이 하나뿐이고 다른 조항이 대체 기간이나 면제를 주지 않으므로 우선 적용으로 풀리지 않는다. -/
def precedence : Precedence law := {}

theorem genuine : precedence.grade ⟨fault, witnessed⟩ = .genuine := by
  apply (precedence.genuine_iff ⟨fault, witnessed⟩).2
  intro canon cure
  have survives : precedence.Survives canon witness debateDuty := by
    refine ⟨witnessed.1, fun j h => ?_⟩
    rcases h with ⟨_, _, _, clauseMem, _⟩ | ⟨_, _, clash, _⟩
    · exact List.not_mem_nil clauseMem
    · match j with
      | ⟨0, _⟩ => rcases clash with h | h <;> exact Bool.false_ne_true h
  have ok := cure.2.2 debateDuty survives
  rw [witnessed.2] at ok
  contradiction

end KrLaw.Sound.Faults.FR00529
