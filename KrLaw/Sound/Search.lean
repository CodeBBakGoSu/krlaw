import KrLaw.Sound.Kernel
import KrLaw.Sound.Enumeration

namespace KrLaw.Sound

variable {Case Out Meaning : Type}

/-- Equality of the observations on which the seven checks depend. -/
structure Law.Agrees (L : Law Case Out Meaning) (a b : Case) : Prop where
  domain : L.domain a = L.domain b
  condition : ∀ i, (L.rule i).condition a = (L.rule i).condition b
  clash : ∀ i j, L.clash ((L.rule i).outcome a) ((L.rule j).outcome a) =
    L.clash ((L.rule i).outcome b) ((L.rule j).outcome b)
  feasible : ∀ i, L.feasible a ((L.rule i).outcome a) = L.feasible b ((L.rule i).outcome b)
  accepts : ∀ i m, (L.definition i).accepts a m = (L.definition i).accepts b m
  purpose : ∀ i, L.purpose a ((L.rule i).outcome a) = L.purpose b ((L.rule i).outcome b)

/-- A finite representative list, possibly for a type of cases that is infinite. -/
structure Samples (L : Law Case Out Meaning) where
  values : List Case
  representative : Case → Case
  mem : ∀ c, representative c ∈ values
  agrees : ∀ c, L.Agrees (representative c) c

def Enumeration.toSamples (cases : Enumeration Case) (L : Law Case Out Meaning) : Samples L where
  values := cases.values
  representative := id
  mem := cases.complete
  agrees _ := ⟨rfl, fun _ => rfl, fun _ _ => rfl, fun _ => rfl, fun _ _ => rfl, fun _ => rfl⟩

namespace Fault

variable {L : Law Case Out Meaning}

/-- A case-based fault is at one of the listed cases. Dead rules have no case witness. -/
def On (cases : List Case) : Fault L → Prop
  | .deadRule _ => True
  | .contradiction c _ _ | .gap c | .unmeetableDuty c _ | .circular c
  | .conflictingDefinition c _ _ | .inverted c _ => c ∈ cases

def mapCase (representative : Case → Case) : Fault L → Fault L
  | .contradiction c i j => .contradiction (representative c) i j
  | .gap c => .gap (representative c)
  | .deadRule i => .deadRule i
  | .unmeetableDuty c i => .unmeetableDuty (representative c) i
  | .circular c => .circular (representative c)
  | .conflictingDefinition c i j => .conflictingDefinition (representative c) i j
  | .inverted c i => .inverted (representative c) i

theorem representative_holds_iff (cases : Samples L) (f : Fault L) :
    (f.mapCase cases.representative).Holds ↔ f.Holds := by
  cases f <;>
    simp [mapCase, Holds, Law.Applies, Law.Satisfies, Law.DefinitionConflict, Law.Accepts,
      (cases.agrees _).condition, (cases.agrees _).domain, (cases.agrees _).clash,
      (cases.agrees _).feasible, (cases.agrees _).accepts, (cases.agrees _).purpose]

end Fault

namespace Law

variable (L : Law Case Out Meaning)

private def ruleIds : List L.RuleId := List.finRange _
private def definitionIds : List L.DefinitionId := List.finRange _

@[simp] private theorem mem_ruleIds (i : L.RuleId) : i ∈ L.ruleIds := List.mem_finRange i
@[simp] private theorem mem_definitionIds (i : L.DefinitionId) : i ∈ L.definitionIds := List.mem_finRange i

private def admissibleMeanings (meanings : Enumeration Meaning) (c : Case) : List Meaning :=
  meanings.values.filter fun m => L.definitionIds.all fun i => (L.definition i).accepts c m

@[simp] private theorem mem_admissibleMeanings (meanings : Enumeration Meaning) (c : Case) (m : Meaning) :
    m ∈ L.admissibleMeanings meanings c ↔ L.Satisfies c m := by
  simp [admissibleMeanings, meanings.complete, Satisfies, Accepts]

private def check [DecidableEq Meaning] (cases : List Case) (meanings : Enumeration Meaning) : Fault L → Bool
  | .contradiction c i j => (L.rule i).condition c && (L.rule j).condition c &&
      L.clash ((L.rule i).outcome c) ((L.rule j).outcome c)
  | .gap c => L.domain c && L.ruleIds.all fun i => !(L.rule i).condition c
  | .deadRule i => cases.all fun c => !(L.rule i).condition c
  | .unmeetableDuty c i => (L.rule i).condition c && !L.feasible c ((L.rule i).outcome c)
  | .circular c =>
    let admitted := L.admissibleMeanings meanings c
    admitted.isEmpty || admitted.any fun m => admitted.any fun n => decide (m ≠ n)
  | .conflictingDefinition c i j =>
    let a := (L.definition i).accepts c
    let b := (L.definition j).accepts c
    (meanings.values.any a) && (meanings.values.any b) && !(meanings.values.any fun m => a m && b m)
  | .inverted c i => (L.rule i).condition c && !L.purpose c ((L.rule i).outcome c)

