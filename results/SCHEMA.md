# 결과 데이터 스키마

법령 ID는 앞의 0을 보존한 문자열입니다. 숫자로 적는 조 번호는 `제n조`를 `n*100`, `제n조의m`을 `n*100+m`으로 바꾼 값입니다. 항 번호는 `①`을 `1`로 바꾸고, `0`은 항을 특정하지 않은 조문 전체를 뜻합니다. `art:para`는 두 숫자를 콜론으로 잇는 문자열이며, `제5조의3제2항`의 키는 `503:2`입니다. `citing*`과 `source*`는 검토 대상 문구가 있는 쪽, `target*`은 그 문구가 가리키는 쪽을 기록합니다.

## 게시 오류 표

[`errors.json`](errors.json)은 오류 행 객체의 배열입니다. [`errors.csv`](errors.csv)는 같은 열과 행을 UTF-8 BOM이 붙은 CSV로 저장합니다. 게시 표에는 `certain`, `probable`, `candidate` 행이 들어갑니다. `excluded` 판정과 근거는 아래의 검토 기록에 보관합니다. 행의 값은 날짜와 번호를 포함해 문자열입니다. 기본 표는 해당 값이 없는 경우 `""`를 쓰며 CSV에서는 빈 필드로 보입니다. [표 생성 코드](../scripts/build_results.py)

| 열 | 값과 의미 |
| --- | --- |
| `id` | 게시 항목 식별자. `K`/`I`는 외부/내부 인용 기계 검사, `N`은 미해결 법령명, `T`는 문구·구조 검사, `L`은 Norm 기반 검사, `R`은 Norm 독해 중 발견한 관찰에서 시작한 행입니다. |
| `family` | `reference`(인용), `numbering`(번호), `wording`(문구), `logic`(논리), `outdated`(오래된 표현) 중 하나입니다. |
| `basis` | `proved`는 Lean 정리로 확인한 기계 판정, `mechanical`은 정리 없이 수행한 고정된 검사, `reading`은 조문 독해에서 출발한 관찰입니다. |
| `grade` | `certain`은 확실, `probable`은 개연, `candidate`는 추가 확인이 필요한 후보입니다. `excluded`는 제외를 뜻합니다. `certain`에는 독립적인 두 번째 독해가 필요합니다. 과거 `N` 행에는 1회 독해에서 기록한 `certain` 값도 있습니다. |
| `kind` | 세부 오류 유형. 고정 스키마에서는 `KrLaw/FaultKind.lean`의 닫힌 `FaultKind` 열거형에 선언된 생성자 이름 중 하나입니다. 이전 스냅샷의 `external`, `internal`, `text`, `norm`, `norm-reading`은 발견 경로를 나타내던 값입니다. |
| `class` | 최초 검사나 관찰의 분류값. 조·항 인용 검사에는 `articleDeleted`, `articleMissing`, `paraDeleted`, `paraMissing`이 있습니다. 다른 경로에서 나온 값으로 `staleActName`, `penaltyWithoutRule`, `observation` 등이 있습니다. |
| `verdict` | 판정 파일에서 반영한 세부 판정 또는 검사 결과. 예를 들어 `broken`, `stale_saved`, `typo_or_variant`가 있습니다. 판정값이 없는 후보는 빈 문자열입니다. |
| `note` | 판정 이유를 적은 한국어 설명. 설명이 아직 없는 기계 검사 후보는 빈 문자열입니다. |
| `citing` | 문제 문구가 있는 법령명입니다. |
| `citing_art` | 문제 문구가 있는 조문 표기. 행에 따라 항까지 들어갑니다. |
| `target` | 문제 문구가 가리키는 법령명. 내부 인용은 `citing`과 같으며 옛 법령명 인용에는 원래 표기가 들어갑니다. 표에서 대상을 별도로 기록하지 않은 행은 빈 문자열입니다. |
| `target_art` | 문제 문구가 가리키는 조문 표기. 검사에서 확보한 경우 항도 들어갑니다. 추가 근거로 찾은 조문은 검토 파일에서 확인할 수 있습니다. |
| `target_deleted_on` | 대상 조문의 삭제 표기에서 추출한 날짜 문자열. `YYYY.M.D`처럼 월·일의 자릿수가 달라질 수 있습니다. 삭제일 정보가 없으면 빈 문자열입니다. |
| `fix_scheduled` | 시행 예정판 검사에서 수정으로 확인된 경우의 예정판 시행일 문자열(`YYYYMMDD`). 게시 표는 인용 쪽 예정판 날짜를 먼저 쓰고, 없으면 대상 쪽 날짜를 씁니다. 값이 없으면 빈 문자열입니다. |
| `saving_clause` | 옛 인용의 효력을 이어 주는 간주·경과 규정의 원문 근거. 해당 근거가 없으면 빈 문자열입니다. |
| `quote` | 문제 문구 쪽 인용. 기계 검사 스니펫, 독해한 문장이나 읽기 단위의 일부를 담을 수 있습니다. `R` 행은 2차 판정이 있으면 `evidence_quote`를 사용합니다. 최초 관찰의 인용은 Norm 파일과 검토 대기열에 있습니다. |
| `theorem` | 네임스페이스를 포함한 Lean 정리 이름. 연결할 정리가 없으면 빈 문자열입니다. 과거 스냅샷의 일부 `L` 행은 검사 후보에서 빠진 뒤 독해 결과로 남았고 이 열이 비어 있습니다. |
| `citing_url` | 문제 문구 쪽 국가법령정보센터 공개 보기 링크입니다. |
| `target_url` | 대상 조문의 국가법령정보센터 공개 보기 링크. 대상 링크를 만들지 않은 행은 빈 문자열입니다. |

