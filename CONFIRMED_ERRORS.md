# 확인된 오류 목록

대한민국 현행 법률에서 찾은 오류 중 **원문을 읽어 실제 오류로 확인한 1982건**입니다(등급 '확실').
기준일은 2026-12-10이고, 본문은 국가법령정보센터 Open API에서 받았습니다.

> 실험 결과이며 법률 자문이나 공식 목록이 아닙니다. 각 항목의 [원문] 링크로 국가법령정보센터 본문을 직접 확인하세요.
> '개연'과 '후보' 등급, 그리고 제외한 항목의 근거는 [`results/errors.csv`](results/errors.csv)와 [`results/verify/`](results/verify/)에 있습니다.
> 용어와 검사 방법은 [README](README.md)를 보세요.

| 계열 | 종류 | 종류 코드 | 건수 |
|---|---|---|---:|
| [인용 오류](confirmed/reference.md) | [대상이 없는 인용](confirmed/reference-danglingRef.md) | `danglingRef` | 83 |
| [인용 오류](confirmed/reference.md) | [효력을 잃은 대상 인용](confirmed/reference-refToInactive.md) | `refToInactive` | 186 |
| [인용 오류](confirmed/reference.md) | [잘못되거나 빠진 인용](confirmed/reference-wrongReference.md) | `wrongReference` | 411 |
| [인용 오류](confirmed/reference.md) | [부칙으로 효력이 이어지는 옛 인용](confirmed/reference-staleSaved.md) | `staleSaved` | 120 |
| [번호 오류](confirmed/numbering.md) | [번호 중복](confirmed/numbering.md#번호-중복) | `duplicateDesignation` | 1 |
| [번호 오류](confirmed/numbering.md) | [조항 번호 표기 오류](confirmed/numbering.md#조항-번호-표기-오류) | `malformedDesignation` | 50 |
| [문구 오류](confirmed/wording.md) | [잘못된 어휘 또는 문구](confirmed/wording.md#잘못된-어휘-또는-문구) | `wrongWord` | 306 |
| [문구 오류](confirmed/wording.md) | [빠진 단어 또는 구절](confirmed/wording.md#빠진-단어-또는-구절) | `missingWord` | 92 |
| [문구 오류](confirmed/wording.md) | [불필요하거나 중복된 단어 또는 구절](confirmed/wording.md#불필요하거나-중복된-단어-또는-구절) | `extraWord` | 83 |
| [문구 오류](confirmed/wording.md) | [문장 부호와 띄어쓰기 오류](confirmed/wording.md#문장-부호와-띄어쓰기-오류) | `punctuation` | 258 |
| [문구 오류](confirmed/wording.md) | [수치 오류](confirmed/wording.md#수치-오류) | `figureSlip` | 2 |
| [논리 오류](confirmed/logic.md) | [규칙 충돌](confirmed/logic.md#규칙-충돌) | `contradiction` | 16 |
| [논리 오류](confirmed/logic.md) | [규칙의 빈틈](confirmed/logic.md#규칙의-빈틈) | `gap` | 45 |
| [논리 오류](confirmed/logic.md) | [충족할 수 없는 규칙](confirmed/logic.md#충족할-수-없는-규칙) | `impossibleRule` | 28 |
| [논리 오류](confirmed/logic.md) | [순환 의존](confirmed/logic.md#순환-의존) | `circular` | 6 |
| [논리 오류](confirmed/logic.md) | [정의 충돌](confirmed/logic.md#정의-충돌) | `conflictingDefinition` | 6 |
| [논리 오류](confirmed/logic.md) | [뒤집힌 규칙](confirmed/logic.md#뒤집힌-규칙) | `invertedRule` | 8 |
| [논리 오류](confirmed/logic.md) | [위반할 의무가 없는 벌칙](confirmed/logic.md#위반할-의무가-없는-벌칙) | `penaltyWithoutDuty` | 8 |
| [낡은 표현](confirmed/outdated.md) | [기한이 지난 규정](confirmed/outdated.md#기한이-지난-규정) | `expired` | 22 |
| [낡은 표현](confirmed/outdated.md) | [옛 기관명과 용어](confirmed/outdated.md#옛-기관명과-용어) | `staleName` | 73 |
| [낡은 표현](confirmed/outdated.md) | [위헌 판단을 받은 문언](confirmed/outdated.md#위헌-판단을-받은-문언) | `heldUnconstitutional` | 35 |
| [낡은 표현](confirmed/outdated.md) | [옛 법률 제목](confirmed/outdated.md#옛-법률-제목) | `staleAct` | 108 |
| [낡은 표현](confirmed/outdated.md) | [효력이 끝난 인용과 절차](confirmed/outdated.md#효력이-끝난-인용과-절차) | `staleProvision` | 35 |
| **합계** | | | **1982** |

각 항목의 형식은 이렇습니다.

- **오류가 있는 조문** → 가리키는 조문 (삭제일) · 원문 링크
- 인용 부분의 원문
- 판단 이유
- 항목 번호와 Lean 정리 이름(있는 경우). Lean 정리는 '가리키는 조문이 삭제됐거나 없다' 같은 사실을 컴퓨터가 검증한 것입니다.

항목 번호의 첫 글자가 확인 과정을 나타냅니다.

- **K, I**는 컴퓨터가 찾고 Lean으로 증명한 인용 오류입니다. 두 명이 따로 읽고 세 번째 판정을 거쳤습니다.
- **N**은 컴퓨터가 찾은 옛 법 이름입니다. 한 명이 행마다 읽고 부칙 원문을 대조했습니다.
- **R**은 조문을 하나씩 읽다가 발견한 것입니다. 다른 사람이 처음부터 다시 읽어 확인했습니다.
- **L**은 논리 검사에서 찾은 오류입니다. 다른 사람이 다시 읽어 확인했습니다.
- 논리 오류 중 Lean 정리 `F….unsound`가 붙은 항목은 조문을 Lean으로 형식화해 결함을 증명한 것입니다.
- **H**(호·목 인용), **D**(정의 조항 인용), **C**(헌법재판소 위헌 결정), **Z**(헌법 조문 인용), **M**(조항 번호), **TE·TF**(기한·수치 문구)는 A단계 후보입니다. 한 명이 읽고, 다른 사람이 따로 다시 읽어 확인했습니다. M 중 번호 중복은 Lean 정리로도 확인했습니다.

철회한 항목과 그 이유는 [`results/retracted.json`](results/retracted.json)에 있습니다.

계열별 목록:

- [인용 오류](confirmed/reference.md) 800건
- [번호 오류](confirmed/numbering.md) 51건
- [문구 오류](confirmed/wording.md) 741건
- [논리 오류](confirmed/logic.md) 117건
- [낡은 표현](confirmed/outdated.md) 273건

---

이 파일은 `python3 scripts/build_confirmed_md.py`로 생성합니다. 직접 고치지 마세요.
