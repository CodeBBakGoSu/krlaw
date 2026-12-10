"""Replace snapshots that are not yet in force on REF_DATE with the version in force on REF_DATE.

law.go.kr's `target=law` returns the latest promulgated version, which can be scheduled for later.
For each data/api/<id>.json with 시행일자 > REF_DATE: look up the in-force version (eflaw, nw=3),
fetch it with lawService target=eflaw, keep the scheduled one under data/api/scheduled/<id>.json.
"""
import json
import shutil
import sys

from future_api import fetch_version
from law_api import API, as_list, call

REF_DATE = sys.argv[1] if len(sys.argv) > 1 else "20261210"


def main():
    (API / "scheduled").mkdir(exist_ok=True)
    for p in sorted(API.glob("[0-9]*.json")):
        b = json.loads(p.read_text(encoding="utf-8"))["법령"]["기본정보"]
        if b["시행일자"] <= REF_DATE:
            continue
        lid, name = b["법령ID"], b["법령명_한글"]
        hits = as_list(call("lawSearch.do", target="eflaw", nw=3, query=name, display=50)["LawSearch"].get("law"))
        cur = [h for h in hits if h["법령ID"] == lid and h["시행일자"] <= REF_DATE]
        if not cur:
            print(lid, name, "no in-force version found")
            continue
        h = max(cur, key=lambda h: h["시행일자"])
        doc = fetch_version(h["법령일련번호"], h["시행일자"])
        got = doc.get("법령", {}).get("기본정보", {})
        if got.get("시행일자", "") > REF_DATE or not doc.get("법령", {}).get("조문"):
            print(lid, name, "fetch returned", got.get("시행일자"), "- kept old")
            continue
        shutil.move(p, API / "scheduled" / p.name)
        p.write_text(json.dumps(doc, ensure_ascii=False), encoding="utf-8")
        print(lid, name, b["시행일자"], "->", got["시행일자"], "MST", h["법령일련번호"])


if __name__ == "__main__":
    main()
