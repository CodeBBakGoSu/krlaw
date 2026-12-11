"""Generate the Constitution structure, citation proof and summary.

  python3 scripts/const.py --fetch   # refresh .lake/const/data/api/001444.json
  python3 scripts/const.py           # regenerate from the cached API snapshot
  python3 scripts/const.py --check   # verify readings and compare generated files

The shared API cache is read-only. The scan covers in-force articles and the
addenda and annex text in the snapshot, including targets in lists and ranges.
Amendment instructions, explanations and editorial annotations are metadata.
"""
from __future__ import annotations

import argparse
import json
import re
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

from gen_lean import GEN, atree
from krlaw import CIRCLED, LIST_GAP, RESULTS, ROOT, Act, Article, check, desig, desig_str, norm_name
from law_api import API, ART_DELETED, as_list, call, load_act, search, texts

REF_DATE = "20261210"
LAW_ID = "001444"
NAME = "대한민국헌법"
CACHE = ROOT / ".lake" / "const" / "data" / "api" / f"{LAW_ID}.json"
READINGS = RESULTS / "verify" / "const_reading.json"
THEOREM = "KrLaw.Gen.Const.refs_ok"
CURRENT_NAMES = {NAME, "헌법", "현행헌법"}
NAMES = r"대한민국\s*헌법|(?:유신|제헌|구\s*|현행\s*)?헌법"
LEAD = re.compile(
    # An unspaced paragraph marker such as ④ can precede the bare title.
    rf"(?:「\s*(?P<quoted>{NAMES})\s*」|(?<![가-힣A-Za-z0-9_])(?P<bare>{NAMES}))"
    r"\s*(?P<addendum>부\s*칙\s*)?(?=제\s*\d+\s*조)"
)
ARTICLE = r"제\s*(\d+)\s*조(?:\s*의\s*(\d+))?"
PARAGRAPH = r"제\s*(\d+)\s*항"
ADDRESS = re.compile(rf"{ARTICLE}(?:\s*{PARAGRAPH})?|{PARAGRAPH}")
ADDENDUM_HEAD = re.compile(rf"^\s*{ARTICLE}\s*")


@dataclass(frozen=True)
class Citation:
    citing_id: str
    citing_title: str
    citing_section: str
    citing_art: str
    text: str
    name: str
    section: str
    art: int
    para: int
    mention: str
    form: str


def json_text(value):
    return json.dumps(value, ensure_ascii=False, indent=2) + "\n"


def read_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def constitution_info(law):
    info = law["기본정보"]
    if info["법령ID"] != LAW_ID or info["법령명_한글"] != NAME:
        raise SystemExit("The cached API document is not 대한민국헌법.")
    if info["시행일자"] > REF_DATE:
        raise SystemExit(f"The fetched Constitution is scheduled after {REF_DATE}.")
    return info


def fetch_constitution():
    try:
        [current] = [row for row in search(NAME) if row["법령명한글"] == NAME
                     and row["현행연혁코드"] == "현행"]
        doc = call("lawService.do", target="law", MST=current["법령일련번호"])
        info = constitution_info(doc["법령"])
        if info["시행일자"] != current["시행일자"]:
            raise ValueError("effective date mismatch")
    except Exception as error:
        # An HTTP exception can contain the authenticated request URL.
        raise SystemExit(f"Constitution API fetch failed ({type(error).__name__}).") from None
    CACHE.parent.mkdir(parents=True, exist_ok=True)
    CACHE.write_text(json_text(doc), encoding="utf-8")


def addendum_act(law, body: Act) -> Act:
    [unit] = as_list(law["부칙"]["부칙단위"])
    articles = {}
    current = None
    for text in texts(unit["부칙내용"]):
        for line in text.splitlines():
            head = ADDENDUM_HEAD.match(line)
            if head:
                n, branch = head.groups()
                num = desig(int(n), int(branch) if branch else None)
                if num in articles:
                    raise SystemExit(f"Duplicate Constitution addendum article {desig_str(num)}.")
                line = line[head.end():]
                current = Article(num, "", deleted=line.startswith("삭제"))
                articles[num] = current
            if current is None:
                continue
            line = line.lstrip()
            para = CIRCLED.get(line[:1])
            if para:
                if para in current.paras:
                    raise SystemExit(f"Duplicate paragraph {para} in addendum {desig_str(current.num)}.")
                current.paras[para] = line[1:].lstrip().startswith("삭제")
            current.body.append(line)
    if not articles:
        raise SystemExit("No Constitution addendum articles found.")
    return Act(body.path, body.meta, articles, [])


