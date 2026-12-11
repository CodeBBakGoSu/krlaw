"""Print the units a review part covers, with the first-pass norms, for reading one by one.

  python3 scripts/norm_review_show.py data/norm/review/parts/<id>_<lo>_<hi>.json [--from N] [--count M]

First-pass labels are NOT reliable (workers used different criteria); decide each unit from its text by
docs/NORM_GUIDE.md.
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from norm_units import units  # noqa: E402

NORM = Path(__file__).resolve().parent.parent / "data" / "norm"

if __name__ == "__main__":
    lid, lo, hi = Path(sys.argv[1]).stem.split("_")
    lo, hi = int(lo), int(hi)
    a = sys.argv[2:]
    start = int(a[a.index("--from") + 1]) if "--from" in a else 0
    count = int(a[a.index("--count") + 1]) if "--count" in a else 10**9
    old = json.loads((NORM / f"{lid}.json").read_text(encoding="utf-8"))
    by = {}
    for n in old["norms"]:
        by.setdefault(n["key"], []).append(n)
    print(f"# {old['act_name']} ({lid}) units[{lo}:{hi}]")
    for i, u in enumerate(units(lid)[lo:hi]):
        if i < start or i >= start + count:
            continue
        flag = " [DELETED - no norm needed]" if u["deleted"] else ""
        print(f"\n## [{i}] key={u['key']} {u['art_str']} {u.get('title') or ''}{flag}")
        if u.get("lead") and u["para"]:
            print(f"lead: {u['lead']}")
        print(u["text"])
        for n in by.get(u["key"], []):
            print(f"  first-pass: {n['kind']} | {n.get('subject','')} | {n['quote'][:60]} | targets={n.get('targets', [])}")
