import KrLaw.Sound.Closure

/-!
# 가상 사례: 시장의 경보 발령

시 관할 경보의 승인 목록을 기본 금지로 읽는다. 별도 조항은 위험이 임박하면 시장에게
같은 경보의 발령을 의무로 정한다. 관할 안에서 승인되지 않은 긴급 경보가 충돌 사례다.
-/

namespace KrLaw.Sound.Examples.Closure

structure Alert where
  municipal : Bool
  approved : Bool
  imminent : Bool

def listedPermission : Rule Alert Norm where
  cite := "가상 제1조"
  words := "시장은 시 관할에서 승인된 경보만 발령할 수 있다."
  condition c := c.municipal && c.approved
  outcome _ := .may

def urgentDuty : Rule Alert Norm where
  cite := "가상 제2조"
  words := "시장은 위험이 임박하면 경보를 발령하여야 한다."
  condition c := c.imminent
  outcome _ := .must

/-- 가상 제3조의 목적은 임박한 위험을 알리는 경보의 발령을 보장하는 데 있다. -/
def purpose (c : Alert) : Norm → Bool
  | .mustNot => !c.imminent
  | _ => true

def permissions : Law Alert Norm Unit where
  rules := [listedPermission]
  clash := Norm.clash
  domain c := c.municipal
  purpose := purpose

def witness : Alert := ⟨true, false, true⟩

private theorem witness_unlisted : ∀ i, ¬ permissions.Applies witness i := by
  intro i applies
  change [listedPermission][i.val].condition witness = true at applies
  rw [List.getElem_singleton] at applies
  exact Bool.noConfusion applies

theorem rawGap : (Fault.gap (L := permissions) witness).Holds :=
  ⟨rfl, witness_unlisted⟩

theorem openPermits :
    (permissions.close .openDefault).Applies witness (permissions.residualId .openDefault) ∧
      ((permissions.close .openDefault).rule (permissions.residualId .openDefault)).outcome
        witness = .may :=
  ⟨(permissions.residual_applies_iff .openDefault witness).mpr ⟨rfl, witness_unlisted⟩, rfl⟩

theorem listedPermissionBlocksDefault (mode : KrLaw.Sound.Closure) :
    ¬ (permissions.close mode).Applies { witness with approved := true }
      (permissions.residualId mode) := by
  intro applies
  have covered := (permissions.residual_applies_iff mode _).mp applies
  exact covered.2 ⟨0, by decide +kernel⟩ rfl

theorem outsidePermissionScope :
    ¬ (permissions.close .closedDefault).Applies { witness with municipal := false }
      (permissions.residualId .closedDefault) := by
  intro applies
  have inside := (permissions.residual_applies_iff .closedDefault _).mp applies |>.1
  exact Bool.noConfusion inside

def law : Law Alert Norm Unit := permissions.closeWithDuties [urgentDuty]

def fault : Fault law := permissions.dutyOutsidePermissionsFault [urgentDuty] witness 0

theorem complete : law.Complete := permissions.closeWithDuties_complete [urgentDuty]

theorem witnessed : fault.Holds :=
  permissions.duty_outside_permissions [urgentDuty] witness 0
    (inScope := rfl) (uncovered := witness_unlisted) (dutyApplies := rfl)
    (requires := rfl) (normClash := rfl)

theorem unsound : ¬ law.Sound := fault.unsound witnessed

theorem inverted :
    (Fault.inverted (L := permissions.close .closedDefault) witness
      (permissions.residualId .closedDefault)).Holds :=
  permissions.closedDefault_inverted witness rfl witness_unlisted rfl

end KrLaw.Sound.Examples.Closure
