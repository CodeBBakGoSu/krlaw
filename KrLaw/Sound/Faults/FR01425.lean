import KrLaw.Sound.Grid
import KrLaw.Sound.Resolution

namespace KrLaw.Sound.Faults.FR01425

/-!
지방세특례제한법 (법령ID 011178) 제66조의2제1항·제2항.
제1항은 요건을 갖춘 신조차의 취득세를 “100분의 50”만 경감하는데, 제2항은 그 경감액이
100만원 이하이면 “산출세액 전액”을 공제한다. 같은 차에 대해 두 항이 서로 다른 감면액을 정한다.
제2항은 제1항의 경감액을 기준으로 삼는 좁은 계산 규정이므로 특별법 우선으로 정리된다(drafting).
다만 정리된 결과는 산출세액 200만원이면 전액 면제, 200만원을 1원이라도 넘으면 100만원만 공제하는
계단 모양이 된다. 이 계단 자체는 원문에 목적 기준이 없어 결함으로 증명하지 않는다.
-/

/-- 제1항의 요건(2006년 이전 등록 노후경유자동차를 폐차·말소하고 2017년 6월 30일까지 본인 명의로
신조차를 취득·신규등록)을 갖춘 신조차 1대의 취득세 산출세액(원). -/
abbrev Case := Measures 1

/-- 제2항의 첫 분기: 제1항의 경감액(산출세액의 2분의 1)이 100만원 이하, 곧 산출세액이 200만원 이하. -/
private def smallRelief : Condition 1 := .atMost 0 2000000

/-- 감면액은 반 원 단위로 적는다(산출세액의 2분의 1이 정수가 아닐 수 있다).
제1항은 산출세액의 2분의 1을 경감한다. -/
def r1 : Rule Case Nat where
  cite := "지방세특례제한법 제66조의2제1항"
  words := "2017년 6월 30일까지 본인의 명의로 취득하여 신규등록하는 경우에는 취득세의 100분의 50을 경감한다."
  condition := Condition.always.eval
  outcome c := c 0

/-- 산출세액 전액의 감면을 반 원 단위로 적는다. -/
def r2 : Rule Case Nat where
  cite := "지방세특례제한법 제66조의2제2항"
  words := "제1항에 따른 1대당 취득세 경감액이 100만원 이하인 경우에는 산출세액 전액을"
  condition := smallRelief.eval
  outcome c := 2 * c 0

def law : Law Case Nat Unit where
  rules := [r1, r2]
  clash a b := decide (a ≠ b)
  domain := Condition.always.eval

/-- 산출세액 180만원: 제1항으로는 90만원, 제2항으로는 180만원을 감면한다. -/
def witness : Case := fun _ => 1800000

def idx1 : law.RuleId := ⟨0, by decide +kernel⟩
def idx2 : law.RuleId := ⟨1, by decide +kernel⟩

private theorem indexCases (i : law.RuleId) : i = idx1 ∨ i = idx2 := by
  have bound : i.val < 2 := i.isLt
  have cases : i.val = idx1.val ∨ i.val = idx2.val := by
    change i.val = 0 ∨ i.val = 1
    omega
  exact cases.imp Fin.ext Fin.ext

def fault : Fault law := .contradiction witness idx1 idx2

theorem witnessed : fault.Holds := by
  unfold fault Fault.Holds Law.Applies
  decide +kernel

theorem broken : ¬ law.Consistent := by
  intro consistent
  have h := consistent witness idx1 idx2 witnessed.1 witnessed.2.1
  rw [witnessed.2.2] at h
  contradiction

theorem unsound : ¬ law.Sound := fault.unsound witnessed

/-- 0원(두 감면액이 같아지는 값), 1원, 제2항의 경계 2,000,001원. -/
def thresholds : Thresholds 1 := fun _ => [1, 2000001]

