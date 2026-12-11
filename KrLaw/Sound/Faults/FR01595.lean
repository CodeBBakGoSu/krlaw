import KrLaw.Sound.Search
import KrLaw.Sound.Resolution

namespace KrLaw.Sound.Faults.FR01595

/-!
생활화학제품 및 살생물제의 안전관리에 관한 법률 (법령ID 013098) 제51조제1항·제2항.
제51조제1항은 제10조제1항·제6항의 확인·승인을 받은 자의 사망·양도·합병을 사유로 열거하지만,
승계되는 것은 "물질승인등 또는 제품승인등으로 인하여 발생한 권리ㆍ의무"뿐이다.
물질승인등·제품승인등은 제17조제1항·제26조제1항에서 살생물물질·살생물제품의 승인과 변경승인으로 정의된다.
-/

/-- 승계 사유가 생긴 사업자 한 명. -/
structure Case where
  /-- 제10조제1항·제6항에 따른 안전확인대상생활화학제품의 확인·승인을 받았다. -/
  householdConfirmation : Bool
  /-- 물질승인등 또는 제품승인등을 받았다(받은 것으로 보는 경우 포함). -/
  biocideApproval : Bool
  /-- 사망, 지위의 양도 또는 합병의 사유가 생겼다. -/
  successionEvent : Bool
  deriving DecidableEq

def cases : Enumeration Case where
  values := (Enumeration.bools 3).values.map fun f => ⟨f 0, f 1, f 2⟩
  complete c := by
    obtain ⟨a, b, d⟩ := c
    let f : Fin 3 → Bool := Fin.cases a (Fin.cases b (fun _ => d))
    exact List.mem_map.mpr ⟨f, (Enumeration.bools 3).complete f, rfl⟩

/-- 제51조제1항 서두가 열거한 지위에 승계 사유가 생긴 경우. 제51조제2항은 이 지위들을
모두 “승계한 자”의 통보 의무로 이어 받으므로 승계 여부에 답이 있어야 한다.
“제1항에 따라 제10조제1항ㆍ제6항에 따른 안전확인대상생활화학제품의 확인ㆍ승인, 물질승인등 또는 제품승인등을 받은 자의 지위를 승계한 자는” -/
def listedEvent (c : Case) : Bool :=
  c.successionEvent && (c.householdConfirmation || c.biocideApproval)

/-- 승계 효과는 물질승인등·제품승인등에서 생긴 권리·의무에만 미친다. -/
def r1 : Rule Case Bool where
  cite := "생활화학제품 및 살생물제의 안전관리에 관한 법률 제51조제1항"
  words := "제10조제1항ㆍ제6항에 따른 안전확인대상생활화학제품의 확인ㆍ승인, 물질승인등 또는 제품승인등을 받은(제16조제4항 전단에 따라 물질승인을 받은 것으로 보는 경우 및 제25조제4항 전단에 따라 제품승인을 받은 것으로 보는 경우를 포함한다. 이하 이 조에서 같다) 자의 사망, 그 지위의 양도 또는 합병의 사유가 있으면 물질승인등 또는 제품승인등으로 인하여 발생한 권리ㆍ의무는 상속인, 양수인 또는 합병 후 존속하는 법인이나 합병에 의하여 설립되는 법인이 승계한다."
  condition := fun c => c.successionEvent && c.biocideApproval
  outcome := fun _ => true

def law : Law Case Bool Unit where
  rules := [r1]
  clash := (· != ·)
  domain := listedEvent

/-- 안전확인대상생활화학제품의 확인만 받은 업체가 지위를 양도한 경우. -/
def witness : Case := ⟨true, false, true⟩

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

end KrLaw.Sound.Faults.FR01595