K/I 판정의 원래 검사 결과는 `class`, 최종 판정은 `verdict`에 있습니다. `basis`는 확인에 사용한 근거를, `grade`는 독해 후 게시 여부와 확실성을 나타냅니다. 예를 들어 삭제된 대상이 Lean으로 확인되어도 독해에서 부칙을 확인하면 `outdated` 판정을 받을 수 있습니다.

### 추가 내보내기

`python3 scripts/export_results.py`는 기본으로 `results/errors.json`을 읽고 같은 디렉터리에 씁니다. `--input`과 `--output-dir`로 경로를 지정할 수 있습니다. 출력 열은 입력 행 전체에 나온 열 이름을 처음 나온 순서대로 사용합니다. 입력 배열이 비어 있으면 `id`, `family`, `grade`만 씁니다. 빠진 필드와 명시한 `null`은 결측값으로 처리하며 `""`는 빈 문자열로 보존합니다. `kind`가 입력 전체에서 빠져 있으면 내보낸 파일에도 해당 열이 없습니다. [내보내기 코드](../scripts/export_results.py)

| 경로 | 구조 |
| --- | --- |
| `results/errors.parquet` | 전체 행을 담은 테이블입니다. 모든 열은 결측값을 허용하는 문자열입니다. 생성에는 `pyarrow`가 필요합니다. |
| `results/errors.xlsx` | `reference`, `numbering`, `wording`, `logic`, `outdated` 시트에 계열별 행을 씁니다. 데이터는 텍스트 셀로 쓰고 결측값은 빈 셀로 둡니다. `summary` 시트에는 `family`, `certain`, `probable`, `candidate`, `excluded`, `total` 열이 있습니다. 건수는 정수이고 마지막 `total` 행은 계열 합계입니다. 생성에는 `XlsxWriter`가 필요합니다. |
| `results/errors.sqlite` | 전체 행은 `faults` 테이블에 저장합니다. 열은 `TEXT`이고 결측값은 SQL `NULL`입니다. `family_reference` 같은 `family_<family>` 뷰 5개와 `grade_certain` 같은 `grade_<grade>` 뷰 4개가 있습니다. 게시 입력을 쓰면 `grade_excluded`는 빈 뷰입니다. |
| `results/by-family/<family>.csv` | 위 다섯 계열의 CSV를 각각 씁니다. UTF-8 BOM과 CRLF를 사용합니다. 모든 문자열은 따옴표로 감싸므로 실제 빈 문자열 `""`와 따옴표 없는 결측값을 파일에서 구분할 수 있습니다. CSV 읽기 도구에 따라 두 값이 모두 빈 문자열로 읽힐 수 있습니다. |

