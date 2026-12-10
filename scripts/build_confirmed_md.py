"""Write CONFIRMED_ERRORS.md: only 'certain' rows of results/errors.json, readable on GitHub.

  python3 scripts/build_confirmed_md.py      (run after build_results.py)
"""
import json
import urllib.parse
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RESULTS = ROOT / "results"
OUT = ROOT / "CONFIRMED_ERRORS.md"

SECTIONS = [
    ("broken", "깨진 인용",
     "삭제됐거나 존재하지 않는 조문을 가리킵니다. 부칙의 간주·경과 규정으로도 구제되지 않습니다. "
     "법을 읽는 사람이 따라갈 곳이 없습니다."),
    ("read_reference", "잘못 가리키는 인용",
     "조문을 읽어 보니 엉뚱한 항·조를 가리키거나, 삭제된 조문을 가리키거나, "
     "바꿔 읽어야 할 대상이 빠진 경우입니다."),
    ("stale_saved", "옛 조문 번호가 남은 인용",
     "본문은 삭제·이동된 조문을 가리키지만, 부칙의 간주 규정이 새 조문을 가리키는 것으로 읽게 해 줍니다. "
     "법적 공백은 없지만 본문을 고쳐야 합니다. 근거가 된 부칙 조문을 함께 실었습니다."),
    ("renamed", "이름이 바뀌었거나 폐지된 법을 가리키는 인용",
     "현행 법 목록에 없는 옛 이름으로 다른 법을 가리킵니다. 간주 규정이 없거나, "
     "간주 규정이 있어도 가리키는 조문이 새 법에 없습니다."),
    ("outdated_read", "낡은 표현",
     "없어진 기관명, 옛 제도 이름처럼 시대에 맞지 않는 표현입니다."),
    ("logic", "논리 오류",
     "벌칙이 지킬 의무가 없는 조항을 처벌하거나, 주체·조건이 서로 맞지 않아 "
     "문언대로 읽으면 의도대로 작동하지 않는 경우입니다."),
    ("wording", "문구 오류",
     "오타, 잘못 쓴 단어, 문법 오류입니다. 띄어쓰기만의 문제는 '확실'로 올리지 않았습니다."),
    ("typo", "법 이름 오타",
     "존재한 적이 없는 법 이름입니다. 단어가 빠졌거나 괄호 위치가 틀렸습니다."),
    ("numbering", "번호 오류",
     "항·호 번호가 빠졌거나 인용 형식이 틀린 경우입니다."),
]
SECTION_OF = {"broken": "broken", "stale_saved": "stale_saved", "renamed_no_deeming": "renamed",
              "renamed_deemed": "renamed", "repealed": "renamed", "typo_or_variant": "typo"}
BY_FAMILY = {"reference": "read_reference", "outdated": "outdated_read", "logic": "logic",
             "wording": "wording", "numbering": "numbering"}


def section(r):
    """K/I/N rows keep their adjudicated verdict; rows confirmed by the second reading go by family."""
    if r["id"][0] in "KIN" or r["verdict"] == "stale_saved":
        return SECTION_OF.get(r["verdict"], BY_FAMILY[r["family"]])
    return BY_FAMILY[r["family"]]


def full_quotes():
    """Longer citing sentences recorded by the readers, keyed by finding id."""
    q = {}
    p = RESULTS / "verify" / "reading2.json"
    if p.exists():
        for r in json.loads(p.read_text())["rows"]:
            q[r["id"]] = r["citing_quote"]
    return q


def one_line(s: str) -> str:
    return " ".join(s.split())


