"""Scheduled (not yet in force) versions of the acts involved in findings.

  python3 scripts/future_api.py    # data/api/future/index.json + data/api/future/<법령ID>_<시행일자>.json

Only acts that appear in results/api_findings.json (citing or target) are fetched.
"""
import json
import time
import urllib.parse
import urllib.request

from law_api import API, BASE, as_list, call, oc

FUT = API / "future"


def list_scheduled() -> list[dict]:
    rows, page = [], 1
    while True:
        try:
            d = call("lawSearch.do", target="eflaw", nw=2, display=100, page=page, query="*")["LawSearch"]
        except Exception as e:
            print("list page", page, "failed:", e)
            return rows
        laws = as_list(d.get("law"))
        rows += laws
        if not laws or len(rows) >= int(d["totalCnt"]):
            return rows
        page += 1


def fetch_version(mst: str, ef: str) -> dict:
    params = {"OC": oc(), "type": "JSON", "target": "eflaw", "MST": mst, "efYd": ef}
    url = BASE + "lawService.do?" + urllib.parse.urlencode(params)
    req = urllib.request.Request(url, headers={"User-Agent": "krlaw-research/0.1"})
    with urllib.request.urlopen(req, timeout=60) as r:
        body = r.read()
    time.sleep(1)
    return json.loads(body)


def main() -> None:
    FUT.mkdir(parents=True, exist_ok=True)
    rows = list_scheduled()
    (FUT / "index.json").write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")
    print("scheduled versions:", len(rows))
    findings = json.loads((API.parent.parent / "results" / "api_findings.json").read_text())
    ids = {f["citing_id"] for f in findings} | {f["target_id"] for f in findings if f["target_id"]}
    todo = [r for r in rows if r["법령ID"] in ids]
    print("relevant:", len(todo))
    for r in todo:
        out = FUT / f"{r['법령ID']}_{r['시행일자']}.json"
        if out.exists():
            continue
        try:
            d = fetch_version(r["법령일련번호"], r["시행일자"])
        except Exception as e:
            print("FAIL", r["법령명한글"], r["시행일자"], e)
            continue
        out.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
        print("saved", out.name, r["법령명한글"])


if __name__ == "__main__":
    main()
