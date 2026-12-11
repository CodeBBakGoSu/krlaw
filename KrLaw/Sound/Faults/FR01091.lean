import KrLaw.Sound.Search
import KrLaw.Sound.Resolution

namespace KrLaw.Sound.Faults.FR01091

/-!
채무자 회생 및 파산에 관한 법률 (법령ID 009930) 제161조제1항제3호, 제166조, 제174조제1항·제4항.
주주ㆍ지분권자도 회생채권에 이의를 낼 수 있고(제161조제1항제3호), 그 이의가 있으면 제166조에 따른
확정이 막힌다. 집행권원이 있는 채권에 대한 이의는 소송으로만 주장할 수 있고(제174조제1항), 기간 안에
소송을 하지 않았을 때의 결과를 제174조제4항이 정한다. 그러나 그 결과는 이의자가 회생채권자ㆍ회생담보권자인
때와 관리인인 때뿐이고, 주주ㆍ지분권자가 이의자인 때는 빠져 있다.
-/

/-- 확정을 막는 이의를 낸 자. 채무자의 이의는 제166조의 확정을 막지 않으므로 제외한다. -/
inductive Objector where
  | administrator
  | creditor
  | shareholder
  deriving DecidableEq

/-- 집행력 있는 집행권원이나 종국판결이 있는 회생채권에 이의가 제출되었고, 제174조제3항이 준용하는
기간 안에 이의자가 소송으로 이의를 주장하거나 소송절차를 수계하지 않은 사례. -/
structure Case where
  /-- 그 이의를 낸 자. -/
  objector : Objector
  deriving DecidableEq

def cases : Enumeration Case where
  values := [⟨.administrator⟩, ⟨.creditor⟩, ⟨.shareholder⟩]
  complete c := by
    obtain ⟨o⟩ := c
    cases o <;> decide

/-- 기간이 지난 이의의 처리. -/
inductive Effect where
  | noObjection
  | recognised
  deriving DecidableEq

/-- “이의자가 회생채권자 또는 회생담보권자인 때에는 제161조제1항 또는 제164조제2항의 규정에 의한 이의는 없었던 것으로 보며” -/
def r1 : Rule Case Effect where
  cite := "채무자 회생 및 파산에 관한 법률 제174조제4항"
  words := "이의자가 회생채권자 또는 회생담보권자인 때에는 제161조제1항 또는 제164조제2항의 규정에 의한 이의는 없었던 것으로 보며"
  condition c := c.objector == .creditor
  outcome := fun _ => .noObjection

/-- “이의자가 관리인인 때에는 관리인이 그 회생채권 또는 회생담보권을 인정한 것으로 본다.” -/
def r2 : Rule Case Effect where
  cite := "채무자 회생 및 파산에 관한 법률 제174조제4항"
  words := "이의자가 관리인인 때에는 관리인이 그 회생채권 또는 회생담보권을 인정한 것으로 본다."
  condition c := c.objector == .administrator
  outcome := fun _ => .recognised

/-- 제166조는 “관리인ㆍ회생채권자ㆍ회생담보권자ㆍ주주ㆍ지분권자의 이의가 없는 때에는” 권리가
확정된다고 하므로, 기간이 지난 모든 이의에 대해 그 처리가 정해져야 한다. -/
def law : Law Case Effect Unit where
  rules := [r1, r2]
  clash := fun _ _ => false
  domain := fun _ => true

/-- 집행권원이 있는 회생채권에 주주만 이의를 내고 소송을 하지 않은 경우. -/
def witness : Case := ⟨.shareholder⟩

def fault : Fault law := .gap witness

/-- `law.find`가 세 사례를 모두 검사해 이 빈틈을 찾는다. -/
theorem found : fault ∈ law.find cases Enumeration.unit := by decide +kernel

theorem witnessed : fault.Holds := (law.mem_find_iff cases Enumeration.unit fault).1 found

theorem broken : ¬ law.Complete := by
  intro complete
  obtain ⟨i, applies⟩ := complete witness witnessed.1
  exact witnessed.2 i applies

theorem unsound : ¬ law.Sound := fault.unsound witnessed

/-- 우선 적용은 적용되는 규칙이 없는 사례를 채우지 못한다. -/
def precedence : Precedence law := {}

theorem genuine : precedence.grade ⟨fault, witnessed⟩ = .genuine :=
  (precedence.genuine_iff ⟨fault, witnessed⟩).2 fun _ cure => cure.2

end KrLaw.Sound.Faults.FR01091
