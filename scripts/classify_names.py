"""Gather evidence for the 'unresolved act name' candidates (results/api_unresolved.json).

Context only -- verdicts are NOT produced here. Every row of results/verify/outdated.json
is graded by hand after reading the row; this script collects what the reader needs and
can re-validate the hand-written quotes afterwards.

  python3 scripts/classify_names.py gather   # API searches + 부칙 scan + per-row context
  python3 scripts/classify_names.py show N00001 [N00002 ...]   # print the context of rows
  python3 scripts/classify_names.py article <법령ID> <제N조[의M]>  # print one article
  python3 scripts/classify_names.py check    # validate quotes in results/verify/outdated.json

Outputs (gather): data/api/names/search/*.json (raw lawSearch results),
data/api/names/<법령ID>.json (texts of successor acts not already in data/api/),
data/api/names/context.json (name-level + row-level evidence).
The law.go.kr OC key is read by law_api.call and never written anywhere.
"""
from __future__ import annotations

import difflib
import hashlib
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import law_api  # noqa: E402
from law_api import as_list  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
API = ROOT / "data" / "api"
NAMES = API / "names"
ROWS = ROOT / "results" / "api_unresolved.json"
OUT = ROOT / "results" / "verify" / "outdated.json"
DOT = re.compile(r"[ㆍ·・‧∙]")


def clean(name: str) -> str:
    """Display form: drop box-drawing/newline debris from the parser, collapse spaces."""
    name = re.sub(r"[│\n\r]", " ", name)
    return re.sub(r"\s+", " ", name).strip()


def key(name: str) -> str:
    """Comparison form: no spaces, unified 가운뎃점."""
    return DOT.sub("ㆍ", re.sub(r"\s+", "", clean(name)))


def flat(x) -> list[str]:
    if isinstance(x, str):
        return [x]
    out: list[str] = []
    for v in as_list(x):
        out += flat(v)
    return out


def flat_all(x) -> list[str]:
    """Every string anywhere in a JSON value."""
    if isinstance(x, str):
        return [x]
    vals = x.values() if isinstance(x, dict) else x if isinstance(x, list) else []
    out: list[str] = []
    for v in vals:
        out += flat_all(v)
    return out


def act_path(law_id: str) -> Path | None:
    """'<법령ID>' = current text (data/api or data/api/names); 'old_<MST>' = a historical version."""
    for p in (API / f"{law_id}.json", NAMES / f"{law_id}.json"):
        if p.exists():
            return p
    return None


def load(law_id: str) -> dict | None:
    p = act_path(law_id)
    return json.loads(p.read_text(encoding="utf-8"))["법령"] if p else None


def fields(node) -> list[str]:
    """Every '...내용' string below an article node (조문내용, 항내용, 호내용, 목내용)."""
    out: list[str] = []
    if isinstance(node, list):
        for v in node:
            out += fields(v)
    elif isinstance(node, dict):
        for k, v in node.items():
            if k.endswith("내용") and isinstance(v, str):
                out.append(v)
            elif k.endswith("내용"):
                out += flat(v)
            elif k in ("항", "호", "목"):
                out += fields(v)
    return out


def parse_art(s: str) -> tuple[str, str]:
    m = re.fullmatch(r"제(\d+)조(?:의(\d+))?", s.strip())
    if not m:
        raise ValueError(s)
    return m.group(1), m.group(2) or ""


def article(L: dict, art_str: str) -> list[str]:
    no, br = parse_art(art_str)
    for u in as_list((L.get("조문") or {}).get("조문단위")):
        if u.get("조문여부") == "조문" and u.get("조문번호") == no and (u.get("조문가지번호") or "") == br:
            return fields(u)
    return []


def addenda(L: dict) -> list[dict]:
    out = []
    for b in as_list((L.get("부칙") or {}).get("부칙단위")):
        out.append({"date": b.get("부칙공포일자", ""), "no": b.get("부칙공포번호", ""),
                    "lines": flat(b.get("부칙내용"))})
    return out


def search(name: str, nw: str | None, target: str = "law") -> list[dict]:
    """lawSearch.do; target=law gives current acts, target=eflaw also the 연혁 versions (old names)."""
    NAMES.joinpath("search").mkdir(parents=True, exist_ok=True)
    tag = f"{name}|{nw}" if target == "law" else f"{name}|{nw}|{target}"
    h = hashlib.sha1(tag.encode()).hexdigest()[:16]
    cache = NAMES / "search" / f"{h}.json"
    if cache.exists():
        hits = json.loads(cache.read_text(encoding="utf-8"))["hits"]
    else:
        p = dict(target=target, query=name, display=100)
        if nw:
            p["nw"] = nw
        d = law_api.call("lawSearch.do", **p)["LawSearch"]
        hits = [{k: v for k, v in x.items() if k != "법령상세링크"} for x in as_list(d.get("law"))]
        cache.write_text(json.dumps({"query": name, "nw": nw, "hits": hits}, ensure_ascii=False, indent=1),
                         encoding="utf-8")
    return hits


