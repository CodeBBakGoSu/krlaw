"""Validate second-reading verdict files results/verify/second/<worker>.json against the queue.

Each verdict: {"id", "grade": certain|probable|excluded, "family", "class", "note",
               "evidence_quote": verbatim text (>=30 chars, or a whole shorter unit) from the act's API JSON,
               "target_quote": verbatim text from the target act (required for family reference unless grade excluded),
               "target_act": 법령ID of target_quote if not the same act,
               "norm_fix": optional [{"key", "kind"}] when the Norm label was wrong}
A quote may span lines; every non-empty line must be a whitespace-insensitive substring of one JSON string field.

  python3 scripts/second_validate.py results/verify/second/s01.json [...]   # or no args = all + coverage
"""
import json
import re
import sys
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
API = ROOT / "data" / "api"
GRADES = {"certain", "probable", "excluded"}
FAMILIES = {"reference", "numbering", "wording", "logic", "outdated", "-"}
_cache: dict[str, list[str]] = {}


def strings(v):
    if isinstance(v, str):
        yield v
    elif isinstance(v, dict):
        for x in v.values():
            yield from strings(x)
    elif isinstance(v, list):
        for x in v:
            yield from strings(x)


def nfc(s: str) -> str:
    """NFC folds CJK compatibility ideographs (U+F900-FAFF, e.g. 金 U+F90A) into the unified ones. The texts of
    552 acts use them, and quotes written by a model come back unified, so both sides are compared in NFC."""
    return unicodedata.normalize("NFC", s)


def fields(lid):
    if lid not in _cache:
        p = API / f"{lid}.json"
        if not p.exists():
            p = API / "names" / f"{lid}.json"
        if not p.exists():  # a decree (시행령/시행규칙), cached by scripts/decree.py
            p = API.parent / "decree" / f"{lid}.json"
        _cache[lid] = [re.sub(r"\s+", "", nfc(s)) for s in strings(json.loads(p.read_text(encoding="utf-8")))] if p.exists() else []
    return _cache[lid]


def quoted(q, lid, minlen):
    lines = [re.sub(r"\s+", "", nfc(x)) for x in q.split("\n")]
    lines = [x for x in lines if x]
    fs = fields(lid)
    if not lines or not all(any(x in f for f in fs) for x in lines):
        return False
    total = sum(map(len, lines))
    return total >= minlen or any(f == "".join(lines) or f.endswith("".join(lines)) for f in fs)


def check(path, queue):
    errs = []
    for v in json.loads(Path(path).read_text(encoding="utf-8")).get("verdicts", []):
        it = queue.get(v.get("id"))
        if not it:
            errs.append(f"{v.get('id')}: not in queue")
            continue
        if v.get("grade") not in GRADES:
            errs.append(f"{v['id']}: bad grade")
        if v.get("family") not in FAMILIES:
            errs.append(f"{v['id']}: bad family")
        if not v.get("note"):
            errs.append(f"{v['id']}: missing note")
        if not quoted(v.get("evidence_quote", ""), it["act_id"], 30):
            errs.append(f"{v['id']}: evidence_quote not verbatim in {it['act_id']}")
        if v.get("family") == "reference" and v.get("grade") != "excluded":
            if not quoted(v.get("target_quote", ""), v.get("target_act") or it["act_id"], 8):
                errs.append(f"{v['id']}: target_quote not verbatim in {v.get('target_act') or it['act_id']}")
    return errs


if __name__ == "__main__":
    queue = {i["id"]: i for i in json.loads((ROOT / "results/verify/second_queue.json").read_text())["items"]}
    files = sys.argv[1:] or sorted(str(p) for p in (ROOT / "results/verify/second").glob("*.json"))
    seen, bad = set(), 0
    for f in files:
        e = check(f, queue)
        seen |= {v["id"] for v in json.loads(Path(f).read_text()).get("verdicts", [])}
        print(f, "OK" if not e else f"{len(e)} errors")
        for x in e[:20]:
            print("  ", x)
        bad += bool(e)
    if not sys.argv[1:]:
        print("coverage", len(seen & queue.keys()), "/", len(queue))
    sys.exit(1 if bad else 0)
