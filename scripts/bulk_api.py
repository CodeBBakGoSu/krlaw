"""Bulk download of current acts from law.go.kr.

  python3 scripts/bulk_api.py list                 # data/api/index.json (all current acts, ~5,600)
  python3 scripts/bulk_api.py fetch --kind 법률     # every current 법률 -> data/api/<법령ID>.json

Resumable: files already on disk are skipped. 1 s between calls (law_api.call).
"""
import argparse
import json
import sys
from concurrent.futures import ThreadPoolExecutor

from law_api import API, call, fetch


def list_all() -> None:
    rows, page = [], 1
    while True:
        d = call("lawSearch.do", target="law", display=100, page=page)["LawSearch"]
        laws = d.get("law") or []
        laws = laws if isinstance(laws, list) else [laws]
        rows += laws
        total = int(d["totalCnt"])
        print(f"page {page}: {len(rows)}/{total}", flush=True)
        if not laws or len(rows) >= total:
            break
        page += 1
    API.mkdir(parents=True, exist_ok=True)
    (API / "index.json").write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")


def fetch_kind(kind: str, workers: int = 4) -> None:
    rows = json.loads((API / "index.json").read_text())
    todo = [r for r in rows if r["법령구분명"] == kind and r["현행연혁코드"] == "현행"]
    print(f"{len(todo)} acts of kind {kind}", flush=True)
    fails = []
    todo = [r for r in todo if not (API / f"{r['법령ID']}.json").exists()]
    print(f"{len(todo)} still to fetch, {workers} workers", flush=True)

    def one(r):
        try:
            fetch(r["법령일련번호"])
        except Exception as e:  # keep going; report at the end
            fails.append((r["법령명한글"], r["법령일련번호"], repr(e)))
            print("FAIL", r["법령명한글"], e, flush=True)

    with ThreadPoolExecutor(workers) as ex:
        for i, _ in enumerate(ex.map(one, todo), 1):
            if i % 50 == 0:
                print(f"progress {i}/{len(todo)}", flush=True)
    print(f"done, {len(fails)} failures", flush=True)
    if fails:
        (API / "failures.json").write_text(json.dumps(fails, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["list", "fetch"])
    ap.add_argument("--kind", default="법률")
    ap.add_argument("--workers", type=int, default=4)
    a = ap.parse_args()
    sys.stdout.reconfigure(line_buffering=True)
    list_all() if a.cmd == "list" else fetch_kind(a.kind, a.workers)