private theorem check_iff [DecidableEq Meaning] (cases : Samples L) (meanings : Enumeration Meaning) (f : Fault L) :
    L.check cases.values meanings f = true ↔ f.Holds := by
  cases f with
  | deadRule i =>
    simp only [check, Fault.Holds, List.all_eq_true, Bool.not_eq_true, Bool.not_eq_true', Applies]
    constructor
    · intro dead c
      rw [← (cases.agrees c).condition i]
      exact dead _ (cases.mem c)
    · exact fun dead c _ => dead c
  | circular c =>
    simp [check, Fault.Holds, List.eq_nil_iff_forall_not_mem, not_exists]
  | conflictingDefinition c i j =>
    simp [check, Fault.Holds, DefinitionConflict, Accepts, meanings.complete, and_assoc]
  | contradiction | gap | unmeetableDuty | inverted =>
    simp [check, Fault.Holds, Applies, and_assoc]

private def candidates (cases : List Case) : List (Fault L) :=
  (L.ruleIds.map Fault.deadRule) ++ cases.flatMap fun c =>
    [.gap c, .circular c] ++
    (L.ruleIds.flatMap fun i => [.unmeetableDuty c i, .inverted c i] ++
      L.ruleIds.map (Fault.contradiction c i)) ++
    (L.definitionIds.flatMap fun i => L.definitionIds.map (Fault.conflictingDefinition c i))

private theorem mem_candidates_iff (cases : List Case) (f : Fault L) :
    f ∈ L.candidates cases ↔ f.On cases := by
  cases f <;> simp [candidates, Fault.On]

/-- Return every true fault on the sample points and every dead rule in the whole law. -/
def findSamples [DecidableEq Meaning] (cases : Samples L) (meanings : Enumeration Meaning) : List (Fault L) :=
  (L.candidates cases.values).filter (L.check cases.values meanings)

theorem mem_findSamples_iff [DecidableEq Meaning] (cases : Samples L) (meanings : Enumeration Meaning)
    (f : Fault L) : f ∈ L.findSamples cases meanings ↔ f.On cases.values ∧ f.Holds := by
  simp only [findSamples, List.mem_filter, L.mem_candidates_iff, L.check_iff cases]

/-- Every actual fault, at the representative of its case, occurs in the result. -/
theorem findSamples_complete [DecidableEq Meaning] (cases : Samples L) (meanings : Enumeration Meaning)
    (f : Fault L) : f.mapCase cases.representative ∈ L.findSamples cases meanings ↔ f.Holds := by
  rw [L.mem_findSamples_iff, Fault.representative_holds_iff]
  have on : (f.mapCase cases.representative).On cases.values := by
    cases f <;> simp [Fault.mapCase, Fault.On, cases.mem]
  exact and_iff_right on

/-- Exhaustive search over a listed finite type, for example `Enumeration.bools n`. -/
def find [DecidableEq Meaning] (cases : Enumeration Case) (meanings : Enumeration Meaning) : List (Fault L) :=
  L.findSamples (cases.toSamples L) meanings

theorem mem_find_iff [DecidableEq Meaning] (cases : Enumeration Case) (meanings : Enumeration Meaning)
    (f : Fault L) : f ∈ L.find cases meanings ↔ f.Holds := by
  rw [find, L.mem_findSamples_iff]
  have on : f.On cases.values := by cases f <;> simp [Fault.On, cases.complete]
  exact and_iff_right on

theorem findSamples_eq_nil_iff [DecidableEq Meaning] (cases : Samples L) (meanings : Enumeration Meaning) :
    L.findSamples cases meanings = [] ↔ L.Sound := by
  rw [sound_iff_no_fault]
  constructor
  · intro empty f h
    have found := (L.findSamples_complete cases meanings f).2 h
    rw [empty] at found
    exact List.not_mem_nil found
  · intro noFault
    exact List.eq_nil_iff_forall_not_mem.2 fun f found => noFault f ((L.mem_findSamples_iff cases meanings f).1 found).2

theorem find_eq_nil_iff [DecidableEq Meaning] (cases : Enumeration Case) (meanings : Enumeration Meaning) :
    L.find cases meanings = [] ↔ L.Sound := L.findSamples_eq_nil_iff (cases.toSamples L) meanings

end Law

end KrLaw.Sound
