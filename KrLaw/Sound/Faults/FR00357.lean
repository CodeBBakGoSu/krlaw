import KrLaw.Sound.Grid
import KrLaw.Sound.Resolution

namespace KrLaw.Sound.Faults.FR00357

/-!
조세특례제한법 제126조의2제2항제6호 나목·다목1) (`data/api/001584.json`).
검토표의 R00357과 원문을 따른다. 게시 결과의 인용 조 번호와는 다르다.
-/

/-- 2026년 공제 요건을 따르는 근로자 한 명의 최저사용금액(만원).
신용카드 300만원, 직불카드등 100만원, 문화체육 50만원, 전통시장 50만원으로 고정한다.
각 사용분은 겹치지 않으며 총급여는 최저사용금액의 네 배다. -/
abbrev Case := Measures 1

/-- 제1항의 지출 요건과 제2항제6호 다목1)의 급여 구간을 적용한다.
“해당 과세연도의 총급여액의 100분의 25(이하 이 조에서 "최저사용금액"이라 한다)를 초과하는 경우” -/
private def eligible : Condition 1 := .both (.under 0 500) (.atMost 0 1750)

private def appliesB : Condition 1 := .both eligible (.both (.atLeast 0 301) (.atMost 0 450))
private def appliesC : Condition 1 := .both eligible (.atLeast 0 401)
/-- 최저사용금액이 300만원 이하면 제6호 가목의 범위다. -/
private def domain : Condition 1 := .both eligible (.atLeast 0 301)

/-- 만원 단위의 값에 정수 백분율을 곱한 뒤 원으로 바꾼다. -/
def deductionB (c : Case) : Int := (300 * 15 + ((c 0 : Int) - 300) * 30) * 100

/-- 차감액 식에 음수인 항이 생길 수 있으므로 정수로 계산한다. -/
def deductionC (c : Case) : Int :=
  (300 * 15 + (100 + 50) * 30 + ((c 0 : Int) - 300 - 100 - 50) * 40) * 100

/-- “나. 최저사용금액이 신용카드사용분보다 크고 신용카드사용분과 직불카드등사용분을 합친 금액(해당 과세연도의 총급여액이 7천만원 이하인 경우에는 문화체육사용분을 추가로 합친 금액)보다 작거나 같은 경우: 신용카드사용분 × 100분의 15 + (최저사용금액 - 신용카드사용분) × 100분의 30” -/
def r1 : Rule Case Int where
  cite := "조세특례제한법 제126조의2제2항제6호나목"
  words := "나. 최저사용금액이 신용카드사용분보다 크고 신용카드사용분과 직불카드등사용분을 합친 금액(해당 과세연도의 총급여액이 7천만원 이하인 경우에는 문화체육사용분을 추가로 합친 금액)보다 작거나 같은 경우: 신용카드사용분 × 100분의 15 + (최저사용금액 - 신용카드사용분) × 100분의 30"
  condition := appliesB.eval
  outcome := deductionB

/-- “다. 최저사용금액이 신용카드사용분과 직불카드등사용분을 합친 금액보다 큰 경우: 다음 구분에 따른 금액”

“1) 해당 과세연도의 총급여액이 7천만원 이하인 경우: 신용카드사용분 × 100분의 15 + (직불카드등사용분 + 문화체육사용분) × 100분의 30 + (최저사용금액 - 신용카드사용분 - 직불카드등사용분 - 문화체육사용분) × 100분의 40” -/
def r2 : Rule Case Int where
  cite := "조세특례제한법 제126조의2제2항제6호다목1)"
  words := "1) 해당 과세연도의 총급여액이 7천만원 이하인 경우: 신용카드사용분 × 100분의 15 + (직불카드등사용분 + 문화체육사용분) × 100분의 30 + (최저사용금액 - 신용카드사용분 - 직불카드등사용분 - 문화체육사용분) × 100분의 40"
  condition := appliesC.eval
  outcome := deductionC

def law : Law Case Int Unit where
  rules := [r1, r2]
  clash a b := decide (a ≠ b)
  domain := domain.eval

def witness : Case := fun _ => 420

theorem amounts : r1.outcome witness = 810000 ∧ r2.outcome witness = 780000 := by decide +kernel

private def idxB : law.RuleId := ⟨0, by decide +kernel⟩
private def idxC : law.RuleId := ⟨1, by decide +kernel⟩

