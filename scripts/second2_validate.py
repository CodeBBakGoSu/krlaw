"""Validate second readings of the A-stage candidates: results/verify/second2/<reader>.json.

File: {"reader": "...", "source": "text|homok|defs|ccourt|const|numbering", "verdicts": [...]}
Verdict: {"id": id from results/verify/second2/assign/by_source.json[source],
          "grade": "certain" | "probable" | "excluded",
          "family", "kind": a FaultKind from scripts/fault_kinds.py whose family matches (both "-" when excluded),
          "act_id": 법령ID of the provision the fault sits in,
          "citing_art": "제n조제m항…" as printed,
          "evidence_quote": verbatim from data/api/<act_id>.json (>= 20 chars after removing spaces, or a whole short
                            field; may span fields: one piece per line),
          "target_act_id", "target_quote": required for family reference unless excluded (verbatim from the target),
          "note": Korean, why}
A second reading is blind: write your verdict before you open the first reading (results/verify/<source>_reading.json).

  python3 scripts/second2_validate.py                 # all files + coverage
  python3 scripts/second2_validate.py results/verify/second2/s2-text.json
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from fault_kinds import KINDS  # noqa: E402
from second_validate import quoted  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
DIR = ROOT / "results" / "verify" / "second2"
ASSIGN = json.loads((DIR / "assign" / "by_source.json").read_text(encoding="utf-8"))
GRADES = {"certain", "probable", "excluded"}


def check(path):
    d = json.loads(Path(path).read_text(encoding="utf-8"))
    src = d.get("source")
    errs, seen = [], set()
    if src not in ASSIGN:
        return [f"unknown source {src!r}"], seen
    want = set(ASSIGN[src])
    for v in d.get("verdicts", []):
        i = v.get("id")
        tag = f"{i}:"
        if i not in want:
            errs.append(f"{tag} not assigned to {src}")
        if i in seen:
            errs.append(f"{tag} duplicate")
        seen.add(i)
        g = v.get("grade")
        if g not in GRADES:
            errs.append(f"{tag} bad grade {g}")
        if g == "excluded":
            continue
        k = v.get("kind")
        if k not in KINDS or KINDS[k].family != v.get("family"):
            errs.append(f"{tag} kind {k!r} not in family {v.get('family')!r}")
        if not v.get("note"):
            errs.append(f"{tag} missing note")
        lid = v.get("act_id", "")
        if not (ROOT / "data" / "api" / f"{lid}.json").exists() or not quoted(v.get("evidence_quote", ""), lid, 20):
            errs.append(f"{tag} evidence_quote not verbatim in {lid}")
        if v.get("family") == "reference":
            t = v.get("target_act_id", "")
            if not t or not quoted(v.get("target_quote", ""), t, 10):
                errs.append(f"{tag} reference needs a verbatim target_quote from target_act_id")
    return errs, seen


if __name__ == "__main__":
    files = sys.argv[1:] or sorted(str(p) for p in DIR.glob("*.json"))
    bad, covered = 0, {s: set() for s in ASSIGN}
    for f in files:
        e, seen = check(f)
        src = json.loads(Path(f).read_text(encoding="utf-8")).get("source")
        covered.get(src, set()).update(seen)
        print(f, "OK" if not e else f"{len(e)} errors")
        for x in e[:20]:
            print("  ", x)
        bad += bool(e)
    if not sys.argv[1:]:
        for s, ids in ASSIGN.items():
            print("coverage", s, len(covered[s] & set(ids)), "/", len(ids))
    sys.exit(1 if bad else 0)
