"""Validate independent Norm rereadings: results/verify/second3/<reader>.json.

File: {"reader": "dot-f1" … "dot-f6" or "claude-c1"/"claude-c2", "source": "second3", "verdicts": [...]}
Verdict: {"id": id in assign.json, "grade": "certain" | "probable" | "excluded",
          "family", "kind": matching FaultKind (both "-" for excluded),
          "act_id": law ID from the assignment, "citing_art": provision as printed,
          "evidence_quote": verbatim from that act (one raw JSON field piece per line),
          "target_act_id", "target_quote": required for non-excluded reference findings,
          "decree_quote": verbatim from the assigned act's bundled decrees when decisive,
          "norm_fix": optional [{"key", "kind"}] for faulty Norm labels,
          "note": Korean reason for the decision, including exclusions}
"assign.json" contains no original verdict or quotation. The assigned primary reader's
row is canonical; the cross reader's same-ID row provides evidence, not a second finding.
Cross readers record their own judgment against the source without opening the primary
reader's draft. Before accepting a certain result, the integrator compares those two
independently recorded reasons to ensure that they establish the same fault.
The validator checks distinct assigned readers and agreement on grade, kind, source
provision and (if applicable) target act. It cannot decide whether two reasons agree.
Do not use corroboration to publish forbidden operational detail; report such items as
blocked outside these result files instead of giving them an invented verdict.

  python3 scripts/second3_validate.py                   # all files, complete coverage
  python3 scripts/second3_validate.py --partial         # batch checks + pending counts
  python3 scripts/second3_validate.py --source logic    # logic-only completion gate
  python3 scripts/second3_validate.py --assign-only      # check the manifest
  python3 scripts/second3_validate.py results/verify/second3/dot-f1.json
"""
import argparse
import json
import sys
from collections import Counter
from functools import lru_cache
from pathlib import Path

from fault_kinds import FAMILY_TITLES, KINDS
from second_validate import quoted, strings

ROOT = Path(__file__).resolve().parent.parent
DIR = ROOT / "results" / "verify" / "second3"
API = ROOT / "data" / "api"
DECREES = ROOT / "data" / "decree"
READERS = {f"dot-f{i}" for i in range(1, 7)} | {"claude-c1", "claude-c2"}  # claude-c*: the 24 dot withheld
GRADES = {"certain", "probable", "excluded"}
NORM_KINDS = {"duty", "prohibition", "permission", "power", "definition", "penalty", "procedure", "other"}
FAMILY_ALIASES = {"ref": "reference", "typo": "wording"}


