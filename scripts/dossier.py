"""Print a reading dossier for findings: the citing sentence and the target provision's state."""
import json
import re
import sys

from krlaw import RESULTS, clean
from law_api import API, as_list, load_act

fc = json.loads((RESULTS / "api_future_check.json").read_text())
findings = json.loads((RESULTS / "api_findings.json").read_text())
lo, hi = int(sys.argv[1]), int(sys.argv[2])
raw_cache, act_cache = {}, {}


def raw_unit(lid, art):
    if lid not in raw_cache:
        L = json.loads((API / f"{lid}.json").read_text())["법령"]
        raw_cache[lid] = as_list(L["조문"]["조문단위"]) if L.get("조문") else []
    n, m = divmod(art, 100)
    for u in raw_cache[lid]:
        if u.get("조문여부") == "조문" and u["조문번호"] == str(n) and (u.get("조문가지번호") or "") == (str(m) if m else ""):
            return u
    return None


for f in findings[lo:hi]:
    if fc[f["id"]]["status"].startswith("fixed"):
        continue
    a = act_cache.setdefault(f["citing_id"], load_act(API / f"{f['citing_id']}.json"))
    core = f["snippet"].strip()[-30:]
    seg = next((clean(s) for art in a.articles.values() for s in art.body if core in clean(s)), f["snippet"])
    k = seg.find(core)
    ctx = seg[max(0, k - 160): k + 30 + 90].replace("\n", " ")
    u = raw_unit(f["target_id"], f["art"]) if f["target_id"] else None
    tstate = ""
    if u:
        tstate = u["조문내용"].strip()[:70]
        if u.get("조문이동이후") not in (None, "", "000000"):
            tstate += f" [이동→{u['조문이동이후']}]"
        if f["para"]:
            ps = [p.get("항내용", "")[:40] if isinstance(p.get("항내용"), str) else "" for p in as_list(u.get("항"))]
            tstate += f" | 항수 {len(ps)}" + (f" | 해당항: {ps[f['para']-1]}" if f["para"] <= len(ps) else "")
    print(f"## {f['id']} {f['verdict']} | {f['citing_title']} {f['citing_art']} → 「{f['target_name']}」 {f['art_str']}"
          f"{' 제%d항' % f['para'] if f['para'] else ''} | 삭제:{f['deleted_on'] or '-'}")
    print("   문맥:", ctx)
    print("   대상:", tstate or "(조문 없음)")
