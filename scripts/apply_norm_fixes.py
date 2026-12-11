"""SUPERSEDED by the guide-based review (docs/NORM_GUIDE.md, scripts/norm_review_merge.py); kept for the record.

Apply Norm label corrections from the second reading (results/verify/second/s*.json, field norm_fix).

A fix {"key", "kind"} says the unit at key carries a norm of that kind. Applied conservatively:
- already present: nothing;
- duty/prohibition/permission/power: relabel the unit's first non-rule norm (other/procedure/definition),
  else add a norm with the unit's first quote;
- other: relabel the unit's penalty norms (e.g. tax recapture mislabelled as penalty);
- penalty: relabel the unit's first 'other' norm, else add one.
Every changed norm gets "fixed_by": "<second-reading id>". Idempotent.
"""
import json
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
NORM = ROOT / "data" / "norm"
RULE = {"duty", "prohibition", "permission", "power"}
NONRULE = {"other", "procedure", "definition"}


def main():
    queue = {i["id"]: i for i in json.loads((ROOT / "results/verify/second_queue.json").read_text())["items"]}
    fixes = []
    for p in sorted((ROOT / "results/verify/second").glob("s[0-9][0-9].json")):
        for v in json.loads(p.read_text())["verdicts"]:
            for f in v.get("norm_fix") or []:
                fixes.append((v["id"], queue[v["id"]]["act_id"], f["key"], f["kind"]))
    docs, stats = {}, Counter()
    for vid, lid, key, kind in fixes:
        d = docs.setdefault(lid, json.loads((NORM / f"{lid}.json").read_text(encoding="utf-8")))
        at = [n for n in d["norms"] if n["key"] == key]
        if not at:
            stats["no_unit"] += 1
            continue
        if any(n["kind"] == kind for n in at):
            stats["present"] += 1
            continue
        if kind in RULE:
            cand = [n for n in at if n["kind"] in NONRULE]
        elif kind == "other":
            cand = [n for n in at if n["kind"] == "penalty"] or at[:1]
        else:
            cand = [n for n in at if n["kind"] == "other"]
        if cand:
            targets = cand if kind == "other" else cand[:1]
            for n in targets:
                n["kind"], n["fixed_by"] = kind, vid
            stats["relabelled"] += len(targets)
        else:
            new = {k: at[0][k] for k in ("key", "art", "para", "subject", "quote")}
            new.update(kind=kind, fixed_by=vid)
            d["norms"].insert(d["norms"].index(at[-1]) + 1, new)
            stats["added"] += 1
    for lid, d in docs.items():
        (NORM / f"{lid}.json").write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
    print(len(fixes), "fixes over", len(docs), "acts:", dict(stats))


if __name__ == "__main__":
    main()