def source_texts(law):
    for unit in as_list((law.get("조문") or {}).get("조문단위")):
        if unit["조문여부"] != "조문" or unit.get("조문시행일자", "") > REF_DATE:
            continue
        head = unit.get("조문내용", "")
        if ART_DELETED.match(head.lstrip()):
            continue
        num = desig(int(unit["조문번호"]), int(unit.get("조문가지번호") or 0))
        for text in [head, *texts(as_list(unit.get("항")))]:
            yield "body", desig_str(num), text
    for unit in as_list((law.get("부칙") or {}).get("부칙단위")):
        for text in texts(unit.get("부칙내용")):
            yield "addenda", f"부칙 <제{int(unit['부칙공포번호'])}호>", text
    for unit in as_list((law.get("별표") or {}).get("별표단위")):
        for text in texts(unit.get("별표내용")):
            yield "annex", unit["별표제목"], text


def article_number(match):
    n, branch = match.group(1, 2)
    return desig(int(n), int(branch) if branch else None)


def range_targets(start, end):
    art, para = start
    last_art, last_para = end
    if art == last_art and 0 < para <= last_para:
        yield from ((art, p) for p in range(para + 1, last_para + 1))
    elif para == last_para == 0 and art % 100 == last_art % 100 == 0 and art <= last_art:
        yield from ((a, 0) for a in range(art + 100, last_art + 1, 100))
    else:
        raise SystemExit(f"Review Constitution citation range {start} to {end}.")


def targets(text, first):
    address = article_number(first), int(first[3] or 0)
    yield address, first.end(), "named"
    end = first.end()
    for match in ADDRESS.finditer(text, end):
        gap = text[end:match.start()]
        if not LIST_GAP.fullmatch(gap):
            break
        if match[4] and not address[1]:
            break  # A bare paragraph follows an explicit paragraph in a list.
        if match[4]:
            next_address = address[0], int(match[4])
        else:
            next_address = article_number(match), int(match[3] or 0)
        end = match.end()
        if "부터" in gap or "내지" in gap:
            for member in range_targets(address, next_address):
                yield member, end, "range"
        else:
            yield next_address, end, "parallel"
        address = next_address


def extract_citations(law):
    info = law["기본정보"]
    for source_section, source_art, text in source_texts(law):
        for lead in LEAD.finditer(text):
            name = norm_name(lead["quoted"] or lead["bare"])
            section = "addenda" if lead["addendum"] else "body"
            first = ADDRESS.match(text, lead.end())
            for (art, para), end, form in targets(text, first):
                yield Citation(info["법령ID"], info["법령명_한글"], source_section, source_art,
                               text, name, section, art, para, text[lead.start():end], form)


def review_citations(citations):
    grades = {}
    for row in read_json(READINGS)["rows"]:
        target = row["target"]
        matches = [
            c for c in citations
            if (c.citing_id, c.citing_title, c.citing_art, c.name, c.section, c.art, c.para)
            == (row["citing_id"], row["citing_title"], row["citing_art"], target["name"],
                target["section"], target["art"], target["para"])
            and c.mention in row["quote"] and row["quote"] in c.text
        ]
        if len(matches) != 1 or matches[0] in grades:
            raise SystemExit(f"Reading {row['id']} must match one distinct verbatim citation.")
        if row["grade"] not in {"probable", "excluded"} or not row["note"].strip():
            raise SystemExit(f"Reading {row['id']} needs a first-reading grade and note.")
        grades[matches[0]] = row["grade"]
    return grades


def verify_citations(citations, acts, reviews):
    valid = []
    mechanical = Counter()
    for i, citation in enumerate(citations, 1):
        act = acts[citation.section]
        verdict = check(act, citation.art, citation.para)
        if verdict == "ok" and citation.para and not act.articles[citation.art].has_paras:
            verdict = "paraMissing"
        mechanical[verdict] += 1
        if citation in reviews:
            continue
        if verdict != "ok" or citation.name not in CURRENT_NAMES:
            raise SystemExit(f"Needs first reading ({verdict}): {citation.citing_id} "
                             f"{citation.citing_art}: {citation.mention!r}")
        valid.append((i, citation))
    return valid, mechanical


