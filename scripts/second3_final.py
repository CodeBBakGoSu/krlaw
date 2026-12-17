"""Final decisions for the second3 rereadings, and the checks that settle them.

second3 (results/verify/second3/<reader>.json, scripts/second3_validate.py) reread 417 logic candidates and
all 4,172 Norm observations. Two things stay open after it:

  same_reason  A certain row is corroborated when the primary and cross readers agree on grade, kind and provision.
               The validator cannot tell whether their two notes describe the same fault. A checker compares the
               two recorded reasons (and the text) and answers same: true / false.
               Queue: corroborated certain rows that no earlier second reading graded.
  dispute      1,651 observations were already graded in results/verify/second/s*.json. Where that grade and the
               second3 grade differ, a third reader, independent of every earlier reader, reads the text and writes
               a full verdict.

Checks: results/verify/second3/check/<reader>.json
  {"reader": "dot-g1" .. "dot-g6" | "claude-g1" .. "claude-g2", "source": "second3-check", "checks": [...]}
  same_reason: {"id", "task": "same_reason", "same": true|false, "note": Korean reason}
  dispute:     {"id", "task": "dispute", plus a full second3 verdict: grade, family, kind, act_id, citing_art,
                evidence_quote, target_act_id/target_quote (non-excluded reference), decree_quote, norm_fix, note}
  Each queued ID is answered once. A checker never answers an ID it read before (see "avoid" in the queue).

Decision (used by scripts/build_results.py):
  logic or new observation  second3 primary verdict; certain stays certain only after same_reason true,
                            otherwise it is published as probable.
  old observation           earlier verdict (s*.json) unless a dispute check gives the new verdict.

  python3 scripts/second3_final.py --queue     # write results/verify/second3/check_queue.json
  python3 scripts/second3_final.py             # validate check files, print coverage and final counts
"""
import argparse
import json
import sys
from collections import Counter
from pathlib import Path

import second3_validate as s3

ROOT = s3.ROOT
DIR = s3.DIR
CHECK = DIR / "check"
QUEUE = DIR / "check_queue.json"
CHECKERS = {f"dot-g{i}" for i in range(1, 7)} | {"claude-g1", "claude-g2"}
ORDER = {"excluded": 0, "probable": 1, "certain": 2}


def read(p):
    return json.loads(Path(p).read_text(encoding="utf-8"))


def second3_rows():
    """id -> (assignment, primary verdict, cross verdict)."""
    assign = {a["id"]: a for a in read(DIR / "assign.json")["items"]}
    by_reader = {}
    for p in sorted(DIR.glob("*.json")):
        d = read(p)
        if "verdicts" in d:
            by_reader[d["reader"]] = {v["id"]: v for v in d["verdicts"]}
    return {i: (a, by_reader.get(a["reader"], {}).get(i), by_reader.get(a["cross_reader"], {}).get(i))
            for i, a in assign.items()}


def earlier_readings():
    """observation O-id -> (R id, earlier verdict, earlier file/reader) for observations graded in second/s*.json."""
    queued = {}
    for item in read(s3.DIR.parent / "second_queue.json")["items"]:
        if item["id"].startswith("R"):
            queued[item["act_id"], item["key"], item["quote"]] = item["id"]
    graded = {}
    for p in sorted((s3.DIR.parent / "second").glob("s[0-9][0-9].json")):
        d = read(p)
        for v in d["verdicts"]:
            graded[v["id"]] = (v, f"{p.name} ({d['reader']})" if d.get("reader") else p.name)
    out = {}
    for p in sorted((ROOT / "data" / "norm").glob("*.json")):
        if not s3.law_id(p.stem):
            continue
        count = Counter()
        for o in read(p).get("observations", []):
            count[o["key"]] += 1
            rid = queued.get((p.stem, o["key"], o["quote"]))
            if rid and rid in graded:
                out[f"O{p.stem}:{o['key']}:{count[o['key']]}"] = (rid, *graded[rid])
    return out


def build_queue():
    rows, old = second3_rows(), earlier_readings()
    items = []
    for i, (a, pri, cross) in rows.items():
        if pri is None:
            continue
        avoid = sorted({*a["first_readers"], a["reader"], a["cross_reader"]})
        if i in old:
            rid, v, by = old[i]
            if v["grade"] != pri["grade"]:
                items.append({"id": i, "task": "dispute", "source": a["source"], "act_id": a["act_id"],
                              "key": a["key"], "earlier_id": rid, "earlier": f"results/verify/second/{by}",
                              "earlier_grade": v["grade"], "second3_grade": pri["grade"], "avoid": avoid})
        elif pri["grade"] == "certain" and s3.same_finding(pri, cross):
            items.append({"id": i, "task": "same_reason", "source": a["source"], "act_id": a["act_id"],
                          "key": a["key"], "primary": a["reader"], "cross": a["cross_reader"], "avoid": avoid})
    return items


