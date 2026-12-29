"""Build the data behind the law map on docs/map.html.

  python3 scripts/build_map.py      (needs data/api, data/decree, data/norm, data/norm_decree)

Writes docs/data/map.json (every 법률, 시행령 and 시행규칙, and how many times each cites another) and
docs/data/laws/<법령ID>.json (one file per act, with its decrees: articles, chapters, citations, delegation links).

Nothing here is a judgment about the text. Citations are the ones that name an article (「○○법」 제N조), found by
the extractors of krlaw.py. Norm kinds and delegation links (act_refs, decree_refs) come from the Norm readings.
No statutory text is copied, only article numbers and headings.
"""
import json
import os
import re
import shutil
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor

from gen_refs import resolve_external
from krlaw import ROOT, desig, extract_internal_refs, extract_refs, norm_name
from law_api import API, as_list, load_act

OUT = ROOT / "docs" / "data"
LAWS = OUT / "laws"
DECREE = ROOT / "data" / "decree"
KINDS = ["definition", "duty", "prohibition", "permission", "power", "procedure", "penalty", "other"]
# 법제처 현행법령 분류 (the first two digits of 편장절관)
FIELDS = ("헌법 국회 선거ㆍ정당 행정일반 국가공무원 법원 법무 민사법 형사법 지방제도 경찰 민방위ㆍ소방 군사 병무 국가보훈 "
          "교육ㆍ학술 문화ㆍ공보 과학ㆍ기술 재정ㆍ경제일반 내국세 관세 담배ㆍ인삼 통화ㆍ국채ㆍ금융 농업 축산 산림 수산 "
          "상업ㆍ무역ㆍ공업 공업규격ㆍ계량 공업소유권 에너지이용ㆍ광업 전기ㆍ가스 국토개발ㆍ도시 주택ㆍ건축ㆍ도로 "
          "수자원ㆍ토지ㆍ건설업 보건ㆍ의사 약사 사회복지 환경 노동 육상운송ㆍ항공ㆍ관광 해운 정보통신 외무").split()


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def write(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")


def ministries(info):
    # 소관부처 is one object, a list for a joint rule, or absent (대한민국헌법)
    return [d["content"] for d in as_list(info.get("소관부처"))]


def chapters(law, position):
    """[[heading, level, index of the first article below it]]; level 편 1, 장 2, 절 3, 관 4."""
    out, seen = [], 0
    for u in as_list(law["조문"]["조문단위"]):
        if u.get("조문여부") == "조문":
            num = desig(int(u["조문번호"]), int(u["조문가지번호"]) if u.get("조문가지번호") else None)
            seen = max(seen, position[num] + 1)
            continue
        # one 전문 unit can hold several headings ("제1편 총칙", then "제1장 통칙"), one per line
        for line in str(u.get("조문내용", "")).splitlines():
            line = re.sub(r"\s*<[^>]*>\s*$", "", line.strip())
            m = re.match(r"제\d+(편|장|절|관)", line)
            if m:
                out.append([line, "편장절관".index(m.group(1)) + 1, seen])
    return out


def norms(path):
    """Per article: norm counts in KINDS order; and links to the parent act / 시행령."""
    if not path.exists():
        return None, set(), set()
    kinds, act, decree = defaultdict(count_kinds), set(), set()
    for n in read(path)["norms"]:
        kinds[n["art"]][KINDS.index(n["kind"])] += 1
        act |= {(n["art"], r[0]) for r in n.get("act_refs") or []}
        decree |= {(n["art"], r[0]) for r in n.get("decree_refs") or []}
    return kinds, act, decree


def load(job):
    """Everything that depends on one document alone; run in a worker process."""
    i, kind, path = job
    act, law = load_act(path), read(path)["법령"]
    position = {num: k for k, num in enumerate(act.articles)}
    inner = Counter((r.citing_art, r.art) for r in extract_internal_refs(act)
                    if r.art in position and r.art != r.citing_art)
    outer = [(r.citing_art, r.target_name, r.art) for r in extract_refs(act, i)]
    folder = "norm" if kind == "법률" else "norm_decree"
    kinds, up_act, up_decree = norms(ROOT / "data" / folder / f"{i}.json")
    for a in act.articles.values():
        a.body = []           # the text is not needed any more; keep the result small
    return i, {"act": act, "info": law["기본정보"], "ch": chapters(law, position), "inner": inner, "outer": outer,
               "kinds": kinds if kinds is None else dict(kinds), "up_act": up_act, "up_decree": up_decree}


def count_kinds():
    return [0] * len(KINDS)


def main():
    index = read(DECREE / "index.json")
    indexed = {norm_name(r["법령명한글"]) for r in read(API / "index.json")}
    docs = {}      # id -> (kind, parent id, path)
    for path in sorted(API.glob("*.json")):
        if path.stem.isascii() and path.stem.isdigit():
            docs[path.stem] = ("법률", path.stem, path)
    acts = list(docs)
    missing = []
    for act_id in acts:
        for kind, name, did in index.get(act_id, []):
            path = DECREE / f"{did}.json"
            if path.exists():
                docs[did] = (kind, act_id, path)
            else:
                missing.append(name)

    jobs = [(i, kind, path) for i, (kind, _, path) in docs.items()]
    with ProcessPoolExecutor(min(8, os.cpu_count() or 1)) as pool:
        loaded = dict(pool.map(load, jobs, chunksize=32))
    parsed = {i: d["act"] for i, d in loaded.items()}
    by_name = defaultdict(list)
    for i, act in parsed.items():
        by_name[norm_name(act.title)].append(i)

    nodes, edges, bundles = [], Counter(), defaultdict(list)
    order = {i: k for k, i in enumerate(docs)}
    totals = Counter()
    for i, (kind, parent, _) in docs.items():
        act, d = parsed[i], loaded[i]
        info, kinds, inner, up_act, up_decree = (d[k] for k in ("info", "kinds", "inner", "up_act", "up_decree"))
        position = {num: k for k, num in enumerate(act.articles)}
        outer = Counter()
        for art, name, cited in d["outer"]:
            target, _ = resolve_external(name, by_name, indexed)
            if target == i:
                continue
            if target == parent:      # a decree that writes out the full name of its own act
                up_act.add((art, cited))
                continue
            outer[(art, target or name, cited)] += 1
            if target:
                edges[(order[i], order[target])] += 1
        parent_arts = parsed[parent].articles
        decree_id = next((d for k, _, d in index.get(parent, []) if k == "시행령" and d in docs), None)
        decree_arts = parsed[decree_id].articles if decree_id else {}
        up = [[a, 0, b] for a, b in sorted(up_act) if a in position and b in parent_arts]
        up += [[a, 1, b] for a, b in sorted(up_decree) if a in position and b in decree_arts]
        dept = ministries(info)
        nodes.append([i, act.title, info.get("법령명약칭") or "", kind,
                      order[parent], int(info["편장절관"][:2]) if kind == "법률" else 0, dept,
                      sum(not a.deleted for a in act.articles.values())])
        bundles[parent].append({
            "id": i, "date": info["시행일자"], "read": kinds is not None,
            "ch": d["ch"],
            "arts": [[n, "" if a.deleted else a.title, int(a.deleted), (kinds or {}).get(n, 0)]
                     for n, a in act.articles.items()],
            "in": [[a, b, n] for (a, b), n in sorted(inner.items())],
            "up": up if kind != "법률" else [],
            "ext": [[a, t, b, n] for (a, t, b), n in sorted(outer.items(), key=lambda x: (x[0][0], str(x[0][1]), x[0][2]))],
        })
        totals[kind] += 1
        totals["unread"] += kinds is None
        totals["links"] += len(up) if kind != "법률" else 0

    shutil.rmtree(LAWS, ignore_errors=True)
    LAWS.mkdir(parents=True)
    for parent, rows in bundles.items():
        write(LAWS / f"{parent}.json", rows)
    write(OUT / "map.json", {"kinds": KINDS, "fields": FIELDS, "nodes": nodes,
                             "edges": [[a, b, n] for (a, b), n in sorted(edges.items())]})
    print(dict(totals), f"{len(edges)} edges, {len(missing)} decrees without text")


if __name__ == "__main__":
    main()
