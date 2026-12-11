import KrLaw.Sound.Resolution
import KrLaw.Sound.Search

namespace KrLaw.Sound.Faults.FR00566

/-!
공직선거법 (법령ID 001725) 제183조제2항, 제256조제3항제2호아목.
제256조제3항제2호아목은 “같은조제2항의 규정에 위반하여 … 표지외의 표시물을 달거나 붙이거나”
한 자를 처벌한다. 같은 조는 제183조(개표소)다. 그런데 제183조제2항은 표지를 달거나 붙일 의무와
양도ㆍ양여 금지만 두고, 투표소에 관한 제163조제2항과 달리 표지 외 표시물 금지를 두지 않는다.
위임을 받은 공직선거관리규칙(법령ID 006033) 제105조제1항도 “표지는 늘 잘 보이도록 달아야 하며,
표지의 규격 및 게재사항은 별지 제52호양식에 의한다.”고만 정해 다른 표시물을 금지하지 않는다.
-/

/-- 개표소에 출입하는 위원ㆍ직원ㆍ개표사무원ㆍ개표참관인 등이 한 행위. -/
inductive Case where
  /-- 표지를 하지 않고 출입함. -/
  | noBadge
  /-- 표지 외의 표시물을 달거나 붙임. -/
  | extraDisplay
  /-- 표지를 다른 사람에게 양도ㆍ양여함. -/
  | transfer
  deriving DecidableEq, Repr

def acts : Enumeration Case where
  values := [.noBadge, .extraDisplay, .transfer]
  complete a := by cases a <;> simp

/-- 제183조제2항이 금지하는 행위.
“중앙선거관리위원회규칙이 정하는 바에 따라 표지를 달거나 붙여야 하며, 이를 다른 사람에게 양도ㆍ양여할 수 없다.”
표지 외의 표시물을 다는 행위는 이 항의 금지에 들어 있지 않다. -/
def forbiddenBy183_2 : Case → Bool
  | .noBadge => true
  | .extraDisplay => false
  | .transfer => true

/-- 제256조제3항제2호아목 가운데 표지 외 표시물 갈래. 이 행위가 제183조제2항을 위반한 것이어야 한다. -/
def r1 : Rule Case Norm where
  cite := "공직선거법 제256조제3항제2호아목"
  words := "같은조제2항의 규정에 위반하여 표지를 하지 아니하거나 표지외의 표시물을 달거나 붙이거나 표지를 양도ㆍ양여하거나 하게 한 자"
  condition := fun act => act == .extraDisplay && forbiddenBy183_2 act
  outcome := fun _ => .must

/-- 같은 목의 표지 미착용 갈래. -/
def r2 : Rule Case Norm where
  cite := "공직선거법 제256조제3항제2호아목"
  words := "같은조제2항의 규정에 위반하여 표지를 하지 아니하거나"
  condition := fun act => act == .noBadge && forbiddenBy183_2 act
  outcome := fun _ => .must

/-- 같은 목의 양도ㆍ양여 갈래. -/
def r3 : Rule Case Norm where
  cite := "공직선거법 제256조제3항제2호아목"
  words := "표지를 양도ㆍ양여하거나 하게 한 자"
  condition := fun act => act == .transfer && forbiddenBy183_2 act
  outcome := fun _ => .must

def law : Law Case Norm Unit where
  rules := [r1, r2, r3]
  clash := Norm.clash
  domain := forbiddenBy183_2

def extraDisplayBranch : law.RuleId := ⟨0, by decide +kernel⟩

def fault : Fault law := .deadRule extraDisplayBranch

theorem found : fault ∈ law.find acts Enumeration.unit := by decide +kernel

theorem witnessed : fault.Holds :=
  (law.mem_find_iff acts Enumeration.unit fault).1 found

theorem broken : ¬ law.Live := by
  intro live
  obtain ⟨c, applies⟩ := live extraDisplayBranch
  exact witnessed c applies

theorem unsound : ¬ law.Sound := fault.unsound witnessed

/-- 우선 적용은 적용되지 않는 갈래를 살리지 못한다. -/
def precedence : Precedence law := {}

theorem genuine : precedence.grade ⟨fault, witnessed⟩ = .genuine :=
  (precedence.genuine_iff ⟨fault, witnessed⟩).2 fun _ cure => cure.2

end KrLaw.Sound.Faults.FR00566