def read(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def nonblank(value):
    return isinstance(value, str) and bool(value.strip())


def law_id(value):
    return isinstance(value, str) and len(value) == 6 and value.isascii() and value.isdecimal()


def provision_key(value):
    if not isinstance(value, str):
        return False
    fields = value.split(":")
    return len(fields) == 2 and all(x.isascii() and x.isdecimal() for x in fields)


def authors(doc):
    return sorted({x.strip() for x in doc.get("reader", "").split(",") if x.strip()})


def census():
    """Recompute queue identity/ordering from tracked data, not from reader files."""
    judged = {
        v["id"]
        for p in sorted((DIR.parent / "second").glob("*.json"))
        for v in read(p).get("verdicts", [])
        if v.get("grade") in GRADES
    }
    norm = {
        p.stem: read(p) for p in sorted((ROOT / "data" / "norm").glob("*.json"))
        if law_id(p.stem)
    }
    logic = []
    for c in sorted(read(ROOT / "results" / "logic_candidates.json"), key=lambda c: c["id"]):
        if c["id"] not in judged:
            lid = c["act_id"]
            logic.append((
                {"id": c["id"], "source": "logic", "act_id": lid, "key": c["source"],
                 "check": c["check"], "target": c["target"]}, authors(norm[lid]), False
            ))
    observed = []
    for lid, doc in norm.items():
        count = Counter()
        for o in doc.get("observations", []):
            key = o["key"]
            assert provision_key(key), f"{lid}: invalid observation key"
            count[key] += 1
            family = FAMILY_ALIASES.get(o["family"], o["family"])
            assert family in FAMILY_TITLES, f"{lid}:{key}: unknown observation family"
            row = {"id": f"O{lid}:{key}:{count[key]}", "source": "observation",
                   "act_id": lid, "key": key, "family": family}
            observed.append((row, authors(doc), True))
    observed.sort(key=lambda item: (item[0]["family"], item[0]["act_id"],
                                    *map(int, item[0]["key"].split(":")),
                                    int(item[0]["id"].rsplit(":", 1)[-1])))
    return logic + observed


def validate_assignment(manifest, expected):
    errors, assign = [], {}
    exp_ids = [row["id"] for row, _, _ in expected]
    expected_by_id = {row["id"]: (row, owner, human) for row, owner, human in expected}
    if len(expected_by_id) != len(expected):
        raise ValueError("duplicate candidate ID in source data")
    items = manifest.get("items", [])
    if [row.get("id") for row in items] != exp_ids:
        errors.append("assign.json does not match the pinned queue IDs and order")
    for row in items:
        i = row.get("id")
        if i in assign or i not in expected_by_id:
            errors.append(f"{i}: duplicate or unknown assignment")
            continue
        assign[i] = row
        original, possible, human = expected_by_id[i]
        if any(row.get(k) != v for k, v in original.items()):
            errors.append(f"{i}: manifest locator differs from source")
        pri, cross = row.get("reader"), row.get("cross_reader")
        distinct = {pri, cross}
        first_names = {name.casefold().replace("_", "-") for name in possible}
        if len(distinct) != 2 or not distinct <= READERS or distinct.intersection(first_names):
            errors.append(f"{i}: primary, cross and first readers must be independent")
        first = row.get("first_readers")
        status = row.get("provenance")
        if not human:
            ok = first == possible and status == "generated"
        elif status == "act":
            ok = first == possible and len(possible) == 1
        elif status == "part":
            ok = isinstance(first, list) and len(first) == 1 and first[0] in possible and len(possible) > 1
        else:
            ok = status == "unknown" and first == possible and len(possible) != 1
        if not ok:
            errors.append(f"{i}: first-reader provenance does not match source metadata")
    return errors, assign


@lru_cache(maxsize=256)
def literal_fields(path):
    return tuple(strings(read(path))) if path.is_file() else ()


def literal_quote(q, paths):
    if not nonblank(q):
        return False
    lines = [line.strip() for line in q.splitlines() if line.strip()]
    return bool(lines) and all(
        any(line in body for path in paths for body in literal_fields(path))
        for line in lines
    )


def act_quote(q, lid, minlen):
    if not law_id(lid) or not nonblank(q):
        return False
    return quoted(q, lid, minlen) and literal_quote(q, (API / f"{lid}.json", API / "names" / f"{lid}.json"))


@lru_cache(maxsize=1)
def decree_index():
    return read(DECREES / "index.json")


@lru_cache(maxsize=64)
def norm_keys(lid):
    return {n["key"] for n in read(ROOT / "data" / "norm" / f"{lid}.json")["norms"]}


def check(path, assign):
    d = read(path)
    reader = d.get("reader")
    errors, seen = [], {}
    if reader not in READERS or Path(path).stem != reader or d.get("source") != "second3":
        return ["expected filename <reader>.json, assigned reader and source second3"], reader, seen
    for v in d.get("verdicts", []):
        i = v.get("id")
        task = assign.get(i)
        if not task or reader not in {task["reader"], task["cross_reader"]}:
            errors.append(f"{i}: not assigned to {reader}")
            continue
        if i in seen:
            errors.append(f"{i}: duplicate verdict")
            continue
        seen[i] = v
        grade, family, kind = v.get("grade"), v.get("family"), v.get("kind")
        if grade not in GRADES:
            errors.append(f"{i}: bad grade")
        elif grade == "excluded":
            if family != "-" or kind != "-":
                errors.append(f"{i}: excluded requires family and kind '-'")
        elif kind not in KINDS or KINDS[kind].family != family:
            errors.append(f"{i}: invalid kind/family pairing")
        if not nonblank(v.get("note")):
            errors.append(f"{i}: missing note")
        if not nonblank(v.get("citing_art")) or v.get("act_id") != task["act_id"]:
            errors.append(f"{i}: missing printed provision or act_id differs from assignment")
        lid = task["act_id"]
        if not act_quote(v.get("evidence_quote"), lid, 20):
            errors.append(f"{i}: evidence_quote not verbatim (or too short) in {lid}")
        if grade != "excluded" and family == "reference":
            t = v.get("target_act_id")
            if not act_quote(v.get("target_quote"), t, 10):
                errors.append(f"{i}: reference needs verbatim target_quote from target_act_id")
        elif "target_quote" in v and not act_quote(v["target_quote"], v.get("target_act_id"), 10):
            errors.append(f"{i}: supplied target_quote not verbatim in target_act_id")
        if "decree_quote" in v:
            ds = tuple(DECREES / f"{did}.json" for _, _, did in decree_index().get(lid, []))
            if not literal_quote(v["decree_quote"], ds):
                errors.append(f"{i}: decree_quote not verbatim in bundled decree or rule")
        fixes = v.get("norm_fix", [])
        if not isinstance(fixes, list) or any(
            not isinstance(f, dict) or not provision_key(f.get("key"))
            or f["key"] not in norm_keys(lid) or f.get("kind") not in NORM_KINDS
            for f in fixes
        ):
            errors.append(f"{i}: invalid norm_fix")
    return errors, reader, seen


def same_finding(primary, cross):
    fields = ("grade", "family", "kind", "act_id", "citing_art", "target_act_id")
    return cross is not None and all(primary.get(f) == cross.get(f) for f in fields)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--assign-only", action="store_true")
    p.add_argument("--partial", action="store_true", help="allow unfilled assignments and pending cross reads")
    p.add_argument("--source", choices=("logic", "observation"))
    p.add_argument("files", nargs="*")
    a = p.parse_args()
    errors, assign = validate_assignment(read(DIR / "assign.json"), census())
    counts = Counter(row["source"] for row in assign.values())
    print(f"assigned {len(assign)}: logic {counts['logic']}, observations {counts['observation']}")
    bad = bool(errors)
    for err in errors[:20]:
        print(" ", err)
    if bad or a.assign_only:
        return 1 if bad else 0

    verdicts = {}
    files = a.files or sorted(p for p in DIR.glob("*.json") if p.name not in {"assign.json", "check_queue.json", "later_review.json"})
    for f in files:
        e, reader, seen = check(f, assign)
        if reader in verdicts:
            e.append(f"duplicate file for {reader}")
        verdicts[reader] = seen
        bad |= bool(e)
        print(f, "OK" if not e else f"{len(e)} errors")
        for err in e[:20]:
            print(" ", err)

    for source, total in sorted(counts.items()):
        if a.source and source != a.source:
            continue
        coverage, grade_counts, pending = 0, Counter(), []
        for i, item in assign.items():
            if item["source"] != source:
                continue
            primary = verdicts.get(item["reader"], {}).get(i)
            if not primary:
                continue
            coverage += 1
            grade = primary.get("grade")
            if grade == "certain":
                cross = verdicts.get(item["cross_reader"], {}).get(i)
                if not same_finding(primary, cross):
                    pending.append(i)
                    continue
            grade_counts[grade] += 1
        print(f"coverage {source}: {coverage}/{total}; every corroborated certain needs same-fault human check; "
              f"certain={grade_counts['certain']} probable={grade_counts['probable']} excluded={grade_counts['excluded']} "
              f"pending_cross={len(pending)}")
        if not a.partial and not a.files and (coverage != total or pending):
            bad = True
            if pending:
                print(" uncorroborated:", ", ".join(pending[:20]))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