def lean_module(info, body, addenda, valid):
    def ref_list(section):
        rows = [f"  ⟨{i}, {c.art}, {c.para}⟩, -- {c.citing_id} {c.citing_title} {c.citing_art}"
                for i, c in valid if c.section == section]
        return "[\n" + "\n".join(rows) + "\n]" if rows else "[]"

    def tree(act):
        return atree(sorted(act.articles.values(), key=lambda a: a.num))

    return f"""import KrLaw.Model

/-! 대한민국헌법 (법령ID {LAW_ID}, 시행 {info['시행일자']}). scripts/const.py 생성. -/
namespace KrLaw.Gen.Const
open KrLaw

/-- 대한민국헌법 본문. -/
def constitution : Act := ⟨false, {tree(body)}⟩

/-- 대한민국헌법 부칙. 조 번호는 본문과 별도로 찾는다. -/
def addenda : Act := ⟨false, {tree(addenda)}⟩

/-- {REF_DATE} 기준 법률의 현행 헌법 본문 인용. 연혁 인용은 results/verify/const_reading.json 참조. -/
def bodyRefs : List Ref := {ref_list('body')}

def addendaRefs : List Ref := {ref_list('addenda')}

/-- 명시한 항은 번호가 있는 항으로 확인한다. -/
def resolves (act : Act) (ref : Ref) : Bool :=
  decide (check act ref = .ok) &&
    (ref.para == 0 || (act.articles.find ref.art).any (·.hasParas))

theorem refs_ok :
    bodyRefs.all (resolves constitution) = true ∧ addendaRefs.all (resolves addenda) = true := by
  decide +kernel

end KrLaw.Gen.Const
"""


def structure_counts(act: Act):
    articles = len(act.articles)
    paragraphs = sum(len(article.paras) for article in act.articles.values())
    unnumbered = sum(not article.has_paras for article in act.articles.values())
    return {"articles": articles, "numbered_paragraphs": paragraphs,
            "unnumbered_articles": unnumbered, "reading_units": paragraphs + unnumbered}


def citation_summary(citations, valid, mechanical, reviews):
    sources = Counter(c.citing_section for c in citations)
    top = Counter(c.art for _, c in valid if c.section == "body")
    ranked = sorted(top.items(), key=lambda entry: (-entry[1], entry[0]))[:10]
    return {
        "named_mentions": sum(c.form == "named" for c in citations),
        "parallel_targets": sum(c.form == "parallel" for c in citations),
        "additional_range_targets": sum(c.form == "range" for c in citations),
        "targets": len(citations),
        "targets_by_source_section": {name: sources[name] for name in ("body", "addenda", "annex")},
        "citing_acts": len({c.citing_id for c in citations}),
        "current_targets": len(valid),
        "current_citing_acts": len({c.citing_id for _, c in valid}),
        "structurally_broken": sum(n for verdict, n in mechanical.items() if verdict != "ok"),
        "review_grades": dict(Counter(reviews.values())),
        "theorem": THEOREM,
        "top_10_current_articles": [{"article": desig_str(art), "citations": n} for art, n in ranked],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--fetch", action="store_true", help="refresh the private law.go.kr cache")
    mode.add_argument("--check", action="store_true", help="verify the generated files")
    args = parser.parse_args()
    if args.fetch:
        fetch_constitution()

    index = read_json(API / "index.json")
    ids = {row["법령ID"] for row in index
           if row["법령구분명"] == "법률" and row["현행연혁코드"] == "현행"}
    [version] = [row for row in index if row["법령ID"] == LAW_ID and row["현행연혁코드"] == "현행"]
    path = CACHE if CACHE.is_file() else API / f"{LAW_ID}.json"
    law = read_json(path)["법령"]
    info = constitution_info(law)
    if info["시행일자"] != version["시행일자"] or info["공포번호"] != version["공포번호"]:
        raise SystemExit("The cached Constitution does not match the corpus snapshot index.")
    body = load_act(path)
    if not body.articles or body.duplicates:
        raise SystemExit("The Constitution body must have unique articles.")
    addenda = addendum_act(law, body)

    citations = list(extract_citations(law))
    for lid in sorted(ids):
        source = read_json(API / f"{lid}.json")["법령"]
        if source["기본정보"]["법령ID"] != lid or source["기본정보"]["시행일자"] > REF_DATE:
            raise SystemExit(f"Unexpected corpus snapshot for statute {lid}.")
        citations.extend(extract_citations(source))
    reviews = review_citations(citations)
    valid, mechanical = verify_citations(citations, {"body": body, "addenda": addenda}, reviews)

    summary = {
        "ref_date": REF_DATE,
        "constitution": {"law_id": LAW_ID, "mst": version["법령일련번호"],
                         "promulgated": info["공포일자"], "effective": info["시행일자"],
                         "body": structure_counts(body), "addenda": structure_counts(addenda)},
        "corpus": {"acts": len(ids) + 1, "statutes": len(ids)},
        "citations": citation_summary(citations, valid, mechanical, reviews),
    }
    for path, text in ((GEN / "Const.lean", lean_module(info, body, addenda, valid)),
                       (RESULTS / "const_summary.json", json_text(summary))):
        if args.check:
            if path.read_text(encoding="utf-8") != text:
                raise SystemExit(f"Stale generated file: {path.relative_to(ROOT)}")
        else:
            path.write_text(text, encoding="utf-8")
    print(f"{len(ids) + 1} acts, {len(citations)} citation targets, {len(valid)} current, "
          f"{len(reviews)} first readings checked.")


if __name__ == "__main__":
    main()
