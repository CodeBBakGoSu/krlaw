# KrLaw 재현 방법

게시본의 기준일은 2026-12-10입니다. 같은 게시본을 만들려면 그때 보관한 API 원문과 Git에 기록된 후보·독해 파일을 사용합니다. 오늘 API에서 받은 본문으로 작업할 때는 새 기준일과 후보를 기록하고 건별 판정을 갱신합니다. 이 문서의 명령은 Bash에서 실행합니다. [프로젝트 설명](README.md) · [결과 스키마](results/SCHEMA.md)

## 1. 작업 디렉터리 준비

저장소 루트에서 아래 명령을 실행합니다. 공용 캐시를 쓰는 작업트리에서도 내려받기나 생성 작업은 이 별도 디렉터리에서 실행할 수 있습니다.

```bash
krlaw_source=$PWD
krlaw_run=$(mktemp -d "${TMPDIR:-/tmp}/krlaw-repro.XXXXXX")
git archive HEAD | tar -xf - -C "$krlaw_run"
cd "$krlaw_run"
python3 --version
lake --version
```

Lean 버전은 `lean-toolchain`에 고정되어 있습니다. 이번 내보내기에 사용한 Python은 3.12.7입니다. Parquet와 XLSX까지 생성하려면 가상환경에 선택 패키지를 설치합니다. SQLite와 계열별 CSV는 Python 표준 라이브러리로 생성합니다. [Lean 버전](lean-toolchain)

```bash
python3 -m venv .venv
. .venv/bin/activate
python3 -m pip install pyarrow==26.0.1 XlsxWriter==3.3.5
```

## 2. 원문과 인용 후보 준비

기존 게시본을 재생성할 때는 해당 시점의 `data/api/` 캐시를 준비합니다. `index.json`, 본문, `scheduled/`, `future/`, `names/`, 검토에 사용한 연혁판 JSON을 함께 보관합니다. 원본 체크아웃의 캐시가 그 스냅샷이면 아래처럼 읽기용으로 연결할 수 있습니다. 이 경우 Git에 보존된 `results/api_*.json`을 사용하여 3절의 검증과 4절의 생성으로 이어갑니다.

```bash
ln -s "$krlaw_source/data/api" data/api
```

### 새로 내려받을 때

새 실행은 `data/api`가 쓰기 가능한 로컬 디렉터리인 상태에서 시작합니다. `.env`에 `LAW_GO_KR_OC=***` 형식으로 발급받은 값을 둡니다. 아래 명령은 원래 체크아웃의 `.env`를 읽기용으로 연결합니다. 키와 키가 붙은 요청 URL은 출력하거나 기록하지 않습니다. API 오류를 공유할 때도 키를 가립니다.

```bash
krlaw_ref_date=$(TZ=Asia/Seoul date +%Y%m%d)
(
  set -e
  test ! -L data/api
  ln -s "$krlaw_source/.env" .env
  test -r .env
  python3 scripts/bulk_api.py list
  python3 scripts/bulk_api.py fetch --kind 법률 --workers 1
  python3 scripts/asof_api.py "$krlaw_ref_date"
)
```

`bulk_api.py`는 `law_api.py`로 색인과 현행 법률을 내려받습니다. 이미 받은 본문은 건너뜁니다. 실패 건수를 확인한 뒤 같은 명령으로 누락분을 받을 수 있습니다. 한 법률만 받을 때는 `python3 scripts/law_api.py '개인정보 보호법'`처럼 실행합니다. `asof_api.py`는 시행일이 기준일 뒤인 판을 `data/api/scheduled/`에 두고, 찾은 기준일 시행판을 `data/api/<법령ID>.json`에 씁니다. 예전 게시본을 다시 만들 때는 당시 응답을 보관한 캐시가 필요합니다. [API 클라이언트](scripts/law_api.py) · [시행판 보정](scripts/asof_api.py)

`pipeline_api.py`의 기본 기준일은 실행하는 날입니다. 아래 명령은 앞에서 지정한 기준일을 사용해 `results/api_findings.json`, `api_unresolved.json`, `api_text.json`, `api_summary.json`을 만듭니다. 본문 루트의 날짜 접미사가 붙은 연혁판도 현재 코드의 `*.json` 순회에 포함됩니다. 새 실행의 본문 루트에는 현재 시행판과 색인을 두고, 연혁 자료는 별도 보관합니다.

