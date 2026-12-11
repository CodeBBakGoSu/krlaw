import KrLaw.Model

namespace KrLaw.Refs

/-- The structure of an API snapshot and the dates used when selecting it. -/
structure Target where
  id : String
  effectiveFrom : Nat
  asOf : Nat
  act : Act
  /-- Article numbers with an effective date later than `asOf`. -/
  futureArticles : DTree

inductive CitationKind where
  | external
  | internal

/-- One occurrence in the citing act. `ref.id` is its ordinal within that act. -/
structure Citation where
  kind : CitationKind
  sourceArticle : Desig
  target : Target
  ref : Ref

/-- An explicit paragraph citation requires a numbered paragraph in the target article. -/
def Citation.validAt (date : Nat) (citation : Citation) : Bool :=
  let target := citation.target
  let ref := citation.ref
  target.asOf == date &&
    decide (target.effectiveFrom ≤ date) &&
    ref.art != 0 &&
    !target.futureArticles.mem ref.art &&
    decide (check target.act ref = .ok) &&
    (ref.para == 0 || (target.act.articles.find ref.art).any (·.hasParas))

end KrLaw.Refs
