import KrLaw.Sound.Search
import KrLaw.Sound.Resolution

namespace KrLaw.Sound.Faults.FR00953

/-!
석유 및 석유대체연료 사업법 (법령ID 001860) 제26조제1항, 제2조제10호가목, 제29조제1항제1호·제2항제2호.
제26조제1항은 송유관관리자에게도 품질보정행위를 허용한다. 보정이 등급이 다른 석유제품을 섞는
방식이면 그 결과물은 제2조제10호의 가짜석유제품에 해당하고, 제29조제2항제2호의 예외는
석유정제업자, 석유수출입업자, 국제석유거래업자의 품질보정행위만 가짜석유제품 제조로 보지 않는다.

위임 규정도 읽었다. 시행령 제31조제1항제4호(`data/decree/003873.json`)는 보정할 수 있는 자로
“「송유관 안전관리법」에 따른 송유관설치자, 송유관관리자 및 송유관에 딸린 저장시설 관리자”를 두고,
시행규칙 제33조제1호(`data/decree/007426.json`)는 보정 방법으로 “그 석유제품과 동일한 유종의
석유제품을 혼합하는 방법으로 품질을 보정할 것”을 허용한다. 같은 유종이라도 등급이 다른 제품을
섞으면 제2조제10호가목의 괄호 “(등급이 다른 석유제품을 포함한다)”에 해당한다.
-/

/-- 한 사업자가 판매ㆍ인도하려는 석유제품을 섞어 품질을 맞추는 행위에 관한 사례. -/
structure Case where
  /-- 행위자가 석유정제업자, 석유수출입업자 또는 국제석유거래업자다. -/
  listedTrader : Bool
  /-- 행위자가 「송유관 안전관리법」에 따른 송유관관리자다. -/
  pipelineManager : Bool
  /-- 판매ㆍ인도하려는 제품이 품질기준에 맞지 않아 제26조제2항의 장소에서 기준에 맞도록 보정한다. -/
  corrects : Bool
  /-- 보정이 같은 유종 중 등급이 다른 석유제품을 섞는 방법이어서
  “석유제품에 다른 석유제품(등급이 다른 석유제품을 포함한다)을 혼합하는 방법”에 해당한다. -/
  blends : Bool
  /-- 그 제품이 휘발유 또는 경유를 쓰는 자동차의 연료로 사용하게 할 목적으로 만든 것이다. -/
  vehicleFuel : Bool
  deriving DecidableEq

def cases : Enumeration Case where
  values := (Enumeration.bools 5).values.map fun f => ⟨f 0, f 1, f 2, f 3, f 4⟩
  complete c := by
    obtain ⟨a, b, d, e, g⟩ := c
    let flags : Fin 5 → Bool :=
      Fin.cases a (Fin.cases b (Fin.cases d (Fin.cases e (fun _ => g))))
    exact List.mem_map.mpr ⟨flags, (Enumeration.bools 5).complete flags, rfl⟩

/-- “석유정제업자, 석유수출입업자, 국제석유거래업자, 제10조제1항 단서에 따라 등록한 석유판매업자 또는 「송유관 안전관리법」에 따른 송유관설치자 및 송유관관리자 등 대통령령으로 정하는 자는 판매하거나 인도하려는 석유제품의 품질이 제24조제1항에 따른 품질기준에 맞지 아니한 경우에는 그 석유제품의 품질을 품질기준에 맞도록 보정하는 행위(이하 "품질보정행위"라 한다)를 할 수 있다.” -/
def r1 : Rule Case Norm where
  cite := "석유 및 석유대체연료 사업법 제26조제1항"
  words := "석유정제업자, 석유수출입업자, 국제석유거래업자, 제10조제1항 단서에 따라 등록한 석유판매업자 또는 「송유관 안전관리법」에 따른 송유관설치자 및 송유관관리자 등 대통령령으로 정하는 자는 판매하거나 인도하려는 석유제품의 품질이 제24조제1항에 따른 품질기준에 맞지 아니한 경우에는 그 석유제품의 품질을 품질기준에 맞도록 보정하는 행위(이하 \"품질보정행위\"라 한다)를 할 수 있다."
  condition c := c.pipelineManager && c.corrects
  outcome := fun _ => .may

