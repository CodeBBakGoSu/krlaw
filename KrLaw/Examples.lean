import KrLaw.Gen.A011357
import KrLaw.Gen.A001444

/-!
# 커널이 검증하는 예제

`a011357` 은 「개인정보 보호법」(법령ID 011357)의 law.go.kr API 현행 본문
(시행일자 2026-09-11)에서 `scripts/gen_lean.py --api 011357` 로 생성했다.
-/
namespace KrLaw.Examples
open KrLaw KrLaw.Gen

/-- 제8조는 "삭제 <2020.2.4>": 이 조를 인용하면 깨진 인용이다. -/
theorem pipa_art8_deleted : check a011357 ⟨1, 800, 0⟩ = .articleDeleted := by decide +kernel

/-- 제7조제3항도 2020. 2. 4. 삭제되었다. -/
theorem pipa_art7_para3_deleted : check a011357 ⟨2, 700, 3⟩ = .paraDeleted := by decide +kernel

/-- 대조군: 제2조는 존재하고 시행 중이다. -/
theorem pipa_art2_ok : check a011357 ⟨3, 200, 0⟩ = .ok := by decide +kernel

/-- 제7조의1 이라는 조문은 없다. -/
theorem pipa_art7_1_missing : check a011357 ⟨4, 701, 0⟩ = .articleMissing := by decide +kernel

/-- 여러 인용을 한꺼번에: `broken` 은 깨진 것만 돌려준다. -/
theorem pipa_broken :
    broken a011357 [⟨1, 800, 0⟩, ⟨2, 700, 3⟩, ⟨3, 200, 0⟩, ⟨5, 3100, 10⟩] =
      [(1, .articleDeleted), (2, .paraDeleted)] := by
  decide +kernel

/-! ## 대한민국헌법 (법령ID 001444, law.go.kr API, 시행 1988-02-25) -/

/-- 헌법은 제130조까지 있다. "제131조"를 인용하면 없는 조문이다. -/
theorem const_art131_missing : check a001444 ⟨1, 13100, 0⟩ = .articleMissing := by decide +kernel

/-- 제53조(법률안 공포)는 제7항까지 있다. -/
theorem const_art53_para7_ok : check a001444 ⟨2, 5300, 7⟩ = .ok := by decide +kernel
theorem const_art53_para8_missing : check a001444 ⟨3, 5300, 8⟩ = .paraMissing := by decide +kernel

/-- 헌법 본문에서 삭제된 조문은 없다 (현행 1987년 헌법). -/
theorem const_art1_ok : check a001444 ⟨4, 100, 2⟩ = .ok := by decide +kernel

end KrLaw.Examples
