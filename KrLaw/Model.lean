/-!
# KrLaw v0: 모델

법령의 조문 하나하나를 Lean 값으로 옮기고, "인용은 존재하고 시행 중인 조문을
가리켜야 한다"는 규칙을 함수로 쓴다. 각 오류는 `decide +kernel` 로 닫히는 정리 하나가 된다.

* *조 번호* (`Desig`): `제n조의m` → `n * 100 + m` (`제7조의13` = `713`, `제8조` = `800`).
  가지번호가 99를 넘는 경우는 없다고 가정한다(넘으면 생성 단계에서 거부).
* *항 번호*: `①` = 1, `②` = 2 … 항이 표시되지 않은 단일 본문 조문은 `hasParas = false`.
* 조문은 생성 단계에서 정렬된 이진 탐색 트리로 만들어, 수천 개 조문 법령에서도
  커널이 몇 단계만에 찾거나 없음을 확인한다.
-/
namespace KrLaw

/-- 부호화한 조·항 번호. -/
abbrev Desig := Nat

/-- 정렬된 번호 집합 (이진 탐색 트리). -/
inductive DTree where
  | leaf
  | node (l : DTree) (k : Desig) (r : DTree)
deriving Repr

/-- 구조적 하강이라 커널이 계산할 수 있다. -/
def DTree.mem : DTree → Desig → Bool
  | .leaf, _ => false
  | .node l k r, x => if x < k then l.mem x else if k < x then r.mem x else true

/-- 현행 본문의 조문 하나. -/
structure Article where
  num : Desig
  /-- 본문이 "삭제 <날짜>" 뿐이면 `true`. -/
  deleted : Bool
  /-- 원문자 항 번호(①②…)가 있는 조문이면 `true`. 그때만 항을 검사한다. -/
  hasParas : Bool
  paras : DTree
  parasDeleted : DTree
deriving Repr

/-- 조문 트리, 조 번호 순. -/
inductive ATree where
  | leaf
  | node (l : ATree) (a : Article) (r : ATree)
deriving Repr

def ATree.find : ATree → Desig → Option Article
  | .leaf, _ => none
  | .node l a r, x => if x < a.num then l.find x else if a.num < x then r.find x else some a

/-- 인용의 대상이 되는 법령 (현행 본문 기준). -/
structure Act where
  /-- 폐지된 법령이면 `true`. -/
  repealed : Bool
  articles : ATree
deriving Repr

/-- 인용: 식별번호, 인용한 조 (0 = 법령 전체), 인용한 항 (0 = 없음). -/
structure Ref where
  id : Nat
  art : Desig
  para : Desig
deriving Repr

/-- 인용 검사 결과. -/
inductive Verdict where
  | ok
  | actRepealed
  | articleMissing
  | articleDeleted
  | paraMissing
  | paraDeleted
deriving Repr, DecidableEq

/-- 규칙: 인용은 존재하고 삭제되지 않은 조·항을 가리켜야 한다. -/
def check (t : Act) (r : Ref) : Verdict :=
  if t.repealed then .actRepealed else
  if r.art == 0 then .ok else
  match t.articles.find r.art with
  | none => .articleMissing
  | some a =>
    if a.deleted then .articleDeleted
    else if r.para == 0 || !a.hasParas then .ok
    else if a.parasDeleted.mem r.para then .paraDeleted
    else if a.paras.mem r.para then .ok
    else .paraMissing

/-- 깨진 인용만 골라낸다. 빈 리스트 = 모두 유효. -/
def broken (t : Act) (rs : List Ref) : List (Nat × Verdict) :=
  rs.filterMap fun r => match check t r with
    | .ok => none
    | v => some (r.id, v)

/-! ## 번호 매기기: 중복 -/

/-- 두 번 이상 나오는 번호 (본문 순서대로). -/
def duplicates : List Desig → List Desig
  | [] => []
  | a :: t => if t.contains a then a :: duplicates t else duplicates t

end KrLaw