### 게시 집계와 탐색기 데이터

[`summary.json`](summary.json)은 숫자 집계 객체입니다. 집계에 나타난 값만 키로 기록합니다. `docs/data/summary.json`은 사이트용 사본이며, `docs/data/errors.json`은 사이트에서 쓰는 열 가운데 값이 있는 항목만 담은 배열입니다. [게시 집계 생성 코드](../scripts/build_results.py) · [탐색기 데이터 생성 코드](../scripts/build_site.py)

| 키 | 자료형과 집계 범위 |
| --- | --- |
| `by_family`, `by_basis`, `by_grade` | 각각 게시 행의 계열, 근거, 등급별 건수 객체입니다. |
| `family_x_basis` | 게시 행을 `family/basis` 조합별로 센 객체입니다. |
| `proved_by_grade`, `proved_by_class` | 게시 행 중 `basis = proved`를 각각 등급, 최초 분류별로 센 객체입니다. |
| `fix_scheduled` | 예정 개정일이 있는 게시 행의 수(정수)입니다. |
| `proved_by_verdict` | 제외를 포함한 전체 조립 행 중 `basis = proved`를 판정별로 센 객체입니다. |
| `names_by_verdict` | 제외를 포함한 전체 조립 행 중 `class = staleActName`을 판정별로 센 객체입니다. |
| `excluded` | 조립 과정에서 `grade = excluded`가 된 행의 수(정수)입니다. |

## Norm 독해 파일 `data/norm/<법령ID>.json`

법령마다 객체 하나를 두며, 읽기 단위는 조·항입니다. 호·목 본문은 해당 단위의 텍스트에 함께 들어갑니다. 한 단위에 독립된 규범이 여럿이면 `norms`에 같은 `key`가 여러 번 나옵니다. 일반 검증은 본문이 있는 모든 읽기 단위에 적어도 한 규칙이 있는지 확인합니다. 삭제 표기나 이동으로 번호만 남은 단위는 생략할 수 있습니다. [분류 기준](../docs/NORM_GUIDE.md) · [읽기 단위 추출](../scripts/norm_units.py) · [검증 코드](../scripts/norm_validate.py)

| 최상위 키 | 자료형과 의미 |
| --- | --- |
| `act_id`, `act_name` | 법령 ID와 법령명 문자열입니다. |
| `reader` | 최초 독해자 이름 문자열. 부분 파일을 합친 경우 쉼표로 연결한 이름입니다. |
| `norms` | 아래 규칙 객체의 배열입니다. |
| `observations` | 아래 관찰 객체의 배열. 발견 사항이 없으면 `[]`입니다. |
| `review_readers` | 기준 통일 재검토 독해자 이름의 문자열 배열. 이전 파일에서는 생략합니다. |
| `guide` | 재검토에 적용한 기준 문서 경로(`docs/NORM_GUIDE.md`). 이전 파일에서는 생략합니다. |

| `norms[]` 키 | 자료형과 의미 |
| --- | --- |
| `key`, `art`, `para` | 읽기 단위 키(문자열)와 그 조·항 번호(정수)입니다. |
| `kind` | `duty`, `prohibition`, `permission`, `power`, `definition`, `penalty`, `procedure`, `other` 중 하나입니다. |
| `rule` | `DUT1`, `PEN2` 같은 Norm 분류 기준 번호 문자열. 엄격 검증에서는 필수이며 `kind`와 일치해야 합니다. 기준 통일 전 파일에는 없을 수 있습니다. |
| `subject` | 의무를 지거나 권한을 행사하는 주체 등을 적은 문자열입니다. |
| `quote` | 규범이 드러나는 원문 인용 문자열. 원칙은 15자 이상이며 짧은 단위는 전체를 인용합니다. 일반 검증기는 해당 읽기 단위 텍스트와 앞부분의 공백을 정규화해 대조합니다. |
| `targets` | 같은 법에서 효과가 미치는 대상을 적은 `[art, para]` 정수 쌍의 배열. 대상이 없으면 `[]` 또는 생략이며, 엄격 검증의 `penalty`는 한 쌍 이상을 요구합니다. 다른 법의 대상은 `note`에 적습니다. |
| `note` | 분류 이유나 외부 인용을 적은 선택적 문자열. 빈 문자열도 있습니다. |
| `fixed_by` | 과거 분류를 수정하게 한 2차 검토 행의 ID(선택적 문자열). 재검토 병합은 같은 `key`와 `kind`의 표시를 이어받습니다. |