```bash
python3 - "$krlaw_ref_date" <<'PY'
import sys

sys.path.insert(0, 'scripts')
import pipeline_api

pipeline_api.REF_DATE = sys.argv[1]
pipeline_api.main()
PY
python3 scripts/future_api.py
python3 scripts/verify_future.py
python3 scripts/classify_names.py gather
```

`future_api.py`는 후보에 관여한 법의 예정판을 `data/api/future/`에 받습니다. `verify_future.py`는 후보별 수정 여부를 `results/api_future_check.json`에 씁니다. `classify_names.py gather`는 미해결 이름의 연혁과 부칙, 인용 문맥을 `data/api/names/`에 모읍니다. [인용 검사](scripts/pipeline_api.py) · [예정판 검사](scripts/verify_future.py) · [이름별 근거 수집](scripts/classify_names.py)

## 3. 독해 기록과 Norm 검증

아래 명령으로 인용 조문과 부칙을 확인합니다. K/I 후보는 두 번 독립적으로 읽어 `results/verify/reading.json`, `reading2.json`에 기록하고, 최종 확인은 `final.json`에 기록합니다. N 후보는 미해결 이름마다 근거를 읽어 `outdated.json`의 `rows`에 기록합니다. 표본 연구는 `sample.json`에 보관합니다. 보관본을 재현할 때는 이 독해 기록과 당시의 `api_*.json`을 함께 사용합니다.

```bash
python3 scripts/dossier.py 0 3
python3 scripts/reread_text.py findings 1 3
python3 scripts/classify_names.py show N00001
python3 scripts/classify_names.py article 011357 제15조
python3 scripts/reread_text.py sample 1 3 --list
```

`reread_text.py sample`은 2026-12-10 기준일과 같은 숫자의 난수 시드로 표본을 뽑습니다. 당시 표본을 확인할 때는 그날의 원문과 API 색인을 사용합니다.

Norm을 새로 읽을 때는 `norm_units.py`가 출력한 순서대로 조·항을 확인하고 아래 순서로 병합합니다. `lo`, `hi`는 읽기 단위의 0부터 시작하는 `[lo, hi)` 구간입니다. 보관본을 재현할 때는 저장된 `data/norm/<법령ID>.json`을 사용합니다. [Norm 분류 기준](docs/NORM_GUIDE.md)

```bash
python3 scripts/norm_units.py 000156 --from 0 --to 3
python3 scripts/norm_units.py 000156 --count

# 최초 독해 조각을 data/norm/parts/<id>_<lo>_<hi>.json에 준비한 뒤 실행
(
  set -e
  for krlaw_part in data/norm/parts/*.json; do
    if [ -f "$krlaw_part" ]; then
      python3 scripts/norm_validate.py "$krlaw_part"
    fi
  done
  python3 scripts/norm_merge.py
)

# 재검토 조각을 data/norm/review/parts/에 준비한 뒤 실행
(
  set -e
  for krlaw_part in data/norm/review/parts/*.json; do
    if [ -f "$krlaw_part" ]; then
      python3 scripts/norm_review_show.py "$krlaw_part" --count 3
      python3 scripts/norm_validate.py --strict "$krlaw_part"
    fi
  done
  python3 scripts/norm_review_merge.py
)
```

재검토 병합은 최초 관찰을 유지하고 새 관찰을 뒤에 붙입니다. 같은 재검토 조각을 다시 병합하면 관찰이 중복되므로 재현에는 병합 전 사본이나 보관된 병합본을 사용합니다. `norm_validate.py --strict`는 원문, 생략된 읽기 단위, `rule`과 `kind` 일치 여부, 벌칙의 대상을 확인합니다. 법령별 완성본과 K/I·N 근거는 아래처럼 대조합니다. `classify_names.py check` 출력의 문제 건수도 확인합니다.