theorem stable (c : Case) : law.Agrees (thresholds.representative c) c := by
  have zero : thresholds.representative c 0 < 1 ↔ c 0 < 1 :=
    Thresholds.representative_lt_iff (K := thresholds) (x := c) (i := 0) (k := 1) (by decide +kernel)
  have sameClash : (thresholds.representative c 0 ≠ 2 * thresholds.representative c 0) ↔
      (c 0 ≠ 2 * c 0) := by omega
  refine ⟨rfl, ?_, ?_, fun _ => rfl, fun i _ => i.elim0, fun _ => rfl⟩
  · intro i
    rcases indexCases i with rfl | rfl
    · rfl
    · exact smallRelief.eval_representative thresholds c
        (by simp [smallRelief, Condition.atMost, Condition.cuts, thresholds])
  · intro i j
    rcases indexCases i with rfl | rfl <;> rcases indexCases j with rfl | rfl
    · change decide (_ ≠ _) = decide (_ ≠ _); simp
    · exact decide_eq_decide.mpr sameClash
    · exact decide_eq_decide.mpr (ne_comm.trans (sameClash.trans ne_comm))
    · change decide (_ ≠ _) = decide (_ ≠ _); simp

/-- 격자 탐색은 산출세액 1원에서 이미 제1항과 제2항의 감면액 충돌을 찾는다. -/
theorem foundGrid : (law.findGrid thresholds stable Enumeration.unit).any (fun
    | .contradiction c i j => c 0 == 1 && i.val == 0 && j.val == 1
    | _ => false) = true := by decide +kernel

/-- 명시 우선 문구는 없다. 제2항은 제1항의 경감액을 조건으로 쓰는 좁은 규정이다. -/
def precedence : Precedence law := {}

private theorem r2_narrower : law.MoreSpecific idx2 idx1 :=
  ⟨fun _ _ => rfl, fun _ => 3000000, rfl, fun h => Bool.false_ne_true h⟩

private theorem r1_not_narrower : ¬ law.MoreSpecific idx1 idx2 := fun h =>
  Bool.false_ne_true (h.1 (fun _ => 3000000) rfl)

private theorem prefers_only (canon : Canon) (i j : law.RuleId)
    (h : precedence.Prefers canon witness i j) : i = idx2 ∧ j = idx1 := by
  rcases h with ⟨_, _, _, mem, _⟩ | ⟨_, _, clash, _, order⟩
  · exact (List.not_mem_nil mem).elim
  · rcases indexCases i with rfl | rfl <;> rcases indexCases j with rfl | rfl
    · exact (clash.elim Bool.false_ne_true Bool.false_ne_true).elim
    · cases canon with
      | express => exact order.elim
      | lexSpecialis => exact (r1_not_narrower order.2).elim
      | lexPosterior => exact order.1.elim
    · exact ⟨rfl, rfl⟩
    · exact (clash.elim Bool.false_ne_true Bool.false_ne_true).elim

private theorem noChain {a b : law.RuleId} (h : Relation.TransGen (precedence.Express witness) a b) : False := by
  cases h with
  | single h => exact List.not_mem_nil h.2.2.choose_spec.1
  | tail _ h => exact List.not_mem_nil h.2.2.choose_spec.1

/-- 특별법 우선을 적용하면 제1항이 물러나고 제2항만 남아 충돌이 사라진다. -/
theorem cured : precedence.Cures .lexSpecialis fault := by
  refine ⟨witnessed, ?_⟩
  have beaten : precedence.Prefers .lexSpecialis witness idx2 idx1 :=
    Or.inr ⟨witnessed.2.1, witnessed.1, Or.inr witnessed.2.2,
      fun h => h.elim noChain noChain,
      trivial, r2_narrower⟩
  have survivor (i : law.RuleId) (h : precedence.Survives .lexSpecialis witness i) : i = idx2 := by
    rcases indexCases i with rfl | rfl
    · exact (h.2 idx2 beaten).elim
    · rfl
  refine ⟨?_, ⟨idx2, witnessed.2.1, fun j h => ?_⟩, ?_⟩
  · refine precedence.admissibleAt_of_rank (fun i => if i = idx2 then 0 else 1) ?_
    intro i j h
    obtain ⟨rfl, rfl⟩ := prefers_only _ i j h
    decide
  · obtain ⟨_, h2⟩ := prefers_only _ j idx2 h
    exact absurd (congrArg Fin.val h2) (by decide)
  · intro i j hi hj
    rw [survivor i hi, survivor j hj]
    exact decide_eq_false (fun h => h rfl)

theorem drafting : precedence.grade ⟨fault, witnessed⟩ = .drafting :=
  (precedence.drafting_iff ⟨fault, witnessed⟩).2 ⟨.lexSpecialis, cured⟩

end KrLaw.Sound.Faults.FR01425
