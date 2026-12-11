"""Replace data/norm/<id>.json norms with the reviewed ones once review parts cover every unit.

  python3 scripts/norm_review_merge.py            # merge every fully covered act, report the rest
Observations: first-pass ones are kept; review observations are appended. Norms keep fixed_by when the
same (key, kind) existed before. Every merged act is validated with --strict rules.
"""
import json
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from norm_units import units  # noqa: E402
from norm_validate import validate  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
NORM = ROOT / "data" / "norm"
PARTS = NORM / "review" / "parts"


def main():
    parts = defaultdict(list)
    for p in PARTS.glob("*.json"):
        lid, lo, hi = p.stem.split("_")
        parts[lid].append((int(lo), int(hi), p))
    merged, waiting = [], []
    for f in sorted(NORM.glob("*.json")):
        lid = f.stem
        n = len(units(lid))
        rng = sorted(parts.get(lid, []))
        pos = 0
        for lo, hi, _ in rng:
            if lo == pos:
                pos = hi
        if pos < n:
            waiting.append(lid)
            continue
        errs = [e for lo, hi, p in rng for e in validate(lid, p, lo, hi, strict=True)]
        if errs:
            print(lid, "INVALID", errs[:3])
            continue
        old = json.loads(f.read_text(encoding="utf-8"))
        fixed = {(x["key"], x["kind"]): x["fixed_by"] for x in old["norms"] if x.get("fixed_by")}
        norms, obs, readers = [], list(old.get("observations", [])), []
        for lo, hi, p in rng:
            d = json.loads(p.read_text(encoding="utf-8"))
            readers.append(d.get("reader", ""))
            for x in d["norms"]:
                if (x["key"], x["kind"]) in fixed:
                    x["fixed_by"] = fixed[(x["key"], x["kind"])]
                norms.append(x)
            obs += [dict(o, review=True) for o in d.get("observations", [])]
        old.update(norms=norms, observations=obs, review_readers=sorted(set(readers)), guide="docs/NORM_GUIDE.md")
        f.write_text(json.dumps(old, ensure_ascii=False, indent=1), encoding="utf-8")
        merged.append(lid)
    print(f"merged {len(merged)}, waiting {len(waiting)}")


if __name__ == "__main__":
    main()