| `observations[]` 키 | 자료형과 의미 |
| --- | --- |
| `key` | 관찰이 나온 `art:para` 읽기 단위 키입니다. |
| `family` | 오류 계열의 초안 문자열입니다. |
| `quote`, `note` | 관찰 당시의 원문 인용과 한국어 설명 문자열입니다. |
| `review` | 기준 통일 재검토에서 추가한 관찰의 불리언 `true`. 최초 독해의 관찰에서는 생략합니다. |

부분판 `data/norm/parts/<id>_<lo>_<hi>.json`과 재검토 부분판 `data/norm/review/parts/<id>_<lo>_<hi>.json`은 같은 읽기 단위 순서에서 0부터 세는 `[lo, hi)` 구간을 다룹니다. 재검토 병합은 기존 관찰을 유지하고 `review: true`가 붙은 새 관찰을 추가합니다. [최초 병합](../scripts/norm_merge.py) · [재검토 병합](../scripts/norm_review_merge.py)

## 검토 기록 `results/verify/`

이 절에서 객체의 키가 판정 ID인 경우와 행 자체가 `id`를 가진 배열인 경우를 각각 표시합니다. 선택적 키는 생략될 수 있습니다. `null`, 빈 문자열, 빈 배열은 각 표에서 사용되는 위치를 적었습니다.

### 인용 검사 K/I의 독해와 최종 판정

**[`reading.json`](verify/reading.json)**은 1차 독해 객체입니다. `method`는 방법 설명 문자열입니다. `default`는 기본 `family`와 `grade` 문자열을 가진 객체입니다. `overrides`는 K/I ID가 키인 객체이며, 각 값의 `note`는 설명 문자열, `family`·`grade`는 선택적 덮어쓰기입니다. 행 또는 개별 값이 없으면 `default`를 사용합니다. 이 파일의 `certain`은 1차 독해 등급입니다.

**[`reading2.json`](verify/reading2.json)**은 2차 독해 객체입니다. `as_of`는 기준일 문자열(`YYYY-MM-DD`), `scope`는 범위 설명, `grading`은 `certain`, `probable`, `excluded`를 각각 기준 설명에 연결한 객체입니다. `rows`와 `disagreements`는 배열, `comparison`은 비교 집계 객체입니다. 확인된 오류 목록은 이 파일의 `citing_quote`를 ID로 찾아 더 긴 문맥을 표시합니다. [확인 목록 생성 코드](../scripts/build_confirmed_md.py)

