"""National Law Information Center (law.go.kr) Open API client.

  python3 scripts/law_api.py 대한민국헌법          # search by name, fetch current text
  python3 scripts/law_api.py --mst 61603          # fetch by 법령일련번호

Saves data/api/<법령ID>.json. Needs LAW_GO_KR_OC in .env (git-ignored).
`load_act(path)` turns the JSON into krlaw.Act, the same shape the Markdown parser gives.
"""
from __future__ import annotations

import argparse
import json
import re
import time
import urllib.parse
import urllib.request
from pathlib import Path

from krlaw import CIRCLED, DATA, ROOT, Act, Article, desig

API = DATA / "api"
BASE = "https://www.law.go.kr/DRF/"
ART_HEAD_TEXT = re.compile(r"^제\d+조(?:의\d+)?\s*(?:\([^)]*\))?")
ART_DELETED = re.compile(r"^제\d+조(?:의\d+)?\s*(?:\([^)]*\))?\s*삭제")


def oc() -> str:
    env = ROOT / ".env"
    for line in env.read_text().splitlines():
        if line.startswith("LAW_GO_KR_OC="):
            return line.split("=", 1)[1].strip()
    raise SystemExit("LAW_GO_KR_OC missing in .env")


def call(endpoint: str, **params) -> dict:
    params = {"OC": oc(), "type": "JSON", **params}
    url = BASE + endpoint + "?" + urllib.parse.urlencode(params)
    req = urllib.request.Request(url, headers={"User-Agent": "krlaw-research/0.1"})
    with urllib.request.urlopen(req, timeout=60) as r:
        body = r.read()
    time.sleep(1)  # be polite
    return json.loads(body)


def search(name: str) -> list[dict]:
    d = call("lawSearch.do", target="law", query=name)["LawSearch"]
    laws = d.get("law") or []
    return laws if isinstance(laws, list) else [laws]


def fetch(mst: str) -> Path:
    d = call("lawService.do", target="law", MST=mst)
    law_id = d["법령"]["기본정보"]["법령ID"]
    API.mkdir(parents=True, exist_ok=True)
    out = API / f"{law_id}.json"
    out.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
    print("saved", out, d["법령"]["기본정보"]["법령명_한글"])
    return out


def as_list(x):
    if x is None:
        return []
    return x if isinstance(x, list) else [x]


def texts(node) -> list[str]:
    """All '...내용' strings below a 항/호/목 node, in document order."""
    if isinstance(node, str):
        return [node]
    out: list[str] = []
    if isinstance(node, list):
        for v in node:
            out += texts(v)
    elif isinstance(node, dict):
        for k, v in node.items():
            if k.endswith("내용") or k in ("호", "목"):
                out += texts(v)
    return out


def load_act(path: Path) -> Act:
    L = json.loads(path.read_text(encoding="utf-8"))["법령"]
    info = L["기본정보"]
    meta = {"제목": info["법령명_한글"], "법령ID": info["법령ID"], "시행일자": info["시행일자"],
            "공포일자": info["공포일자"], "공포번호": info["공포번호"], "출처": "law.go.kr API"}
    arts: dict[int, Article] = {}
    order: list[int] = []
    for u in as_list(L["조문"]["조문단위"]):
        if u.get("조문여부") != "조문":
            continue  # 전문 = 편·장·절 headings
        num = desig(int(u["조문번호"]), int(u["조문가지번호"]) if u.get("조문가지번호") else None)
        head = u.get("조문내용", "").strip()
        a = Article(num=num, title=u.get("조문제목", ""), deleted=bool(ART_DELETED.match(head)))
        a.in_force_from = u.get("조문시행일자", "")
        a.body.append(ART_HEAD_TEXT.sub("", head, count=1))
        if a.deleted:
            m = re.search(r"삭제\s*<([^>]*)>", head)
            a.deleted_note = m.group(1).strip() if m else ""
        for p in as_list(u.get("항")):
            sym = (p.get("항번호") or "").strip()
            ptexts = texts(p)
            pm = re.fullmatch(r"<(\d+)>", sym)
            pno = CIRCLED.get(sym) or (int(pm.group(1)) if pm else None)
            if pno:
                body = ptexts[0].strip()
                body = body[len(sym):].strip() if body.startswith(sym) else body
                a.paras[pno] = body.startswith("삭제")
                if ptexts:
                    ptexts[0] = body
            a.body += ptexts
        order.append(num)
        arts.setdefault(num, a)
    dups = sorted({n for n in order if order.count(n) > 1})
    headings = [u.get("조문내용", "") for u in as_list(L["조문"]["조문단위"]) if u.get("조문여부") != "조문"] \
        if L.get("조문") else []
    repealed = not arts and any(re.search(r"(?:이를|을|를)\s*폐지한다", h) for h in headings)
    return Act(path=path, meta=meta, articles=arts, duplicates=dups, repealed=repealed)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("name", nargs="?")
    ap.add_argument("--mst")
    a = ap.parse_args()
    if a.mst:
        fetch(a.mst)
    else:
        hits = [h for h in search(a.name) if h.get("현행연혁코드") == "현행"]
        exact = [h for h in hits if h["법령명한글"].replace(" ", "") == a.name.replace(" ", "")]
        h = (exact or hits)[0]
        print("found", h["법령명한글"], "MST", h["법령일련번호"], "시행", h["시행일자"])
        fetch(h["법령일련번호"])
