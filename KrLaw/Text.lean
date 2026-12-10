/-!
# KrLaw v0: 문언 검사

* `validDate` : 인용된 날짜가 달력에 존재하는가 ("2020. 4. 31." 같은 오기).
* `repeated`  : 같은 어절이 연달아 나오는 위치 ("및 및").
* `expiredAtPromulgation` : 공포일에 이미 지난 기한.

날짜는 `YYYYMMDD` 자연수로 다룬다.
-/
namespace KrLaw.Text

def isLeap (y : Nat) : Bool := (y % 4 == 0 && y % 100 != 0) || y % 400 == 0

def daysIn (y m : Nat) : Nat :=
  match m with
  | 1 | 3 | 5 | 7 | 8 | 10 | 12 => 31
  | 4 | 6 | 9 | 11 => 30
  | 2 => if isLeap y then 29 else 28
  | _ => 0

/-- 연·월·일이 실제 달력 날짜인가. -/
def validDate (y m d : Nat) : Bool := 1 ≤ d && d ≤ daysIn y m

/-- 같은 어절이 바로 이어지는 위치(앞 어절의 색인). -/
def repeated (ws : List String) : List Nat :=
  let rec go : List String → Nat → List Nat
    | a :: b :: t, i => if a == b then i :: go (b :: t) (i + 1) else go (b :: t) (i + 1)
    | _, _ => []
  go ws 0

/-- 기한(`deadline`)이 공포일(`promulgated`)보다 앞서면 지킬 수 없다. -/
def expiredAtPromulgation (deadline promulgated : Nat) : Bool := deadline < promulgated

example : validDate 2024 2 29 = true := by decide
example : validDate 2023 2 29 = false := by decide
example : validDate 2020 4 31 = false := by decide
example : repeated ["다음", "및", "및", "각"] = [1] := by decide +kernel

end KrLaw.Text
