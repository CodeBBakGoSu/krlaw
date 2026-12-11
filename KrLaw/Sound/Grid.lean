import KrLaw.Sound.Measures
import KrLaw.Sound.Search

namespace KrLaw.Sound

variable {n : Nat} {Out Meaning : Type}

/-- Certify a threshold grid by showing that replacing a case by its grid point
preserves the observations of the law. -/
def Thresholds.samples (K : Thresholds n) (L : Law (Measures n) Out Meaning)
    (stable : ∀ x, L.Agrees (K.representative x) x) : Samples L where
  values := K.grid
  representative := K.representative
  mem := K.representative_mem
  agrees := stable

namespace Law

variable (L : Law (Measures n) Out Meaning) (K : Thresholds n)
  (stable : ∀ x, L.Agrees (K.representative x) x)

def findGrid [DecidableEq Meaning] (meanings : Enumeration Meaning) : List (Fault L) :=
  L.findSamples (K.samples L stable) meanings

theorem mem_findGrid_iff [DecidableEq Meaning] (meanings : Enumeration Meaning) (f : Fault L) :
    f ∈ L.findGrid K stable meanings ↔ f.On K.grid ∧ f.Holds :=
  L.mem_findSamples_iff (K.samples L stable) meanings f

/-- A fault at any combination of natural numbers appears at its grid representative. -/
theorem findGrid_complete [DecidableEq Meaning] (meanings : Enumeration Meaning) (f : Fault L) :
    f.mapCase K.representative ∈ L.findGrid K stable meanings ↔ f.Holds :=
  L.findSamples_complete (K.samples L stable) meanings f

/-- An empty grid result proves soundness over every value, including values above the last cut. -/
theorem findGrid_eq_nil_iff [DecidableEq Meaning] (meanings : Enumeration Meaning) :
    L.findGrid K stable meanings = [] ↔ L.Sound :=
  L.findSamples_eq_nil_iff (K.samples L stable) meanings

end Law

end KrLaw.Sound