```bash
krlaw_ids=()
for krlaw_norm in data/norm/[0-9]*.json; do
  krlaw_lid=${krlaw_norm##*/}
  krlaw_ids+=("${krlaw_lid%.json}")
done
python3 scripts/norm_validate.py --strict "${krlaw_ids[@]}"
python3 scripts/check_final_quotes.py
python3 scripts/classify_names.py check
```

`python3 scripts/check_norm_quotes.py 011357`은 개인정보 보호법의 원문 JSON 필드에 대해 공백 정리 없이 검사하는 별도 도구입니다. 현재 보관본에서는 인용 66건과 Norm이 없는 삭제 단위 14개를 보고합니다. 전체 Norm 엄격 검증은 97개 법률에서 통과했습니다.

## 4. Lean 생성과 판정 대조

```bash
python3 scripts/gen_lean.py --from-api
python3 scripts/gen_norm.py
python3 scripts/gen_logic.py
```

`gen_lean.py`는 API 인용 후보별 `KrLaw/Findings.lean`과 대상 법령 Lean 파일을 만듭니다. `gen_norm.py`는 검증된 Norm으로 `KrLaw/Gen/N*.lean`을 생성합니다. `gen_logic.py`는 Norm과 API 본문에서 `KrLaw/LogicFindings.lean`, `results/logic_candidates.json`, `lakefile.toml`의 `KrLawLogic` 대상을 갱신합니다. 검사 종류, 법령, 출발·대상 조항이 같은 L 후보에는 이전 `logic_candidates*.json`의 ID를 재사용합니다.

### 재수집 전후에 판정 옮기기

예전 API 원문을 받았던 체크아웃에서 **재수집 전에** 키 스냅샷을 저장합니다. 다음 예시는 1절의 재현 디렉터리에서 실행합니다. `--reviewed`는 R/L 판정 당시의 `second_queue.json`을 사용합니다. K/I와 N에는 해당 판정 당시의 `api_findings.json`과 `api_unresolved.json`을 함께 사용합니다.

```bash
# 2절의 재수집 명령 전에 실행
python3 "$krlaw_source/scripts/judgment_keys.py" snapshot --reviewed > old-keys.json

# 새 인용 후보, Norm 관찰, logic 후보를 준비한 뒤 실행
python3 scripts/judgment_keys.py snapshot > new-keys.json
python3 scripts/judgment_keys.py migrate old-keys.json new-keys.json \
  "$krlaw_source/results/verify/final.json" \
  "$krlaw_source/results/verify/outdated.json" \
  "$krlaw_source"/results/verify/second/s[0-9][0-9].json > migrated.json
```

