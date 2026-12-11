"""Read the delegated rules (시행령 / 시행규칙) of an act.

An act often leaves its content to a decree: "대통령령으로 정하는 주주", "총리령으로 정하는 기준". The two places in an
act that use the same words can be filled differently by the decree, so a reading that depends on such words is not
finished until the decree has been read.

  python3 scripts/decree.py 009205                # list the decrees of the act and cache them
  python3 scripts/decree.py 009205 --art 16       # decree articles that cite 법 제16조 (candidates, read them)
  python3 scripts/decree.py 009205 --show 13      # full text of 시행령 제13조 (add --rule 시행규칙 for the rule)

Cache: data/decree/<법령ID>.json (git-ignored) and data/decree/index.json. The key is read from .env by law_api.
"""
import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import law_api as L  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
API = ROOT / "data" / "api"
DIR = ROOT / "data" / "decree"
INDEX = DIR / "index.json"


def strs(v):
    if isinstance(v, str):
        yield v
    elif isinstance(v, dict):
        for x in v.values():
            yield from strs(x)
    elif isinstance(v, list):
        for x in v:
            yield from strs(x)


def act_name(act_id):
    d = json.loads((API / f"{act_id}.json").read_text(encoding="utf-8"))
    return d["법령"]["기본정보"]["법령명_한글"]


def decrees(act_id):
    """Return [(kind, name, decree_id)] for the act, fetching and caching on first use."""
    DIR.mkdir(parents=True, exist_ok=True)
    index = json.loads(INDEX.read_text(encoding="utf-8")) if INDEX.exists() else {}
    if act_id in index:
        return [tuple(x) for x in index[act_id]]
    name = act_name(act_id)
    found = []
    for kind in ("시행령", "시행규칙"):
        for x in L.search(f"{name} {kind}"):
            n = x.get("법령명한글", "")
            if not n.startswith(f"{name} {kind}"):
                continue
            did = x["법령ID"]
            path = DIR / f"{did}.json"
            if not path.exists():
                d = L.call("lawService.do", target="law", MST=x["법령일련번호"])
                path.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
            found.append((kind, n, did))
    index[act_id] = found
    INDEX.write_text(json.dumps(index, ensure_ascii=False, indent=1), encoding="utf-8")
    return found


def articles(decree_id):
    d = json.loads((DIR / f"{decree_id}.json").read_text(encoding="utf-8"))
    units = d["법령"]["조문"]["조문단위"]
    for u in units if isinstance(units, list) else [units]:
        if u.get("조문여부") != "조문":
            continue
        lines = [s.strip() for k in ("조문내용", "항") for s in strs(u.get(k, "")) if len(s.strip()) > 3]
        art = u["조문번호"] + (f"의{u['조문가지번호']}" if u.get("조문가지번호") else "")
        yield art, lines


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("act_id")
    ap.add_argument("--art", help="list decree articles that cite 법 제<art>조")
    ap.add_argument("--show", help="print decree article <n> (e.g. 13, 13의2)")
    ap.add_argument("--rule", default="시행령", choices=["시행령", "시행규칙"])
    a = ap.parse_args()
    ds = decrees(a.act_id)
    if not ds:
        print("no decree found for", act_name(a.act_id))
        return
    for kind, name, did in ds:
        if not (a.art or a.show):
            print(kind, did, name)
            continue
        if kind != a.rule and a.show:
            continue
        cite = re.compile(rf"법\s*제{a.art}조(?!의)") if a.art else None
        for art, lines in articles(did):
            if a.show and art == a.show:
                print(f"== {name} 제{art}조")
                print("\n".join(lines))
            elif cite and any(cite.search(s) for s in lines):
                print(f"== {name} 제{art}조")
                print("\n".join(s for s in lines if cite.search(s)))


if __name__ == "__main__":
    main()