def item(r, quotes):
    status = {"articleDeleted": "삭제된 조문", "paraDeleted": "삭제된 항", "articleMissing": "없는 조문",
              "paraMissing": "없는 항"}.get(r["class"], "")
    if r["target_deleted_on"]:
        status = f"{r['target_deleted_on']} 삭제"
    deleted = f" ({status})" if status else ""
    target = f"「{r['target']}」 {r['target_art']}" if r["target"] else ""
    head = f"- **{r['citing_art']}** → {target}{deleted}" if target else f"- **{r['citing_art']}**"
    # Unencoded Korean URL: GitHub encodes it on click, and it keeps the file small enough to render (<512 KB).
    out = [head + f" · [원문]({urllib.parse.unquote(r['citing_url'])})"]
    out.append(f"  > {one_line(quotes.get(r['id'], r['quote']))}")
    out.append("")
    out.append(f"  {one_line(r['note'])}")
    if r["saving_clause"] and r["verdict"] == "stale_saved":
        out.append("")
        out.append(f"  <details><summary>근거 부칙 조문</summary>\n\n  {one_line(r['saving_clause'])}\n\n  </details>")
    tail = [f"`{r['id']}`"]
    if r["theorem"]:
        tail.append(f"Lean 정리 `{r['theorem'].split('.')[-1]}`")
    if r["fix_scheduled"]:
        tail.append(f"개정 예정 {r['fix_scheduled']}")
    out.append("")
    out.append("  " + " · ".join(tail))
    return "\n".join(out)


def main():
    rows = [r for r in json.loads((RESULTS / "errors.json").read_text()) if r["grade"] == "certain"]
    quotes = full_quotes()
    groups = defaultdict(lambda: defaultdict(list))
    for r in rows:
        groups[section(r)][r["citing"]].append(r)
    total = len(rows)
    lines = [
        "# 확인된 오류 목록",
        "",
        f"대한민국 현행 법률에서 찾은 오류 중 **원문을 읽어 실제 오류로 확인한 {total}건**입니다(등급 '확실').",
        "기준일은 2026-12-10이고, 본문은 국가법령정보센터 Open API에서 받았습니다.",
        "",
        "> 실험 결과이며 법률 자문이나 공식 목록이 아닙니다. 각 항목의 [원문] 링크로 국가법령정보센터 본문을 직접 확인하세요.",
        "> '개연'과 '후보' 등급, 그리고 제외한 항목의 근거는 [`results/errors.csv`](results/errors.csv)와 [`results/verify/`](results/verify/)에 있습니다.",
        "> 용어와 검사 방법은 [README](README.md)를 보세요.",
        "",
        "| 종류 | 건수 |",
        "|---|---:|",
    ]
    for key, title, _ in SECTIONS:
        n = sum(len(v) for v in groups[key].values())
        anchor = title.replace(" ", "-").replace("·", "")
        lines.append(f"| [{title}](#{anchor}) | {n} |")
    lines += [f"| **합계** | **{total}** |", "",
              "각 항목의 형식은 이렇습니다.",
              "- **오류가 있는 조문** → 가리키는 조문 (삭제일) · 원문 링크",
              "- 인용 부분의 원문",
              "- 판단 이유",
              "- 항목 번호와 Lean 정리 이름(있는 경우). Lean 정리는 '가리키는 조문이 삭제됐거나 없다' 같은 사실을 컴퓨터가 검증한 것입니다.",
              "",
              "항목 번호의 첫 글자가 확인 과정을 나타냅니다.",
              "- **K, I**: 컴퓨터가 찾고 Lean으로 증명한 인용 오류입니다. 두 명이 따로 읽고 세 번째 판정을 거쳤습니다.",
              "- **N**: 컴퓨터가 찾은 옛 법 이름입니다. 한 명이 행마다 읽고 부칙 원문을 대조했습니다.",
              "- **R**: 조문을 하나씩 읽다가 발견한 것입니다. 다른 사람이 처음부터 다시 읽어 확인했습니다.",
              "- **L**: Lean으로 증명한 논리 검사 결과입니다. 다른 사람이 다시 읽어 확인했습니다.",
              ""]
    for key, title, desc in SECTIONS:
        acts = groups[key]
        if not acts:
            continue
        n = sum(len(v) for v in acts.values())
        lines += [f"## {title}", "", f"{desc} ({n}건)", ""]
        for act in sorted(acts):
            lines += [f"### 「{act}」", ""]
            for r in sorted(acts[act], key=lambda r: r["id"]):
                lines += [item(r, quotes), ""]
    lines += ["---", "", "이 파일은 `python3 scripts/build_confirmed_md.py`로 생성합니다. 직접 고치지 마세요.", ""]
    OUT.write_text("\n".join(lines), encoding="utf-8")
    print(f"wrote {OUT} ({total} rows)")


if __name__ == "__main__":
    main()