| `reading2.json` 내부 위치 | 자료형과 의미 |
| --- | --- |
| `rows[]` | `id`, `citing_id`, `citing_title`, `citing_art`, `citing_quote`, `target_id`, `target_name`, `art_str`, `target_quote`, `grade`, `note`는 문자열입니다. `art_str`는 대상 조 번호이며, 정수 `para`가 대상 항을 나타냅니다. `grade`·`note`는 2차 독해 판정과 이유입니다. |
| `rows[].future` | 시행 예정판 검사 객체. `status`는 `fixedByCitingAmendment`, `fixedByTargetAmendment`, `stillBroken`, `noFutureVersion` 중 하나입니다. `citing_future`·`target_future`는 양쪽 예정판의 `YYYYMMDD` 시행일 문자열이나 해당 예정판의 날짜가 없을 때의 `null`입니다. |
| `rows[]`의 부재 근거 | 대상이 없을 때 `target_evidence`에 `absent`, `target_evidence_note`에 설명을 적을 수 있습니다. `target_neighbours`와 `target_neighbour_quotes`는 주변 조문 번호와 인용의 문자열 배열이며, 전자는 확인할 이웃이 없을 때 `[]`일 수 있습니다. 이 경우 `target_quote`에도 주변 조문의 원문을 담을 수 있습니다. |
| `rows[].related_target_text` | 관련 조문이 있을 때 붙는 선택적 `{article, quote}` 객체. 조문 표기와 그 인용은 문자열입니다. |
| `rows[].repeal_effective_date`, `rows[].repeal_effective_date_source` | 폐지 시행일을 따로 확인한 행의 날짜 문구와 출처 문자열입니다. |
| `disagreements[]` | `id`, `first_grade`, `second_grade`, `reason`은 문자열입니다. `first_note`는 1차 독해 메모 문자열 또는 메모가 없을 때의 `null`입니다. |
| `comparison` | `baseline`은 1차 파일 경로, `baseline_defaults_applied`는 기본값 적용 여부(불리언), `blind_rows_sha256`은 비교 전 독해 행의 해시 문자열입니다. `total`, `agreed`, `disagreed`는 정수이며 `agreement_rate`는 0~1 비율입니다. |
| `comparison.first_grade_counts`, `comparison.second_grade_counts` | 각 독해 등급별 건수 객체입니다. |
| `comparison.grade_pairs[]` | 두 등급 문자열 `first_grade`, `second_grade`와 정수 `count`를 가진 객체입니다. |
| `comparison.notes_on_agreements[]` | 일치한 행 중 추가 메모가 있는 행의 `id`, `note` 문자열입니다. |
| `comparison.source_corrections[]` | 근거 재대조에서 수정한 행의 `id`, `grade`, `blind_note`, `correction` 문자열입니다. `blind_note`는 비교 전 메모입니다. |

**[`final.json`](verify/final.json)**은 `as_of`, `method` 문자열과 K/I ID를 키로 하는 `rows` 객체를 담습니다. 각 행의 `reader1`·`reader2`는 독립 독해의 원래 등급 문자열이고 `grade`는 재검토 후의 최종 등급입니다. `note`는 최종 판단 이유입니다.

| `final.json`의 행 키 | 자료형과 의미 |
| --- | --- |
| `class` | `broken`은 깨진 인용, `stale_saved`는 간주 규정이 효력을 보존하는 옛 인용, `stale_inert`는 무해한 옛 인용, `not_yet`은 기준일에 유효한 인용, `data_issue`는 API 본문 문제, `ambiguous`는 대상 불명확입니다. |
| `family`, `grade` | 최종 분류 문자열과 등급 문자열. 보존 파일에는 `family: "excluded"`가 사용된 제외 행도 있습니다. |
| `reader1`, `reader2`, `note` | 1차·2차 독해 등급과 최종 판단 이유 문자열입니다. |
| `deeming_quote`, `deeming_source` | 인용 효력을 이어 주는 부칙 원문과 `<법령ID> 제<공포번호>호` 형식의 출처. 해당 근거가 없으면 두 문자열이 비어 있습니다. |
| `amending_quote`, `amending_source` | 반영되지 않은 개정의 원문 근거. `amending_quote`는 해당하지 않으면 빈 문자열이고 `amending_source`는 생략할 수 있습니다. 출처 형식은 `deeming_source`와 같습니다. |
| `breaks_on` | 인용이 유지된 채 대상이 효력을 잃을 때의 단절 예정일 문자열(`YYYY-MM-DD`). 기록할 예정일이 없으면 빈 문자열입니다. |

간주·개정 근거를 확인하는 스크립트는 법령 ID와 공포번호가 일치하는 원문을 찾아 공백을 제외하고 인용을 줄마다 대조합니다. [`check_final_quotes.py`](../scripts/check_final_quotes.py)

### 미해결 법령명 N의 판정

**[`outdated.json`](verify/outdated.json)**은 `method` 문자열과 `names`, `rows` 두 객체를 담습니다. `names`의 키는 정리한 미해결 이름이며, `rows`의 키는 `N`으로 시작하는 행 ID입니다. 행의 `name`으로 이름별 근거에 접근하며 게시 등급은 행의 `grade`를 사용합니다.

