"""Write CONFIRMED_ERRORS.md: only 'certain' rows of results/errors.json, readable on GitHub.

  python3 scripts/build_confirmed_md.py      (run after build_results.py)
"""
import json
import urllib.parse
from collections import Counter, defaultdict
from pathlib import Path

from fault_kinds import FAMILY_TITLES, KINDS, validate_kind

ROOT = Path(__file__).resolve().parent.parent
RESULTS = ROOT / "results"
OUT = ROOT / "CONFIRMED_ERRORS.md"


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
    if r["saving_clause"] and r["kind"] == "staleSaved":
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
    published = json.loads((RESULTS / "errors.json").read_text(encoding="utf-8"))
    for r in published:
        validate_kind(r)
    rows = [r for r in published if r["grade"] == "certain"]
    quotes = full_quotes()
    groups = defaultdict(lambda: defaultdict(list))
    for r in rows:
        groups[r["kind"]][r["citing"]].append(r)
    kind_counts = Counter(r["kind"] for r in rows)
    family_counts = Counter(r["family"] for r in rows)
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
        "| 계열 | 종류 | 종류 코드 | 건수 |",
        "|---|---|---|---:|",
    ]
    for kind, info in KINDS.items():
        if kind_counts[kind]:
            anchor = info.title.replace(" ", "-")
            lines.append(f"| {FAMILY_TITLES[info.family]} | [{info.title}](#{anchor}) | `{kind}` | {kind_counts[kind]} |")
    lines += [f"| **합계** | | | **{total}** |", "",
              "각 항목의 형식은 이렇습니다.",
              "",
              "- **오류가 있는 조문** → 가리키는 조문 (삭제일) · 원문 링크",
              "- 인용 부분의 원문",
              "- 판단 이유",
              "- 항목 번호와 Lean 정리 이름(있는 경우). Lean 정리는 '가리키는 조문이 삭제됐거나 없다' 같은 사실을 컴퓨터가 검증한 것입니다.",
              "",
              "항목 번호의 첫 글자가 확인 과정을 나타냅니다.",
              "",
              "- **K, I**는 컴퓨터가 찾고 Lean으로 증명한 인용 오류입니다. 두 명이 따로 읽고 세 번째 판정을 거쳤습니다.",
              "- **N**은 컴퓨터가 찾은 옛 법 이름입니다. 한 명이 행마다 읽고 부칙 원문을 대조했습니다.",
              "- **R**은 조문을 하나씩 읽다가 발견한 것입니다. 다른 사람이 처음부터 다시 읽어 확인했습니다.",
              "- **L**은 논리 검사에서 찾은 오류입니다. 다른 사람이 다시 읽어 확인했습니다.",
              ""]
    for family, title in FAMILY_TITLES.items():
        if not family_counts[family]:
            continue
        lines += [f"## {title}", "", f"{family_counts[family]}건", ""]
        for kind, info in KINDS.items():
            if info.family != family or kind not in groups:
                continue
            lines += [f"### {info.title}", "", f"{kind_counts[kind]}건", ""]
            acts = groups[kind]
            for act in sorted(acts):
                lines += [f"#### 「{act}」", ""]
                for r in sorted(acts[act], key=lambda r: r["id"]):
                    lines += [item(r, quotes), ""]
    lines += ["---", "", "이 파일은 `python3 scripts/build_confirmed_md.py`로 생성합니다. 직접 고치지 마세요.", ""]
    OUT.write_text("\n".join(lines), encoding="utf-8")
    print(f"wrote {OUT} ({total} rows)")


if __name__ == "__main__":
    main()
