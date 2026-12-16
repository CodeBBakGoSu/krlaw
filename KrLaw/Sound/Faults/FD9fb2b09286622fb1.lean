import KrLaw.Sound.Faults.FR01462

namespace KrLaw.Sound.Faults.FD9fb2b09286622fb1

/-!
지방세특례제한법 (법령ID 011178) 제153조제10항·제15항.
A단계 정의 비교에서 나온 이 건은 R01462와 같은 결함이다: 두 항이 같은 감면기간의 같은 총합계액에 대해
각각 “감면한도”(“이하 이 조에서”)를 정하는데, 외국인투자누계액 100억원에 일반 상시근로자 1,000명이면
제10항은 15억원, 제15항은 10억원이 된다. 모델과 증명은 `KrLaw.Sound.Faults.FR01462`를 그대로 쓴다.
-/

open KrLaw.Sound.Faults.FR01462 (law fault witnessed)

theorem witnessed' : fault.Holds := witnessed

theorem unsound : ¬ law.Sound := KrLaw.Sound.Faults.FR01462.unsound

theorem genuine : KrLaw.Sound.Faults.FR01462.precedence.grade ⟨fault, witnessed⟩ = .genuine :=
  KrLaw.Sound.Faults.FR01462.genuine

end KrLaw.Sound.Faults.FD9fb2b09286622fb1
