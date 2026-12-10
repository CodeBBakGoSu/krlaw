"""Validate data/norm/<법령ID>.json against the shared contract. Exit 1 on any error.

Contract:
{"act_id": "011357", "act_name": "...", "reader": "<worker name>",
 "norms": [{"key": "2900:1", "art": 2900, "para": 1, "kind": "duty", "subject": "개인정보처리자",
            "quote": "<verbatim substring of the unit text, >=15 chars>",
            "targets": [[7500, 2]],   # for penalty / reference-bearing norms: (art, para) sanctioned/used, para 0 = whole article
            "note": "<optional Korean note>"}],
 "observations": [{"key": "...", "family": "logic|reference|wording|numbering|outdated", "note": "...", "quote": "..."}]}
Every live unit (scripts/norm_units.py) needs >= 1 norm. Part files data/norm/parts/<id>_<lo>_<hi>.json
cover units[lo:hi] (index order of norm_units.py) and are merged by scripts/norm_merge.py. Deleted units need none.
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from norm_units import norm_ws, units  # noqa: E402

KINDS = {"duty", "prohibition", "permission", "power", "definition", "penalty", "procedure", "other"}
NORM = Path(__file__).resolve().parent.parent / "data" / "norm"


def validate(lid: str, path: Path | None = None, lo: int = 0, hi: int = 10**9) -> list[str]:
    """Validate a whole act file, or a part file covering units[lo:hi] (data/norm/parts/<id>_<lo>_<hi>.json)."""
    errs = []
    doc = json.loads((path or NORM / f"{lid}.json").read_text(encoding="utf-8"))
    us = {u["key"]: u for u in units(lid)[lo:hi]}
    seen = set()
    for i, n in enumerate(doc.get("norms", [])):
        k = n.get("key")
        if k not in us:
            errs.append(f"norm[{i}] unknown key {k}")
            continue
        u = us[k]
        if n.get("kind") not in KINDS:
            errs.append(f"norm[{i}] {k} bad kind {n.get('kind')}")
        q = norm_ws(n.get("quote", ""))
        hay = u["text"] + " " + u.get("lead", "")
        # >=15 chars, or the whole unit when the unit itself is shorter ("② 협회는 법인으로 한다.").
        if q not in hay or (len(q) < 15 and q.lstrip("①②③④⑤⑥⑦⑧⑨⑩ ") != u["text"].lstrip("①②③④⑤⑥⑦⑧⑨⑩ ")):
            errs.append(f"norm[{i}] {k} quote not verbatim / too short: {q[:40]!r}")
        for t in n.get("targets", []):
            if not (isinstance(t, list) and len(t) == 2 and all(isinstance(x, int) for x in t)):
                errs.append(f"norm[{i}] {k} bad target {t}")
        seen.add(k)
    for k, u in us.items():
        if not u["deleted"] and k not in seen:
            errs.append(f"unit {k} has no norm")
    for i, o in enumerate(doc.get("observations", [])):
        u = us.get(o.get("key"))
        if not u or norm_ws(o.get("quote", "")) not in u["text"] + " " + u.get("lead", ""):
            errs.append(f"observation[{i}] bad key or quote")
    return errs


if __name__ == "__main__":
    bad = 0
    for arg in sys.argv[1:]:
        if arg.endswith(".json"):  # part file: <id>_<lo>_<hi>.json
            lid, lo, hi = Path(arg).stem.split("_")
            e = validate(lid, Path(arg), int(lo), int(hi))
        else:
            e = validate(arg)
        print(arg, "OK" if not e else f"{len(e)} errors")
        for x in e[:30]:
            print("  ", x)
        bad += bool(e)
    sys.exit(1 if bad else 0)