판정 키는 인용 쪽 법령 ID, 조·항, 문구 해시를 사용합니다. 인용문을 Unicode NFC로 바꾸고 공백을 정리한 뒤 SHA-256을 계산합니다. 조·항이 이동했어도 같은 법령에서 같은 문구와 검사 문맥을 양쪽 스냅샷에서 한 건씩 찾으면 `renumbered`로 연결합니다. 자체 자료에는 `snapshot --items 파일.json`으로 `id`, `act_id`, 부호화된 `art`, `para`, 원문 `quote`를 담은 배열을 넘길 수 있습니다. [키와 보고서 필드](results/SCHEMA.md#개정-전후-판정-대조)

아래 명령은 모의 문구가 제12조의3제2항에서 제15조의2제3항으로 옮겨졌을 때 판정이 새 ID에 연결되는지 확인합니다.

```bash
python3 - <<'PY'
import sys

sys.path.insert(0, 'scripts')
from judgment_keys import Item, judgment_key, migrate

old = Item('R00001', judgment_key('000156', 1203, 2, '신청인은 서류를 제출한다.'))
new = Item('R00009', judgment_key('000156', 1502, 3, '신청인은\n서류를 제출한다.'))
report = migrate({old.id: old}, {new.id: new}, {old.id: {'grade': 'probable'}})
assert report['matches'] == [{'old_id': old.id, 'new_id': new.id, 'method': 'renumbered'}]
assert report['verdicts'][new.id]['grade'] == 'probable'
PY
```

`migrated.json`의 `verdicts`에 새 ID로 연결한 옛 판정이 들어갑니다. `unmatched`와 `new_without_verdict`는 새로 읽을 대상을 보여 줍니다. 옮긴 판정은 새 원문, 대상 조항, 부칙과 다시 대조합니다. 메모와 `norm_fix`의 조항 표기는 판정 당시 값입니다. 확인한 결과를 해당 시점의 `results/verify/` 파일과 R/L의 `second_queue.json`, `second/sNN.json`에 기록합니다. `sample.json`과 과거 `logic.json`은 각자 당시의 자료에 연결된 독립 기록입니다.

현재 `build_results.py`는 Norm 파일 순서로 R 번호를 새로 매긴 뒤 2차 판정을 ID로 붙입니다. 재검토에서 관찰 7개가 추가되면서 기존 R 1,651개 중 1,550개의 번호가 달라졌습니다. 새 게시본의 R 판정은 이 대조 결과와 새 큐를 기준으로 연결해야 합니다. 이전 R 번호를 그대로 사용하는 조립 스크립트에는 해당 연결을 반영하는 수정이 필요합니다.

```bash
python3 scripts/second_validate.py
```

각 판정 파일의 `OK`와 전체 대상의 `coverage`를 확인합니다. 이 검사는 판정 당시의 큐를 기준으로 원문을 대조합니다. 새 게시 후보와 큐 사이의 ID 연결은 위 판정 키 보고서로 확인합니다.

## 5. 빌드와 게시 파일 생성

보관본 재생성이나 새 후보·판정 연결을 확인한 뒤 아래 순서로 실행합니다.

```bash
lake build
lake build KrLawFindings
lake build KrLawLogic
python3 scripts/build_results.py
python3 scripts/export_results.py
python3 scripts/build_confirmed_md.py
python3 scripts/build_site.py
```

| 결과 | 생성 파일 |
| --- | --- |
| 오류 원본 표와 집계 | `results/errors.json`, `results/errors.csv`, `results/summary.json` |
| 추가 형식 | `results/errors.parquet`, `results/errors.xlsx`, `results/errors.sqlite`, `results/by-family/*.csv` |
| 확인 목록 | `CONFIRMED_ERRORS.md`의 `certain` 판정 |
| 검색 페이지 | `docs/index.html`이 읽는 `docs/data/errors.json`, `docs/data/summary.json` |

선택 패키지가 빠지면 내보내기 스크립트가 건너뛴 형식과 설치 명령을 알립니다. 패키지를 설치하고 `python3 scripts/export_results.py`를 다시 실행하면 됩니다. 사이트는 `python3 -m http.server --directory docs 8000`으로 로컬에서 열 수 있습니다.

이번 체크아웃에서 보관된 후보와 판정으로 `errors.json`, `errors.csv`, `summary.json`, `CONFIRMED_ERRORS.md`를 같은 바이트로 재생성했습니다. 오류 표는 1,394건이며 현재 추적 중인 `docs/data/errors.json`은 1,383건입니다. `build_site.py`를 실행하면 사이트 데이터도 1,394건으로 갱신됩니다. 현재 캐시의 숫자 ID 본문만 사용해 2026-12-10으로 인용 검사를 다시 돌리면 K/I 155건, N 226건이 나옵니다. 보관된 판정이 연결된 후보는 각각 149건, 224건이므로 새 검사 결과는 별도 스냅샷으로 기록합니다.

## 이전 경로의 스크립트

| 스크립트 | 사용하는 경우 |
| --- | --- |
| `scripts/fetch.py`, `scripts/pipeline.py` | 예전 Markdown 말뭉치로 실험을 반복할 때 `python3 scripts/fetch.py --all` → `python3 scripts/pipeline.py` → `python3 scripts/gen_lean.py` 순서로 실행합니다. 이 경로도 `results/summary.json`과 Lean 생성 파일을 쓰므로 별도 디렉터리를 사용합니다. |
| `scripts/apply_norm_fixes.py` | 기준 문서 도입 전의 Norm을 재현할 때 `python3 scripts/apply_norm_fixes.py`로 2차 판정의 `norm_fix`를 적용한 뒤 Norm·logic을 생성합니다. 현재 Norm은 기준 문서에 따른 재검토 병합본을 사용합니다. |
| `scripts/krlaw.py` | API·Markdown 스크립트가 공통으로 불러오는 조항 구조·인용 파서입니다. |