| 위치 | 자료형과 의미 |
| --- | --- |
| `names[이름]`의 `class`, `grade`, `family` | 이름 단위 분류, 등급, 계열 문자열. `family`에 분류할 오류가 없을 때 쓰는 `none`이 있습니다. |
| `names[이름]`의 `successor`, `successor_id`, `renaming_act` | 후속 법령 이름·ID, 개명 또는 정비 근거 문자열. 대응 값이 없으면 빈 문자열입니다. |
| `names[이름]`의 `deeming_clause`, `deeming_source`, `evidence` | 간주 원문, `<법령ID> 부칙 <공포번호>` 출처, 이름별 배경 설명 문자열. 간주 근거가 없으면 앞의 두 문자열이 비어 있습니다. |
| `names[이름]`의 `rows`, `row_verdicts` | 해당 이름을 인용한 검토 행의 총수(정수)와 `class/grade`별 건수 객체입니다. |
| `rows[ID]`의 `name`, `class`, `grade`, `note` | 이름 키, 건별 분류, 등급, 판단 이유 문자열입니다. `class`에는 `renamed_deemed`, `renamed_no_deeming`, `repealed`, `typo_or_variant`, `not_an_act`, `not_yet_in_force`, `already_amended`, `intentional_old_version`이 있습니다. |
| `rows[ID]`의 `citing_quote`, `target_quote`, `target_source` | 인용 조문의 원문, 대상 또는 개정 근거의 원문, 근거 파일의 이름 부분(`법령ID` 또는 연혁판 `old_<MST>`)입니다. 대상 근거가 없는 행은 `target_quote`와 `target_source`에 빈 문자열을 씁니다. 원문은 `data/api/` 또는 `data/api/names/`의 해당 JSON에 있습니다. |

`outdated_src/verdicts.py`는 건별 독해를 저장한 `R` 객체(ID → `grade`, `cls`, `note`, `citing_quote`, `target_quote`, `target_source`)와 이를 채우는 `V(...)` 호출을 담습니다. `outdated_src/names_v.py`는 이름별 독해 기록 `M`과 이를 보강한 `NAMES`를 담습니다. `M`의 값은 `(class, grade, family, successor, successor_id, renaming_act, evidence)` 튜플입니다. 두 파일은 당시 작성 자료이며 이름별 파일은 당시의 로컬 원문과 임시 자료 경로를 참조합니다. 현재 인용 대조에는 `python3 scripts/classify_names.py check`를 사용합니다. [이름별 작성 자료](verify/outdated_src/names_v.py) · [건별 작성 자료](verify/outdated_src/verdicts.py) · [검증 코드](../scripts/classify_names.py)

### 무작위 표본의 독해와 자동 검사 비교

**[`sample.json`](verify/sample.json)**은 `seed`(난수 시드 정수), `as_of`(기준일 문자열), `population_articles`(모집단 조문 수 정수), `selection`·`counting_unit`(표본 추출·세는 단위 설명 문자열), `articles` 배열, `comparison` 객체를 담습니다.

| 위치 | 자료형과 의미 |
| --- | --- |
| `articles[]` | 정수 `sample_no`로 1부터 세며, `citing_id`, `citing_title`, `citing_art`, `article_quote`, `note`는 문자열입니다. `short_article`은 짧은 조문에 붙는 선택적 불리언입니다. |
| `articles[].references[]` | 확인한 인용의 `reference`, `target_id`, `target_provision`, `status`, `evidence` 문자열입니다. `status`는 `current`, `snapshot_stale`, `old_title`, `legacy_deemed`, `wrong_subject`, `historical_intentional` 등 표본 독해의 결과입니다. |
| `articles[].errors[]` | 발견한 문제의 `reference`, `type`, `note` 문자열과 선택적 대상 `target_id`, `target_provision` 문자열입니다. `reference`에는 문구 오류를 발견한 부분도 들어갑니다. 자동 결과의 대응 여부는 `pipeline` 객체에 저장합니다. |
| `articles[].errors[].pipeline` | `caught`는 자동 결과에 대응하는 행이 있는지 나타내는 불리언, `reason`은 비교 설명 문자열입니다. 대응한 행은 원래 `source` 파일명과 `verdict`도 기록할 수 있습니다. |
| `articles[].pipeline_reports[]` | 자동 검사 보고 객체. `source`, `verdict`, `target_name`, `art_str`, `snippet`은 문자열, `para`는 대상 항 번호 정수입니다. 자동 검사 행의 `id`는 문자열이며 별도 ID가 없으면 `null`입니다. |
| `comparison` | `blind_articles_sha256`은 비교 전 독해 기록의 해시, `pipeline_files`는 비교한 파일명의 문자열 배열, `pipeline_reports_in_sample`은 파일별 보고 수 객체입니다. `matched_unresolved_counts_as_caught`는 대응하는 미해결 보고도 검출로 세는지 나타내는 불리언입니다. |
| `comparison.all_errors`, `comparison.reference_errors`, `comparison.wording_errors` | 각 범위의 `found`, `caught`, `missed`는 정수입니다. `estimated_miss_rate`는 `missed / found`로 기록한 0~1 비율입니다. |
| `comparison.articles_with_errors`, `comparison.articles_with_misses`, `comparison.interpretation` | 오류가 있거나 자동 검사가 놓친 조문의 수(정수)와 집계 해석 문자열입니다. |
| `comparison.other_observations[]` | `sample_no` 정수와 `type`, `observed`, `reason` 문자열을 담은 추가 관찰입니다. |

