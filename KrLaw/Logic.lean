import KrLaw.Norm

namespace KrLaw.Logic

/-- Distinct (penalty source, sanctioned target) pairs, in annotation order. -/
def penaltyTargets (norms : List Norm) : List (NormSite × NormSite) :=
  (norms.flatMap fun n =>
    if n.kind == .penalty then n.targets.map fun target => ((n.art, n.para), target)
    else []).eraseDups

private def liveTarget (act : Act) (target : NormSite) : Bool :=
  target.1 != 0 && check act ⟨0, target.1, target.2⟩ == .ok &&
    -- Model.check also accepts a paragraph number on an unnumbered article.
    (target.2 == 0 || (act.articles.find target.1).any (·.hasParas))

/-- Kinds a penalty can enforce. Besides duties and prohibitions this includes
conditional permissions ("…의 경우에만 수집할 수 있다" forbids collecting otherwise)
and powers (a penalty for disobeying an order issued under the power).
Penalties count too: 양벌규정 and 과태료 부과ㆍ징수 provisions cite other penalty provisions. -/
def _root_.KrLaw.NormKind.ruleBearing : NormKind → Bool
  | .duty | .prohibition | .permission | .power | .penalty => true
  | _ => false

/-- Flag a penalty citing a live provision that holds only definitions, procedures,
delegations or other non-rule text. The check is at paragraph granularity.
A whole-article target is satisfied by any of its paragraphs. -/
def penaltyWithoutRule (act : Act) (norms : List Norm) (source target : NormSite) : Bool :=
  (penaltyTargets norms).contains (source, target) && liveTarget act target &&
    !(norms.any fun n =>
      n.art == target.1 && (target.2 == 0 || n.para == target.2) && n.kind.ruleBearing)

/-- Flag explicit deletions. Missing provisions are handled by the reference checks. -/
def penaltyOnDeleted (act : Act) (norms : List Norm) (source target : NormSite) : Bool :=
  match check act ⟨0, target.1, target.2⟩ with
  | .articleDeleted | .paraDeleted => (penaltyTargets norms).contains (source, target)
  | _ => false

end KrLaw.Logic
