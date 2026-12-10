"""Check 「…」 references across the law.go.kr API corpus (data/api/<법령ID>.json).

Verdicts per reference:
  ok / articleMissing / articleDeleted / paraMissing / paraDeleted   (target fetched, checked)
  notFetched   target is a current act we did not download (e.g. a 시행령) -> skipped
  unresolved   name is not any current act: repealed, renamed or a typo -> manual review

Writes results/api_{findings,unresolved,text,summary}.json
"""
import datetime
import json
from collections import Counter

from krlaw import RESULTS, check, desig_str, extract_internal_refs, extract_refs, norm_name
from law_api import API, load_act
from pipeline import text_checks

REF_DATE = datetime.date.today().strftime("%Y%m%d")  # citing articles not yet in force are skipped
ALIASES = {"헌법"}  # 「헌법」 = 대한민국헌법
TREATIES = {norm_name(x) for x in ("특허협력조약",)}  # out of scope


def main():
    index = json.loads((API / "index.json").read_text())
    current = {}
    for r in index:
        current.setdefault(norm_name(r["법령명한글"]), r)
    acts = {}
    for p in sorted(API.glob("*.json")):
        if p.stem in ("index", "failures"):
            continue
        a = load_act(p)
        acts[a.law_id] = a
    by_name = {norm_name(a.title): lid for lid, a in acts.items()}

    findings, unresolved, texts = [], [], []
    verdicts = Counter()
    for lid, act in acts.items():
        texts += [dict(t, act=act.title, law_id=lid) for t in text_checks(act, lid)]
        for r in extract_refs(act, lid):
            if act.articles[r.citing_art].in_force_from > REF_DATE:
                verdicts["citingNotYetInForce"] += 1
                continue
            key = norm_name(r.target_name)
            tid = by_name.get(key)
            if key in ALIASES or key in TREATIES:
                v = "ok"
            elif tid:
                v = check(acts[tid], r.art, r.para)
            elif key in current:
                v = "notFetched"
            else:
                v = "unresolved"
            verdicts[v] += 1
            if v in ("ok", "notFetched"):
                continue
            row = {"verdict": v, "citing_id": lid, "citing_title": act.title,
                   "citing_art": desig_str(r.citing_art), "target_name": r.target_name,
                   "target_id": tid, "art": r.art, "art_str": desig_str(r.art), "para": r.para,
                   "snippet": r.snippet,
                   "deleted_on": acts[tid].articles[r.art].deleted_note
                   if tid and r.art in acts[tid].articles else ""}
            (unresolved if v == "unresolved" else findings).append(row)
    # internal references ("제N조제K항" of the same act)
    internal = []
    for lid, act in acts.items():
        for r in extract_internal_refs(act):
            if act.articles[r.citing_art].in_force_from > REF_DATE:
                continue
            v = check(act, r.art, r.para)
            verdicts["internal_" + v] += 1
            if v == "ok":
                continue
            t = act.articles.get(r.art)
            internal.append({"verdict": v, "kind": "internal", "citing_id": lid, "citing_title": act.title,
                             "citing_art": desig_str(r.citing_art), "target_name": act.title,
                             "target_id": lid, "art": r.art, "art_str": desig_str(r.art), "para": r.para,
                             "snippet": r.snippet, "deleted_on": t.deleted_note if t else ""})
    for i, row in enumerate(findings, 1):
        row["id"] = f"K{i:05d}"
        row["kind"] = "external"
    for i, row in enumerate(internal, 1):
        row["id"] = f"I{i:05d}"
    findings += internal
    RESULTS.mkdir(exist_ok=True)

    def dump(name, obj):
        (RESULTS / name).write_text(json.dumps(obj, ensure_ascii=False, indent=1), encoding="utf-8")

    dump("api_findings.json", findings)
    dump("api_unresolved.json", unresolved)
    dump("api_text.json", texts)
    summary = {"ref_date": REF_DATE, "acts": len(acts), "refs": dict(verdicts),
               "findings": dict(Counter(f"{f['kind']}:{f['verdict']}" for f in findings)),
               "text": dict(Counter(t["class"] for t in texts)),
               "unresolved_top": Counter(u["target_name"] for u in unresolved).most_common(30)}
    dump("api_summary.json", summary)
    print(json.dumps({k: v for k, v in summary.items() if k != "unresolved_top"}, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
