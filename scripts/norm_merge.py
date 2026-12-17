"""Merge data/norm/parts/<id>_<lo>_<hi>.json into data/norm/<id>.json once all parts of an act exist.

  python3 scripts/norm_merge.py [--decree] [<id> ...]   # --decree: data/norm_decree/parts -> data/norm_decree;
                                                        # ids: merge only those (others are left alone)
"""
import json
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from norm_units import units  # noqa: E402

NORM = Path(__file__).resolve().parent.parent / "data" / "norm"


def main():
    global NORM
    args = sys.argv[1:]
    if "--decree" in args:
        NORM = NORM.parent / "norm_decree"
    only = {a for a in args if a != "--decree"}
    parts = defaultdict(list)
    for p in sorted((NORM / "parts").glob("*_*_*.json")):
        lid, lo, hi = p.stem.split("_")
        if only and lid not in only:
            continue
        parts[lid].append((int(lo), int(hi), p))
    for lid, ps in sorted(parts.items()):
        ps.sort()
        n = len(units(lid))
        cover = 0
        for lo, hi, _ in ps:
            if lo != cover:
                break
            cover = hi
        if cover != n:
            print(lid, f"incomplete: covered {cover}/{n}")
            continue
        docs = [json.loads(p.read_text(encoding="utf-8")) for _, _, p in ps]
        out = {"act_id": lid, "act_name": docs[0].get("act_name", ""),
               "reader": ", ".join(sorted({d.get("reader", "") for d in docs})),
               "norms": [x for d in docs for x in d.get("norms", [])],
               "observations": [x for d in docs for x in d.get("observations", [])]}
        guides = {d.get("guide") for d in docs}
        if len(guides) == 1 and None not in guides:  # every part read under the same guide (docs/NORM_BRIEF.md)
            out["guide"] = guides.pop()
        (NORM / f"{lid}.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
        print(lid, "merged", len(ps), "parts,", len(out["norms"]), "norms")


if __name__ == "__main__":
    main()
