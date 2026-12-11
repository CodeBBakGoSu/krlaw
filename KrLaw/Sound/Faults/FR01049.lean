import KrLaw.Sound.Search
import KrLaw.Sound.Resolution

namespace KrLaw.Sound.Faults.FR01049

/-!
부동산투자회사법 (법령ID 009205) 제11조제1항·제2항제2호·제3항.
제2항제2호는 주요 출자자가 갖추어야 할 요건으로 공정거래법이나 조세범 처벌법 위반으로
“벌금형 이상의 형을 선고받고 그 집행이 끝나거나 집행을 받지 아니하기로 확정된 후 5년이 지났을 것”을
적는다. 문언대로면 그런 형을 받은 적이 없는 출자자는 이 요건을 갖추지 못하고, 형을 받고 5년이 지난
출자자만 갖춘다. 바로 앞 제1호는 “제7조제2호부터 제6호까지의 어느 하나에 해당하지 아니할 것”처럼
결격을 부정형으로 적는다. 제11조제2항제3호의 대통령령 위임은 제2호와 관계가 없다.
-/

/-- 제11조제1항에 따라 적격성을 심사받는 주요 출자자에 관한 사례. -/
structure Case where
  /-- 「독점규제 및 공정거래에 관한 법률」 또는 「조세범 처벌법」 위반으로 벌금형 이상의 형을 선고받은 적이 있다. -/
  sentenced : Bool
  /-- 그 형의 집행이 끝났거나 집행을 받지 아니하기로 확정되었다. -/
  served : Bool
  /-- 그때부터 5년이 지났다. -/
  fiveYears : Bool
  deriving DecidableEq

def cases : Enumeration Case where
  values := (Enumeration.bools 3).values.map fun flags => ⟨flags 0, flags 1, flags 2⟩
  complete c := by
    obtain ⟨a, b, d⟩ := c
    let flags : Fin 3 → Bool := Fin.cases a (Fin.cases b (fun _ => d))
    exact List.mem_map.mpr ⟨flags, (Enumeration.bools 3).complete flags, rfl⟩

/-- “국토교통부장관은 제1항에 따라 주요 출자자의 적격성을 심사하는 경우에는 다음 각 호의 요건을 갖추었는지를 확인하여야 한다.”
“2. 「독점규제 및 공정거래에 관한 법률」 또는 「조세범 처벌법」을 위반하여 벌금형 이상의 형을 선고받고 그 집행이 끝나거나 집행을 받지 아니하기로 확정된 후 5년이 지났을 것”
결과는 제2호의 요건을 갖추었는지다. -/
def r1 : Rule Case Bool where
  cite := "부동산투자회사법 제11조제2항제2호"
  words := "2. 「독점규제 및 공정거래에 관한 법률」 또는 「조세범 처벌법」을 위반하여 벌금형 이상의 형을 선고받고 그 집행이 끝나거나 집행을 받지 아니하기로 확정된 후 5년이 지났을 것"
  condition := fun _ => true
  outcome c := c.sentenced && c.served && c.fiveYears

/-- 제11조제1항의 기준은 주요 출자자의 “적격성”이다. 제2호는 형의 집행 후 5년이 지나면 그 전력을
더 문제 삼지 않으므로, 그런 전력이 아예 없는 출자자가 이 요건에서 떨어지는 결과는 그 기준에 어긋난다. -/
def fitness (c : Case) (meets : Bool) : Bool := c.sentenced || meets

def law : Law Case Bool Unit where
  rules := [r1]
  clash := (· != ·)
  domain := fun _ => false
  purpose := fitness

def requirement : law.RuleId := ⟨0, by decide +kernel⟩

/-- 두 법을 위반해 형을 받은 적이 없는 출자자. -/
def witness : Case := ⟨false, false, false⟩

def fault : Fault law := .inverted witness requirement

/-- `law.find`가 여덟 사례를 모두 검사해 이 목적 위반을 찾는다. -/
theorem found : fault ∈ law.find cases Enumeration.unit := by decide +kernel

theorem witnessed : fault.Holds := (law.mem_find_iff cases Enumeration.unit fault).1 found

theorem broken : ¬ law.Faithful := by
  intro faithful
  have ok := faithful witness requirement witnessed.1
  rw [witnessed.2] at ok
  contradiction

theorem unsound : ¬ law.Sound := fault.unsound witnessed

/-- 규칙이 하나뿐이고 우선 조항도 없다. -/
def precedence : Precedence law := {}

private theorem only (i : law.RuleId) : i = requirement :=
  Fin.ext (by have : i.val < 1 := i.isLt; change i.val = 0; omega)

private theorem noPreference (canon : Canon) (i j : law.RuleId) :
    ¬ precedence.Prefers canon witness i j := by
  rintro (⟨_, _, _, clauseMem, _⟩ | ⟨_, _, clashes, _, _⟩)
  · exact List.not_mem_nil clauseMem
  · rw [only i, only j] at clashes
    exact absurd clashes (by decide +kernel)

theorem genuine : precedence.grade ⟨fault, witnessed⟩ = .genuine := by
  apply (precedence.genuine_iff ⟨fault, witnessed⟩).2
  intro canon cure
  have ok := cure.2.2 requirement ⟨witnessed.1, fun j => noPreference canon j requirement⟩
  rw [witnessed.2] at ok
  contradiction

end KrLaw.Sound.Faults.FR01049