/-- 제2조제10호의 가짜석유제품: 가목의 혼합 방법으로 제조된 것으로서 자동차 등의
“연료로 사용하거나 사용하게 할 목적으로 제조된 것”. -/
def counterfeit (c : Case) : Bool := c.blends && c.vehicleFuel

/-- 제29조제2항제2호: “석유정제업자, 석유수출입업자 또는 국제석유거래업자가 품질보정행위를 하는 경우” -/
def exempt (c : Case) : Bool := c.listedTrader && c.corrects

/-- “누구든지 다음 각 호의 가짜석유제품 제조 등의 행위를 하여서는 아니 된다.”
“1. 가짜석유제품을 제조ㆍ수입ㆍ저장ㆍ운송ㆍ보관 또는 판매하는 행위”
제2항의 “제1항에도 불구하고 다음 각 호의 경우는 제1항에 따른 가짜석유제품의 제조 등의 행위로 보지 아니한다.”는 조건에서 뺐다. -/
def r2 : Rule Case Norm where
  cite := "석유 및 석유대체연료 사업법 제29조제1항제1호"
  words := "가짜석유제품을 제조ㆍ수입ㆍ저장ㆍ운송ㆍ보관 또는 판매하는 행위"
  condition c := counterfeit c && !exempt c
  outcome := fun _ => .mustNot

/-- 이 결함은 두 규칙의 충돌만 다루며 빈틈은 주장하지 않는다. -/
def law : Law Case Norm Unit where
  rules := [r1, r2]
  clash := Norm.clash
  domain := fun _ => false

def correction : law.RuleId := ⟨0, by decide +kernel⟩
def counterfeitBan : law.RuleId := ⟨1, by decide +kernel⟩

/-- 정제업 등을 겸하지 않는 송유관관리자가 같은 유종의 등급이 다른 휘발유를 섞어 자동차용 휘발유의 품질을 맞춘다. -/
def witness : Case := ⟨false, true, true, true, true⟩

def fault : Fault law := .contradiction witness correction counterfeitBan

/-- `law.find`가 서른두 사례를 모두 검사해 이 충돌을 찾는다. -/
theorem found : fault ∈ law.find cases Enumeration.unit := by decide +kernel

theorem witnessed : fault.Holds := (law.mem_find_iff cases Enumeration.unit fault).1 found

theorem broken : ¬ law.Consistent := by
  intro consistent
  have ok := consistent witness correction counterfeitBan witnessed.1 witnessed.2.1
  rw [witnessed.2.2] at ok
  contradiction

theorem unsound : ¬ law.Sound := fault.unsound witnessed

/-- 제29조제2항의 명시 우선은 r2의 조건에 이미 반영했고 송유관관리자에게는 미치지 않는다.
제26조제1항이 제29조를 앞세우거나 뒤로 미루는 문구는 없고, 같은 판본이므로 신법 우선도 없다. -/
def precedence : Precedence law := {}

private theorem indexCases (i : law.RuleId) : i = correction ∨ i = counterfeitBan := by
  have bound : i.val < 2 := i.isLt
  have cases : i.val = correction.val ∨ i.val = counterfeitBan.val := by
    change i.val = 0 ∨ i.val = 1
    omega
  exact cases.imp Fin.ext Fin.ext

/-- 섞지 않는 보정과 보정이 아닌 제조가 있어 어느 규칙도 다른 규칙보다 좁지 않다. -/
private theorem noSpecificity (i j : law.RuleId) : ¬ law.MoreSpecific i j := by
  rcases indexCases i with rfl | rfl <;> rcases indexCases j with rfl | rfl
  · exact law.not_moreSpecific_of_same_coverage fun _ => Iff.rfl
  · intro narrower
    have impossible := narrower.1 ⟨false, true, true, false, false⟩ rfl
    change false = true at impossible
    cases impossible
  · intro narrower
    have impossible := narrower.1 ⟨false, false, false, true, true⟩ rfl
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
    ⟨⟨witnessed.1, fun i => noPreference canon i correction⟩,
      ⟨witnessed.2.1, fun i => noPreference canon i counterfeitBan⟩⟩

end KrLaw.Sound.Faults.FR00953
