"""Parse every act under data/legalize-kr/kr, extract 「…」 references, check them.

Writes:
  results/findings.json    broken references (articleDeleted / articleMissing / para*)
  results/unresolved.json  references whose act name is not in the corpus (manual review)
  results/text.json        impossible dates, repeated words, duplicate article numbers
  results/summary.json     counts
"""
import calendar
import json
import re
from collections import Counter

from krlaw import CORPUS, RESULTS, DATE_KO, clean, check, desig_str, extract_refs, norm_name, parse_act

# Placeholders that look like repeated words but are not typos.
REPEAT_OK = {"다음", "따로", "각각"}  # "다음 다음 연도", "따로 따로" are idiomatic


def text_checks(act, rel):
    out = []
    for n in act.duplicates:
        out.append({"class": "duplicateArticle", "act": rel, "art": desig_str(n)})
    for a in act.articles.values():
        if a.deleted:
            continue
        text = clean("\n".join(a.body))
        for m in DATE_KO.finditer(text):
            y, mo, d = map(int, m.groups())
            if not (1 <= mo <= 12) or not (1 <= d <= calendar.monthrange(y, mo)[1]):
                out.append({"class": "invalidDate", "act": rel, "art": desig_str(a.num),
                            "date": [y, mo, d], "snippet": m.group(0)})
        prose = "\n".join(l for l in text.splitlines() if not re.search(r"[│┃─━┼┌┐└┘├┤]", l))
        for line in prose.splitlines():  # never across items/paragraphs
            ws = re.sub(r"[*\\]", "", line).split()
            for i in range(len(ws) - 1):
                if ws[i] == ws[i + 1] and re.search(r"[가-힣]", ws[i]) and ws[i] not in REPEAT_OK:
                    out.append({"class": "repeatedWord", "act": rel, "art": desig_str(a.num),
                                "words": ws[max(0, i - 3): i + 5], "pos": min(3, i)})
    return out


def main():
    files = sorted(CORPUS.rglob("*.md"))
    acts, index = {}, {}
    for f in files:
        rel = str(f.relative_to(CORPUS))
        act = parse_act(f)
        acts[rel] = act
        if act.title:
            index.setdefault(norm_name(act.title), rel)
    findings, unresolved, texts = [], [], []
    verdicts = Counter()
    for rel, act in acts.items():
        texts += text_checks(act, rel)
        for r in extract_refs(act, rel):
            trel = index.get(norm_name(r.target_name))
            v = check(acts.get(trel) if trel else None, r.art, r.para)
            verdicts[v] += 1
            if v == "ok":
                continue
            row = {"verdict": v, "citing": rel, "citing_title": act.title,
                   "citing_art": desig_str(r.citing_art), "target_name": r.target_name,
                   "target": trel, "target_law_id": acts[trel].law_id if trel else None,
                   "art": r.art, "para": r.para, "snippet": r.snippet}
            (unresolved if v == "unresolved" else findings).append(row)
    for i, row in enumerate(findings, 1):
        row["id"] = f"F{i:05d}"
    RESULTS.mkdir(exist_ok=True)
    dump = lambda name, obj: (RESULTS / name).write_text(json.dumps(obj, ensure_ascii=False, indent=1))
    dump("findings.json", findings)
    dump("unresolved.json", unresolved)
    dump("text.json", texts)
    summary = {"acts": len(acts), "refs": dict(verdicts),
               "text": dict(Counter(t["class"] for t in texts))}
    dump("summary.json", summary)
    print(json.dumps(summary, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
