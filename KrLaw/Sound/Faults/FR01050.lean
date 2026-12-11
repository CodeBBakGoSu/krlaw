import KrLaw.Sound.Search

namespace KrLaw.Sound.Faults.FR01050

/-!
부동산투자회사법 (법령ID 009205) 제16조제1항·제2항. 게시 결과와 인용 법률이
달라 검토표와 원문에서 확인했다. 제16조제1항에 따라 주식소유한도를 초과한
사례에서 제16조제2항에 따라 의결권 제한을 준용하는지 살핀다.
-/

/-- 국민연금공단인지, 대통령령으로 정하는 주주인지, 주식소유한도를 초과했는지 기록한다. -/
structure Case where
  pensionService : Bool
  designatedShareholder : Bool
  exceedsLimit : Bool
  deriving DecidableEq

def shareholders : Enumeration Case where
  values := (Enumeration.bools 3).values.map fun flags => ⟨flags 0, flags 1, flags 2⟩
  complete shareholder := by
    obtain ⟨pensionService, designatedShareholder, exceedsLimit⟩ := shareholder
    let flags : Fin 3 → Bool :=
      Fin.cases pensionService (Fin.cases designatedShareholder (fun _ => exceedsLimit))
    exact List.mem_map.mpr ⟨flags, (Enumeration.bools 3).complete flags, rfl⟩

/-- 제16조제1항: "국민연금공단과 그 밖에 대통령령으로 정하는 주주에 대하여는 제15조제1항을 적용하지 아니한다." -/
def exemptUnderParagraph1 (shareholder : Case) : Bool :=
  shareholder.pensionService || shareholder.designatedShareholder

def mainCondition (shareholder : Case) : Bool :=
  exemptUnderParagraph1 shareholder && shareholder.exceedsLimit

def proviso (shareholder : Case) : Bool :=
  (shareholder.pensionService || shareholder.designatedShareholder) && shareholder.exceedsLimit

theorem mainCondition_eq_proviso (shareholder : Case) :
    mainCondition shareholder = proviso shareholder :=
  rfl

/-- “제1항에 따라 1인당 주식소유한도를 초과하여 주식을 소유한 경우에는 제15조제2항을 준용한다.” -/
def r1 : Rule Case Bool where
  cite := "부동산투자회사법 제16조제2항 본문"
  words := "제1항에 따라 1인당 주식소유한도를 초과하여 주식을 소유한 경우에는 제15조제2항을 준용한다."
  condition := fun shareholder => mainCondition shareholder && !(proviso shareholder)
  outcome := fun _ => true

/-- “다만, 국민연금공단과 그 밖에 대통령령으로 정하는 주주가 1인당 주식소유한도를 초과하여 주식을 소유한 경우에는 그러하지 아니하다.” -/
def r2 : Rule Case Bool where
  cite := "부동산투자회사법 제16조제2항 단서"
  words := "다만, 국민연금공단과 그 밖에 대통령령으로 정하는 주주가 1인당 주식소유한도를 초과하여 주식을 소유한 경우에는 그러하지 아니하다."
  condition := proviso
  outcome := fun _ => false

def law : Law Case Bool Unit where
  rules := [r1, r2]
  clash := (· != ·)
  domain := mainCondition

def mainRule : law.RuleId := ⟨0, by decide +kernel⟩

private theorem mainRule_inactive (shareholder : Case) :
    ¬ law.Applies shareholder mainRule := by
  intro applies
  have condition : (mainCondition shareholder && !(proviso shareholder)) = true := applies
  rw [← mainCondition_eq_proviso shareholder] at condition
  cases h : mainCondition shareholder <;> simp [h] at condition

def fault : Fault law := .deadRule mainRule

theorem witnessed : fault.Holds := mainRule_inactive

theorem broken : ¬ law.Live := by
  intro live
  obtain ⟨shareholder, applies⟩ := live mainRule
  exact mainRule_inactive shareholder applies

theorem unsound : ¬ law.Sound := fault.unsound witnessed

theorem found : fault ∈ law.find shareholders Enumeration.unit := by decide +kernel

end KrLaw.Sound.Faults.FR01050
