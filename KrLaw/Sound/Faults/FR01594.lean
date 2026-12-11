import KrLaw.Sound.Search
import KrLaw.Sound.Resolution

namespace KrLaw.Sound.Faults.FR01594

/-!
생활화학제품 및 살생물제의 안전관리에 관한 법률 제3조제6호·제49조제2항.
제49조제2항 본문은 살생물제(살생물처리제품 포함)를 제조·수입하는 자에게 보고를 명하지만,
보고할 자료를 정하는 제1호·제2호는 살생물물질과 안전확인대상생활화학제품·살생물제품만 다룬다.
-/

/-- 해당 물품을 제조하거나 수입하는 자 한 명. 제조·수입 사실은 모든 사례에 전제한다. -/
structure Case where
  /-- 안전확인대상생활화학제품을 제조·수입한다. -/
  safetyProduct : Bool
  /-- 살생물물질을 제조·수입한다. -/
  substance : Bool
  /-- 살생물제품을 제조·수입한다. -/
  biocidalProduct : Bool
  /-- 살생물처리제품을 제조·수입한다. -/
  treatedArticle : Bool
  /-- 제49조제3항에 따라 보고를 면제받았다. -/
  exempted : Bool
  deriving DecidableEq

def cases : Enumeration Case where
  values := (Enumeration.bools 5).values.map fun f => ⟨f 0, f 1, f 2, f 3, f 4⟩
  complete c := by
    obtain ⟨a, b, d, e, g⟩ := c
    let f : Fin 5 → Bool := Fin.cases a (Fin.cases b (Fin.cases d (Fin.cases e (fun _ => g))))
    exact List.mem_map.mpr ⟨f, (Enumeration.bools 5).complete f, rfl⟩

/-- 제3조제6호: “"살생물제"(殺生物劑)란 살생물물질, 살생물제품 및 살생물처리제품을 말한다.” -/
def biocide (c : Case) : Bool := c.substance || c.biocidalProduct || c.treatedArticle

/-- 제49조제2항 본문이 보고 의무를 지우는 범위. 정한 자료를 보고하도록 답을 내야 한다.
“안전확인대상생활화학제품 또는 살생물제를 제조하거나 수입하는 자는 다음 각 호의 구분에 따른 자료를 2년마다 기후에너지환경부장관에게 보고하여야 한다.” -/
def reportDue (c : Case) : Bool := (c.safetyProduct || biocide c) && !c.exempted

def r1 : Rule Case Norm where
  cite := "생활화학제품 및 살생물제의 안전관리에 관한 법률 제49조제2항제1호"
  words := "1. 살생물물질을 제조하거나 수입하는 자: 제조 또는 수입한 살생물물질의 명칭과 양"
  condition := fun c => c.substance && !c.exempted
  outcome := fun _ => .must

def r2 : Rule Case Norm where
  cite := "생활화학제품 및 살생물제의 안전관리에 관한 법률 제49조제2항제2호"
  words := "2. 안전확인대상생활화학제품 또는 살생물제품을 제조하거나 수입하는 자: 제조 또는 수입한 제품의 제품명 및 수량, 제품에 들어있는 중점관리물질 및 살생물물질의 명칭과 양"
  condition := fun c => (c.safetyProduct || c.biocidalProduct) && !c.exempted
  outcome := fun _ => .must

def law : Law Case Norm Unit where
  rules := [r1, r2]
  clash := Norm.clash
  domain := reportDue

/-- 살생물처리제품만 수입하고 면제받지 않은 자. -/
def witness : Case := ⟨false, false, false, true, false⟩

def fault : Fault law := .gap witness

theorem found : fault ∈ law.find cases Enumeration.unit := by decide +kernel

theorem witnessed : fault.Holds := (law.mem_find_iff cases Enumeration.unit fault).1 found

theorem broken : ¬ law.Complete := by
  intro complete
  obtain ⟨i, applies⟩ := complete witness witnessed.1
  exact witnessed.2 i applies

theorem unsound : ¬ law.Sound := fault.unsound witnessed

/-- 우선 적용은 적용되는 규칙의 순서를 정할 뿐 빈틈을 메우지 못한다. -/
def precedence : Precedence law := {}

theorem genuine : precedence.grade ⟨fault, witnessed⟩ = .genuine :=
  (precedence.genuine_iff ⟨fault, witnessed⟩).2 fun _ cure => cure.2

end KrLaw.Sound.Faults.FR01594