`errors`나 `pipeline_reports`의 빈 배열은 해당 표본 조문에 기록할 항목이 없음을 뜻합니다. [`reread_text.py`](../scripts/reread_text.py)

### Norm 관찰 R과 logic 후보 L의 검토

**[`second_queue.json`](verify/second_queue.json)**은 `as_of` 기준일 문자열과 `items` 배열을 담습니다. **`second/assign/sNN.json`**은 담당할 대기열 ID만 `items` 문자열 배열에 담습니다. 과거 배정과 판정은 당시 대기열을 기준으로 읽습니다.

| `second_queue.json`의 `items[]` 키 | 자료형과 의미 |
| --- | --- |
| `id`, `family`, `basis`, `class` | 후보 ID와 초안 분류 문자열. R의 검사 이름은 `observation`, L은 `penaltyOnDeleted` 또는 `penaltyWithoutRule`입니다. |
| `act_id`, `citing`, `citing_art` | 문제 쪽 법령 ID·이름·조항 표기 문자열입니다. |
| `key` | R 관찰의 `art:para` 읽기 단위입니다. |
| `source_key`, `target_key` | L 검사에 사용한 같은 법의 출발·대상 `art:para` 키입니다. |
| `target_art`, `theorem` | 대상 조항의 표시 문자열과 Lean 정리 이름 문자열. R에는 두 값이 비어 있습니다. |
| `quote`, `note` | 판정 전에 확보한 인용과 설명 문자열. 일부 추가 L 후보에서는 인용이 비어 있습니다. |

**`second/sNN.json`**은 `verdicts` 객체 배열을 담습니다. `reader`는 담당자 이름을 적는 선택적 문자열입니다. `verdicts[].id`로 대기열을 찾고, 아래의 `family`, `grade`, `class`, `note`를 게시 표에 반영합니다. [2차 검토 검증](../scripts/second_validate.py) · [과거 Norm 수정 반영](../scripts/apply_norm_fixes.py)

| `verdicts[]` 키 | 자료형과 의미 |
| --- | --- |
| `id` | 대기열 행의 ID 문자열입니다. |
| `grade`, `family`, `class`, `note` | `grade`는 `certain`, `probable`, `excluded` 중 하나입니다. `family`는 오류 계열이며 검증기는 `-` 표기도 허용합니다. `class`는 검토자가 쓴 세부 분류 문자열이고 `note`는 판단 이유입니다. |
| `evidence_quote` | 문제 쪽 근거 원문 문자열. 검증기는 각 줄을 공백 없이 원문에 대조하며, 30자 이상 또는 짧은 원문 전체나 그 끝부분에 해당하는 경우를 허용합니다. |
| `target_quote`, `target_act` | 대상 근거 원문과 그 법령 ID 문자열. `target_act`가 없으면 대기열의 `act_id`를 사용합니다. 제외하지 않은 `reference`에는 `target_quote`가 필수이며 검증기는 8자 이상 또는 짧은 원문 전체나 그 끝부분에 해당하는 경우를 허용합니다. |
| `norm_fix` | 선택적 `{key, kind}` 객체 배열. `key`는 수정할 `art:para` 문자열, `kind`는 제안한 Norm 분류입니다. 이 수정 제안은 기준 통일 재검토 전의 기록입니다. |

