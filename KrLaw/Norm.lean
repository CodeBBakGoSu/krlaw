import KrLaw.Model

namespace KrLaw

/-- Permission includes rights and express exceptions. Power denotes authority to
make a decision, issue an order, or set rules. Other includes scope and deletion markers. -/
inductive NormKind where
  | duty
  | prohibition
  | permission
  | power
  | definition
  | penalty
  | procedure
  | other
deriving Repr, DecidableEq, BEq

/-- Article and paragraph numbers. For a citation, paragraph 0 means the whole article. -/
abbrev NormSite := Desig × Desig

/-- A human reading of a passage in one act. An unnumbered source paragraph uses 0. -/
structure Norm where
  art : Desig
  para : Desig
  kind : NormKind
  subject : String
  quote : String
  /-- For a penalty, the local provisions whose rules or orders it enforces. -/
  targets : List NormSite := []
deriving Repr

end KrLaw