def fetch_current(law_id: str, mst: str) -> None:
    """Text of the version a search hit names (current, or 시행예정 for acts not yet in force)."""
    if act_path(law_id):
        return
    d = law_api.call("lawService.do", target="law", MST=mst)
    if "법령" not in d:
        return
    NAMES.mkdir(parents=True, exist_ok=True)
    (NAMES / f"{law_id}.json").write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")


def fetch_version(mst: str) -> str:
    """Historical version text, saved as data/api/names/old_<MST>.json."""
    src = f"old_{mst}"
    if not act_path(src):
        d = law_api.call("lawService.do", target="law", MST=mst)
        if "법령" in d:
            (NAMES / f"{src}.json").write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
    return src


def history(name: str, cur_by_id: dict) -> list[dict]:
    """Every 법령ID that ever carried exactly this name, with its version trail."""
    vers = [h for h in search(name, None, "eflaw") if h.get("법령구분명") == "법률"]
    out = []
    for law_id in sorted({h["법령ID"] for h in vers if key(h["법령명한글"]) == key(name)}):
        trail = sorted({(h["공포일자"], h["공포번호"], h["법령일련번호"], h["법령명한글"], h["제개정구분명"],
                         h.get("현행연혁코드", "")) for h in vers if h["법령ID"] == law_id})
        old = [t for t in trail if key(t[3]) == key(name)]
        repeal = [t for t in old if "폐지" in t[4]]  # 폐지/타법폐지 entries carry no article text
        old = [t for t in old if "폐지" not in t[4]] or old
        last_old = old[-1]
        after = [t for t in trail if t > last_old]
        ent = {"법령ID": law_id, "old_name_versions": len(old),
               "last_old": {"공포일자": last_old[0], "공포번호": last_old[1], "MST": last_old[2],
                            "제개정구분명": last_old[4]},
               "current_name": cur_by_id.get(law_id), "first_after": None}
        if after:
            t = after[0]
            ent["first_after"] = {"공포일자": t[0], "공포번호": t[1], "MST": t[2], "name": t[3], "제개정구분명": t[4]}
        if repeal:
            t = repeal[-1]
            ent["repealed"] = {"공포일자": t[0], "공포번호": t[1], "MST": t[2], "제개정구분명": t[4]}
            ent["first_after"] = None
        ent["old_text"] = fetch_version(last_old[2])
        out.append(ent)
    return out


# Successor texts to search for 부칙 "다른 법률의 개정" (identified by reading the 부칙/history above;
# acts with the same 법령ID are added automatically).
SUCCESSORS = {
    "공사채 등록법": ["012514"], "공유수면관리법": ["011186"], "국가균형발전 특별법": ["014455"],
    "국유재산의 현물출자에 관한 법률": ["001598"], "농어촌발전 특별조치법": ["001979"], "도시계획법": ["009294"],
    "수도권신공항건설 촉진법": ["012522"], "신발전지역 육성을 위한 투자촉진 특별법": ["012067"],
    "저탄소 녹색성장 기본법": ["014152"], "지역균형개발 및 지방중소기업 육성에 관한 법률": ["012067", "001476"],
    "항공법": ["012522", "012523", "012524"], "화재예방, 소방시설 설치ㆍ유지 및 안전관리에 관한 법률": ["014189"],
    "정보격차해소에 관한 법률": ["000028"], "하천구역편입토지 보상에 관한 특별조치법": ["010948"],
    "일제강점하 강제동원피해 진상규명 등에 관한 특별법": ["011169"], "임대주택법": ["009595"],
    "공인중개사의 업무 및 부동산 거래신고에 관한 법률": ["012480"], "해사안전법": ["014483"],
    "수산물품질관리법": ["001978"], "입양특례법": ["014473"], "신에너지 및 재생에너지 개발ㆍ이용ㆍ보급 촉진법": ["013670"],
    "어업협정체결에 따른 어업인 등의 지원 및 수산업발전특별법": ["011432"],
}
HEADER = re.compile(r"일부(?:개정법률\s*일부)?를\s*다음과\s*같이\s*개정한다|중\s*다음과\s*같이\s*개정한다")