**[`logic_candidates_v1.json`](verify/logic_candidates_v1.json)**은 이전 logic 검사 결과의 객체 배열입니다. 현행 검사도 같은 형태로 [`results/logic_candidates.json`](logic_candidates.json)을 씁니다. `id`, `act_id`, `act_name`은 문자열이고 `source`, `target`은 같은 법의 `art:para` 키입니다. `check`가 `penaltyOnDeleted`이면 `verdict`는 `articleDeleted` 또는 `paraDeleted`이며, `check`가 `penaltyWithoutRule`이면 `verdict`는 `""`입니다. 검사 후보 ID는 이전과 같은 `(check, act_id, source, target)`에 재사용합니다. [검사 생성 코드](../scripts/gen_logic.py)

**[`logic.json`](verify/logic.json)**은 더 이른 logic 독해의 보존용 객체 배열입니다. 각 행의 `id`, `basis`, `family`, `grade`, `note`는 문자열이며 `quotes`에는 여러 근거 객체가 들어갑니다. 각 근거의 `key`는 `art:para`, `provision`은 호까지 포함할 수 있는 표시용 조항명, `quote`는 원문 문자열입니다. 이 파일의 L ID는 당시 검사 대상으로 해석합니다. 현재 게시에 반영하는 L 판정은 `second/sNN.json`에서 확인합니다.

## 개정 전후 판정 대조

`scripts/judgment_keys.py`의 `snapshot`은 후보 키를, `migrate`는 이전 판정을 새 후보에 대조한 보고서를 JSON으로 표준 출력에 씁니다. `snapshot --reviewed`는 R과 L의 ID를 과거 2차 독해 대기열에서 가져옵니다. L의 근거 문구를 읽으려면 해당 시점의 API 원문이 있어야 합니다. 원본 판정 파일의 수정과 게시 반영은 별도 단계입니다. [판정 대조 코드](../scripts/judgment_keys.py)

| `snapshot` 출력 위치 | 자료형과 의미 |
| --- | --- |
| `version`, `items` | 형식 버전 정수와 후보 객체 배열입니다. |
| `items[].id` | 해당 시점의 후보 ID 문자열입니다. |
| `items[].key` | `act_id`는 법령 ID 문자열, `art`와 `para`는 읽기 단위 정수, `quote_sha256`은 근거 문구를 NFC로 정규화하고 공백을 정리한 뒤 얻은 SHA-256 문자열입니다. |
| `items[].context` | 정수와 문자열의 배열입니다. 검사 경로·종류나 대상 정보 등을 담아 같은 인용 문구에서 나온 서로 다른 후보를 구분합니다. |

전체 키와 `context`가 맞으면 `exact`를 사용합니다. 전체 키가 바뀌어도 `act_id`, `quote_sha256`, `context`가 이전과 새 파일에서 각각 하나의 후보에 해당하면 `renumbered`로 연결합니다. 근거 문구나 대상 정보가 달라진 행, 한 후보로 정할 수 없는 행은 검토 대상으로 남습니다.

| `migrate` 출력 키 | 자료형과 의미 |
| --- | --- |
| `version` | 형식 버전 정수입니다. |
| `matches[]` | `old_id`, `new_id`, `method` 문자열을 담은 연결 기록입니다. `method`는 `exact` 또는 `renumbered`입니다. |
| `verdicts` | 새 ID를 키로 하는 이전 판정 객체입니다. 판정 값 안에 `id`가 있으면 새 ID로 바꿉니다. |
| `unmatched[]` | `old_id`, `reason` 문자열, `candidate_ids` 문자열 배열, 이전 판정 `verdict` 객체가 들어갑니다. `reason`은 `ambiguous` 또는 `no_match`이며 대응 후보가 없을 때 `candidate_ids`는 `[]`입니다. |
| `new_without_verdict` | 옮겨 온 판정이 없는 새 파일 후보 ID의 문자열 배열입니다. |