def verdict_errors(v, lid):
    """The per-verdict rules of second3_validate.check, for a dispute verdict."""
    errors, i = [], v.get("id")
    grade, family, kind = v.get("grade"), v.get("family"), v.get("kind")
    if grade not in s3.GRADES:
        errors.append(f"{i}: bad grade")
    elif grade == "excluded":
        if family != "-" or kind != "-":
            errors.append(f"{i}: excluded requires family and kind '-'")
    elif kind not in s3.KINDS or s3.KINDS[kind].family != family:
        errors.append(f"{i}: invalid kind/family pairing")
    if not s3.nonblank(v.get("note")) or not s3.nonblank(v.get("citing_art")) or v.get("act_id") != lid:
        errors.append(f"{i}: missing note/citing_art or act_id differs from assignment")
    if not s3.act_quote(v.get("evidence_quote"), lid, 20):
        errors.append(f"{i}: evidence_quote not verbatim (or too short) in {lid}")
    if grade != "excluded" and family == "reference":
        if not s3.act_quote(v.get("target_quote"), v.get("target_act_id"), 10):
            errors.append(f"{i}: reference needs verbatim target_quote from target_act_id")
    elif "target_quote" in v and not s3.act_quote(v["target_quote"], v.get("target_act_id"), 10):
        errors.append(f"{i}: supplied target_quote not verbatim in target_act_id")
    if "decree_quote" in v:
        ds = tuple(s3.DECREES / f"{did}.json" for _, _, did in s3.decree_index().get(lid, []))
        if not s3.literal_quote(v["decree_quote"], ds):
            errors.append(f"{i}: decree_quote not verbatim in bundled decree or rule")
    fixes = v.get("norm_fix", [])
    if not isinstance(fixes, list) or any(
        not isinstance(f, dict) or f.get("key") not in s3.norm_keys(lid) or f.get("kind") not in s3.NORM_KINDS
        for f in fixes
    ):
        errors.append(f"{i}: invalid norm_fix")
    return errors


def load_checks(queue):
    """Validate every check file; return (id -> (check, reader, file name), errors)."""
    q = {it["id"]: it for it in queue}
    done, errors = {}, []
    for p in sorted(CHECK.glob("*.json")) if CHECK.is_dir() else []:
        d = read(p)
        reader = d.get("reader")
        if reader not in CHECKERS or p.stem != reader or d.get("source") != "second3-check":
            errors.append(f"{p.name}: expected <reader>.json with a checker name and source second3-check")
            continue
        for c in d.get("checks", []):
            i = c.get("id")
            it = q.get(i)
            if not it or c.get("task") != it["task"]:
                errors.append(f"{p.name}: {i}: not queued for task {c.get('task')}")
                continue
            if i in done:
                errors.append(f"{p.name}: {i}: answered twice")
                continue
            if reader in it["avoid"]:
                errors.append(f"{p.name}: {i}: {reader} read this item before")
                continue
            if it["task"] == "same_reason":
                if not isinstance(c.get("same"), bool) or not s3.nonblank(c.get("note")):
                    errors.append(f"{p.name}: {i}: same_reason needs boolean same and a note")
                    continue
            else:
                e = verdict_errors(c, it["act_id"])
                if e:
                    errors += [f"{p.name}: {x}" for x in e]
                    continue
            done[i] = (c, reader, p.name)
    return done, errors


def decisions():
    """id -> final verdict (dict with grade, family, kind, note, evidence_quote, ... and 'by', 'was')
    for every second3 item whose published state comes from second3 or its checks.
    Old observations without a dispute check are left out: their earlier verdict stands."""
    rows, old = second3_rows(), earlier_readings()
    queue = read(QUEUE)["items"] if QUEUE.exists() else build_queue()
    checks, errors = load_checks(queue)
    if errors:
        raise ValueError("second3 checks invalid: " + "; ".join(errors[:5]))
    out = {}
    for i, (a, pri, cross) in rows.items():
        if pri is None:
            raise ValueError(f"{i}: second3 primary verdict missing")
        c = checks.get(i)
        if i in old:
            if c and c[0]["task"] == "dispute":
                out[i] = dict(c[0], by=f"results/verify/second3/check/{c[2]} ({c[1]})", was=old[i][1]["grade"],
                              earlier_id=old[i][0])
            continue
        v = dict(pri, by=f"results/verify/second3/{a['reader']}.json ({a['reader']})", was="")
        if v["grade"] == "certain":
            if c and c[0].get("same") is True:
                v["by"] += f"; same reason checked by {c[1]}"
            else:
                v["grade"] = "probable"
                v["by"] += "; certain pending same-reason check" if not c else f"; reasons differ ({c[1]})"
        out[i] = v
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--queue", action="store_true", help="write check_queue.json")
    a = ap.parse_args()
    if a.queue:
        items = build_queue()
        QUEUE.write_text(json.dumps({"items": items}, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        print(QUEUE, Counter(it["task"] for it in items))
        return 0
    queue = read(QUEUE)["items"]
    if queue != build_queue():
        print("check_queue.json is stale: rerun --queue")
        return 1
    checks, errors = load_checks(queue)
    for e in errors[:30]:
        print(" ", e)
    need = Counter(it["task"] for it in queue)
    have = Counter(c[0]["task"] for c in checks.values())
    print("coverage:", {t: f"{have[t]}/{n}" for t, n in need.items()})
    print("same_reason false:", sum(1 for c in checks.values() if c[0].get("same") is False))
    if not errors:
        print("final grades:", dict(Counter(v["grade"] for v in decisions().values())))
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