def amendments(citing_title: str, srcs: list[str]) -> list[dict]:
    """부칙 '다른 법률의 개정' blocks in the successor acts that amend the citing act."""
    out = []
    want = re.sub(r"\s+", "", citing_title)
    for src in srcs:
        L = load(src)
        if not L:
            continue
        for b in addenda(L):
            lines = [x.strip() for x in b["lines"]]
            for i, ln in enumerate(lines):
                if HEADER.search(ln) and want in re.sub(r"\s+", "", ln):
                    body = []
                    for nx in lines[i + 1: i + 40]:
                        if HEADER.search(nx) or re.match(r"제\d+조\(", nx):
                            break
                        body.append(nx)
                    out.append({"in": src, "부칙": f"{b['no']} {b['date']}", "header": ln, "body": body,
                                "부칙시행": next((x for x in lines if x.startswith("제1조(시행일)") or
                                                 x.startswith("① (시행일)") or "(시행일)" in x[:12]), "")})
    return out


TODAY = "20261210"


def later_versions(citing_id: str) -> list[dict]:
    """Versions of the citing act promulgated AFTER the corpus text but already in force.

    law.go.kr's 현행 text is the version with the latest 시행일; an amendment promulgated later
    but in force earlier (시행일 역전) can be missing from it. Such versions are fetched so the
    citing article can be re-read there."""
    L = load(citing_id)
    info = L["기본정보"]
    hits = [h for h in search(info["법령명_한글"], None, "eflaw")
            if h.get("법령ID") == citing_id and h["공포일자"] > info["공포일자"] and h["시행일자"] <= TODAY]
    out, seen = [], set()
    for h in sorted(hits, key=lambda h: (h["공포일자"], h["공포번호"])):
        if h["법령일련번호"] in seen:
            continue
        seen.add(h["법령일련번호"])
        out.append({"공포일자": h["공포일자"], "공포번호": h["공포번호"], "시행일자": h["시행일자"],
                    "제개정구분명": h["제개정구분명"], "text": fetch_version(h["법령일련번호"])})
    return out


def gather() -> None:
    rows = json.loads(ROWS.read_text(encoding="utf-8"))
    index = json.loads((API / "index.json").read_text(encoding="utf-8"))
    statutes = [x for x in index if x["법령구분명"] in ("법률", "헌법")]
    cur_keys = {key(x["법령명한글"]): x for x in statutes}
    names = sorted({clean(r["target_name"]) for r in rows})

    # 1. lawSearch: current + 연혁 hits (a hit whose current name differs = renamed under same 법령ID)
    by_name: dict[str, dict] = {}
    for n in names:
        hits = search(n, None) + search(n, "1")
        laws = {}
        for h in hits:
            if h.get("법령구분명") in ("법률", "헌법"):
                laws.setdefault(h["법령ID"], {"법령ID": h["법령ID"], "법령명한글": h["법령명한글"],
                                             "현행연혁코드": h.get("현행연혁코드"), "공포일자": h.get("공포일자"),
                                             "공포번호": h.get("공포번호"), "MST": h.get("법령일련번호"),
                                             "시행일자": h.get("시행일자")})
        close = difflib.get_close_matches(key(n), list(cur_keys), n=3, cutoff=0.8)
        by_name[n] = {"key": key(n), "law_hits": list(laws.values()),
                      "close_current": [cur_keys[c]["법령명한글"] + " (" + cur_keys[c]["법령ID"] + ")" for c in close],
                      "addenda_mentions": []}
        for law_id, h in laws.items():
            fetch_current(law_id, h["MST"])
        by_name[n]["history"] = history(n, {x["법령ID"]: x["법령명한글"] for x in statutes})

    # 2. 부칙 scan over every current statute text we hold: lines quoting 「old name」
    paths = sorted(API.glob("[0-9]*.json")) + sorted(NAMES.glob("[0-9]*.json"))  # current texts only
    seen = set()
    pats = {n: re.compile("「" + r"\s*".join(map(re.escape, by_name[n]["key"])) + "」") for n in names}
    # old 부칙 often write names without 「」: accept a bare name only on a deeming line
    bare = {n: re.compile(r"(?<![가-힣])" + r"\s*".join(map(re.escape, by_name[n]["key"])) + r"(?![가-힣])") for n in names}
    DEEM = re.compile(r"인용(?:한|하고\s*있는|하는)\s*경우")
    for p in paths:
        L = json.loads(p.read_text(encoding="utf-8"))["법령"]
        info = L["기본정보"]
        if info["법령ID"] in seen:
            continue
        seen.add(info["법령ID"])
        for b in addenda(L):
            for ln in b["lines"]:
                norm = DOT.sub("ㆍ", ln)
                for n, pat in pats.items():
                    if pat.search(norm) or (DEEM.search(norm) and bare[n].search(norm)):
                        by_name[n]["addenda_mentions"].append(
                            {"in": info["법령명_한글"], "법령ID": info["법령ID"], "부칙": f"{b['no']} {b['date']}",
                             "deeming": bool(DEEM.search(ln)), "line": ln.strip()})

    # 3. per-row context: full citing article + the field carrying the citation
    ctx_rows = {}
    later_cache: dict[str, list] = {}
    for i, r in enumerate(rows, 1):
        rid = f"N{i:05d}"
        L = load(r["citing_id"])
        flds = article(L, r["citing_art"]) if L else []
        n = clean(r["target_name"])
        k = by_name[n]["key"]
        hit = [f for f in flds if k[:6] in DOT.sub("ㆍ", re.sub(r"\s+", "", f))]
        succ = [h["법령ID"] for h in by_name[n].get("history", []) if h.get("current_name")] + SUCCESSORS.get(n, [])
        if r["citing_id"] not in later_cache:
            later_cache[r["citing_id"]] = later_versions(r["citing_id"])
        later = []
        for v in later_cache[r["citing_id"]]:
            Lv = load(v["text"])
            fv = article(Lv, r["citing_art"]) if Lv else []
            still = any(k in DOT.sub("ㆍ", re.sub(r"\s+", "", f)) for f in fv)
            later.append({**v, "article_still_cites_old_name": still,
                          "article_text": [f for f in fv if r["art_str"] in f or not still][:3]})
        ctx_rows[rid] = {"name": n, "citing": f"{r['citing_title']} ({r['citing_id']}) {r['citing_art']}",
                         "later_versions": later,
                         "successor_amends_citing_act": amendments(r["citing_title"], succ),
                         "cites": f"{r['art_str']}" + (f" 제{r['para']}항" if r["para"] else ""),
                         "fields_with_citation": hit, "article": flds}
    NAMES.mkdir(parents=True, exist_ok=True)
    (NAMES / "context.json").write_text(json.dumps({"names": by_name, "rows": ctx_rows}, ensure_ascii=False, indent=1),
                                        encoding="utf-8")
    print(len(names), "names,", len(ctx_rows), "rows ->", NAMES / "context.json")