private theorem indexCases (i : law.RuleId) : i = idxB ∨ i = idxC := by
  have bound : i.val < 2 := i.isLt
  have cases : i.val = idxB.val ∨ i.val = idxC.val := by
    change i.val = 0 ∨ i.val = 1
    omega
  exact cases.imp Fin.ext Fin.ext

def fault : Fault law := .contradiction witness idxB idxC

theorem witnessed : fault.Holds := by
  unfold fault Fault.Holds Law.Applies
  decide +kernel

theorem broken : ¬ law.Consistent := by
  intro consistent
  have both : (Fault.contradiction witness idxB idxC : Fault law).Holds := witnessed
  have noClash := consistent witness idxB idxC both.1 both.2.1
  rw [both.2.2] at noClash
  contradiction

theorem unsound : ¬ law.Sound := fault.unsound witnessed

/-- 같은 호의 산식 분기 두 개에는 서로에 대한 명시 우선이나 신법 우선을 적용할 근거가 없다. -/
def precedence : Precedence law := {}

private theorem noSpecificity (i j : law.RuleId) : ¬ law.MoreSpecific i j := by
  rcases indexCases i with rfl | rfl <;> rcases indexCases j with rfl | rfl
  · exact law.not_moreSpecific_of_same_coverage fun _ => Iff.rfl
  · intro narrower
    have impossible := narrower.1 (fun _ => 350) rfl
    change false = true at impossible
    cases impossible
  · intro narrower
    have impossible := narrower.1 (fun _ => 480) rfl
    change false = true at impossible
    cases impossible
  · exact law.not_moreSpecific_of_same_coverage fun _ => Iff.rfl

private theorem noPreference (canon : Canon) (i j : law.RuleId) : ¬ precedence.Prefers canon witness i j := by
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
    ⟨⟨rfl, fun i => noPreference canon i idxB⟩, ⟨rfl, fun i => noPreference canon i idxC⟩⟩

private theorem sameAmount (c : Case) : deductionB c = deductionC c ↔ c 0 = 450 := by
  unfold deductionB deductionC
  omega

/-- 450만원에서 두 식의 값도 같아지므로 조건식의 경계에 450을 더한다. -/
def thresholds : Thresholds 1 := fun _ => [301, 401, 450, 451, 500, 1751]

theorem stable (c : Case) : law.Agrees (thresholds.representative c) c := by
  have sameCut : thresholds.representative c 0 = 450 ↔ c 0 = 450 := by
    have lo := Thresholds.representative_ge_iff (K := thresholds) (x := c) (i := 0) (k := 450) (by decide +kernel)
    have hi := Thresholds.representative_lt_iff (K := thresholds) (x := c) (i := 0) (k := 451) (by decide +kernel)
    omega
  have sameClash : (deductionB (thresholds.representative c) ≠ deductionC (thresholds.representative c)) ↔
      deductionB c ≠ deductionC c := not_congr ((sameAmount _).trans (sameCut.trans (sameAmount _).symm))
  refine ⟨?_, ?_, ?_, fun _ => rfl, fun i _ => i.elim0, fun _ => rfl⟩
  · exact domain.eval_representative thresholds c (by simp [domain, eligible, Condition.atMost, Condition.cuts, thresholds])
  · intro i
    rcases indexCases i with rfl | rfl
    · exact appliesB.eval_representative thresholds c
        (by simp [appliesB, eligible, Condition.atMost, Condition.cuts, thresholds])
    · exact appliesC.eval_representative thresholds c
        (by simp [appliesC, eligible, Condition.atMost, Condition.cuts, thresholds])
  · intro i j
    rcases indexCases i with rfl | rfl <;> rcases indexCases j with rfl | rfl
    · change decide (deductionB _ ≠ deductionB _) = decide (deductionB _ ≠ deductionB _)
      simp
    · exact decide_eq_decide.mpr sameClash
    · exact decide_eq_decide.mpr (ne_comm.trans (sameClash.trans ne_comm))
    · change decide (deductionC _ ≠ deductionC _) = decide (deductionC _ ≠ deductionC _)
      simp

theorem representativeFound :
    fault.mapCase thresholds.representative ∈ law.findGrid thresholds stable Enumeration.unit :=
  (law.findGrid_complete thresholds stable Enumeration.unit fault).2 witnessed

/-- 격자 탐색은 401만원에서 나목과 다목1)의 차감액 충돌을 찾는다. -/
theorem foundGrid : (law.findGrid thresholds stable Enumeration.unit).any (fun
    | .contradiction c i j => c 0 == 401 && i.val == 0 && j.val == 1
    | _ => false) = true := by decide +kernel

end KrLaw.Sound.Faults.FR00357