def show(ids: list[str]) -> None:
    ctx = json.loads((NAMES / "context.json").read_text(encoding="utf-8"))
    for rid in ids:
        c = ctx["rows"][rid]
        print(f"== {rid} | {c['name']} {c['cites']} | cited from {c['citing']}")
        for f in c["fields_with_citation"] or c["article"]:
            print("   ", f.strip())


def show_article(law_id: str, art: str) -> None:
    L = load(law_id)
    print(L["기본정보"]["법령명_한글"] if L else "(no text)")
    for f in article(L, art) if L else []:
        print("   ", f.strip())


def check() -> None:
    out = json.loads(OUT.read_text(encoding="utf-8"))
    rows = json.loads(ROWS.read_text(encoding="utf-8"))
    bad = 0
    for i, r in enumerate(rows, 1):
        rid = f"N{i:05d}"
        v = out["rows"].get(rid)
        if not v:
            print(rid, "missing"); bad += 1; continue
        L = load(r["citing_id"])
        cq = v.get("citing_quote", "")
        flds = article(L, r["citing_art"])
        joined = " ".join(f.strip() for f in flds)  # only for items shorter than 40 chars
        if len(cq) < 40 or not (any(cq in f for f in flds) or cq in joined) or cq in r["snippet"]:
            print(rid, "citing_quote bad"); bad += 1
        tq, src = v.get("target_quote", ""), v.get("target_source", "")
        nm = out["names"].get(v["name"], {})
        if tq:
            p = act_path(src) if src else None
            strings = flat_all(json.loads(p.read_text(encoding="utf-8"))) if p else []
            if len(tq) < 20 or not any(tq in s for s in strings):
                print(rid, "target_quote bad", src); bad += 1
        elif v.get("class", nm.get("class")) not in ("not_an_act", "unknown"):
            print(rid, "target_quote empty for class", v.get("class", nm.get("class"))); bad += 1
        if not v.get("note"):
            print(rid, "note missing"); bad += 1
    print("checked", len(rows), "rows;", bad, "problems")


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "gather"
    {"gather": lambda: gather(), "show": lambda: show(sys.argv[2:]),
     "article": lambda: show_article(sys.argv[2], sys.argv[3]), "check": lambda: check()}[cmd]()
