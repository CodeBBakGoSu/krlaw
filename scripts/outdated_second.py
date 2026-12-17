"""Second, independent reading of the old act names (N rows, results/verify/outdated.json).

The 224 rows of results/api_unresolved.json (a citation to an act name that is not a current act) were read once
(results/verify/outdated.json). A second reader reads every row again without opening that file, and the two
readings are compared. Rows where they disagree go to a third reading.

Queue: results/verify/outdated_second/queue.json (python3 scripts/outdated_second.py --queue)
  {id, citing_id, citing_title, citing_art, target_name, art_str, para, snippet}

Reader files: results/verify/outdated_second/<reader>.json
  {"reader": "dot-n1" .. "dot-n6" | "claude-n1" .. "claude-n2", "source": "outdated-second", "verdicts": [...]}
  verdict: {"id", "class", "grade", "note" (Korean, why),
            "citing_quote": verbatim from the citing act (data/api/<citing_id>.json); a quote over several 호
                            may span adjacent fields,
            "target_quote": verbatim from target_source (required unless class is not_an_act / not_yet_in_force),
            "target_source": "<법령ID>" (data/api/ or data/api/names/) or "old_<MST>" (data/api/names/, a past version),
            "successor": current name of the act, when there is one}
  class -> allowed grades (as in the first reading, see "method" in outdated.json):
    renamed_deemed          probable; certain when the cited provision has no counterpart, so the deeming clause
                            cannot reach it
    renamed_no_deeming      certain
    repealed                certain
    typo_or_variant         certain | probable (a wording fault)
    already_amended, not_an_act, not_yet_in_force, intentional_old_version   excluded
  Each queued ID is answered exactly once across reader files.

Third reading: results/verify/outdated_second/third/<reader>.json (same format, reader claude-n1 ..), only for rows
whose second grade differs from the first. Decision (decisions(), used by scripts/build_results.py): the third
verdict where there is one; otherwise the first verdict, now confirmed by a second reading of the same grade.

  python3 scripts/outdated_second.py --queue   # write the queue
  python3 scripts/outdated_second.py           # validate reader files, print coverage and agreement
"""
import argparse
import json
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from second_validate import fields, quoted  # noqa: E402
import re  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
DIR = ROOT / "results" / "verify" / "outdated_second"
QUEUE = DIR / "queue.json"
FIRST = ROOT / "results" / "verify" / "outdated.json"
READERS = {f"dot-n{i}" for i in range(1, 7)} | {"claude-n1", "claude-n2"}
ALLOWED = {
    "renamed_deemed": {"probable", "certain"},
    "renamed_no_deeming": {"certain"},
    "repealed": {"certain"},
    "typo_or_variant": {"certain", "probable"},
    "already_amended": {"excluded"},
    "not_an_act": {"excluded"},
    "not_yet_in_force": {"excluded"},
    "intentional_old_version": {"excluded"},
}
NO_TARGET = {"not_an_act", "not_yet_in_force"}


def verbatim(q, lid):
    """A verbatim quote: every line in one field (second_validate.quoted), or the whole quote across adjacent
    fields of the act JSON (a 호 and the next), whitespace ignored."""
    if quoted(q, lid, 15):
        return True
    x = re.sub(r"\s+", "", q)
    bare = re.compile(r"[①-⑳]|[0-9]+|[0-9]+(의[0-9]+)?\.|[가-하](의[0-9]+)?\.")  # bare 항/호/목 numbers
    fs = [f for f in fields(lid) if not bare.fullmatch(f)]
    return len(x) >= 15 and any(x in "".join(fs[i:i + 8]) for i in range(len(fs)))


def read(p):
    return json.loads(Path(p).read_text(encoding="utf-8"))


def write_queue():
    rows = read(ROOT / "results" / "api_unresolved.json")
    items = [{"id": f"N{i:05d}", "citing_id": u["citing_id"], "citing_title": u["citing_title"],
              "citing_art": u["citing_art"], "target_name": u["target_name"], "art_str": u["art_str"],
              "para": u["para"], "snippet": u["snippet"]} for i, u in enumerate(rows, 1)]
    DIR.mkdir(parents=True, exist_ok=True)
    QUEUE.write_text(json.dumps({"source": "outdated-second", "items": items}, ensure_ascii=False, indent=1) + "\n",
                     encoding="utf-8")
    print(f"wrote {QUEUE.relative_to(ROOT)}: {len(items)} rows")


def check(path, queue):
    errs, d = [], read(path)
    if d.get("reader") != path.stem or d.get("reader") not in READERS or d.get("source") != "outdated-second":
        return [f"reader must be the file name, one of {sorted(READERS)}, and source outdated-second"], {}
    out = {}
    for i, v in enumerate(d.get("verdicts", [])):
        rid = v.get("id")
        q = queue.get(rid)
        if not q:
            errs.append(f"verdicts[{i}] unknown id {rid}")
            continue
        if rid in out:
            errs.append(f"{rid} twice")
        c, g = v.get("class"), v.get("grade")
        if c not in ALLOWED or g not in ALLOWED[c]:
            errs.append(f"{rid} class/grade {c}/{g} not allowed")
        if not (v.get("note") or "").strip():
            errs.append(f"{rid} no note")
        if not verbatim(v.get("citing_quote", ""), q["citing_id"]):
            errs.append(f"{rid} citing_quote not verbatim in {q['citing_id']}")
        if c not in NO_TARGET:
            src = v.get("target_source", "")
            if not src or not verbatim(v.get("target_quote", ""), src):
                errs.append(f"{rid} target_quote not verbatim in target_source {src!r}")
        out[rid] = v
    return errs, out


def decisions():
    """N id -> (verdict, how): the verdict that stands after the second and third readings."""
    first = read(FIRST)["rows"]
    second = {}
    for p in sorted(DIR.glob("*.json")):
        if p.name != QUEUE.name:
            second.update({v["id"]: v for v in read(p)["verdicts"]})
    third = {}
    for p in sorted((DIR / "third").glob("*.json")):
        third.update({v["id"]: (v, p.stem) for v in read(p)["verdicts"]})
    out = {}
    for rid, f in first.items():
        if rid in third:
            v, who = third[rid]
            out[rid] = ({**f, **{k: v[k] for k in ("class", "grade", "note", "citing_quote") if k in v}},
                        f"third reading ({who}); second reading {second[rid]['grade']}")
        elif rid in second and second[rid]["grade"] != f["grade"]:
            raise ValueError(f"{rid}: first and second readings differ and no third reading")
        else:
            out[rid] = (f, "second reading agrees" if rid in second else "first reading only")
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--queue", action="store_true")
    a = ap.parse_args()
    if a.queue:
        write_queue()
        return
    queue = {q["id"]: q for q in read(QUEUE)["items"]}
    answered, bad = {}, False
    for p in sorted((DIR / "third").glob("*.json")):
        errs, got = check(p, queue)
        print(p.relative_to(ROOT), "OK" if not errs else f"{len(errs)} errors", f"(third reading, {len(got)} rows)")
        for e in errs[:30]:
            print("  ", e)
        bad |= bool(errs)
    for p in sorted(DIR.glob("*.json")):
        if p.name == QUEUE.name:
            continue
        errs, got = check(p, queue)
        print(p.relative_to(ROOT), "OK" if not errs else f"{len(errs)} errors")
        for e in errs[:30]:
            print("  ", e)
        for rid in set(got) & set(answered):
            print("  ", f"{rid} answered in two files")
            errs.append(rid)
        answered.update(got)
        bad |= bool(errs)
    print(f"coverage: {len(answered)}/{len(queue)}")
    first = read(FIRST)["rows"]
    same = Counter()
    for rid, v in answered.items():
        f = first[rid]
        same["same grade" if f["grade"] == v["grade"] else "grade differs"] += 1
        same["same class" if f["class"] == v["class"] else "class differs"] += 1
    if answered:
        print("agreement with the first reading:", dict(same))
        print("second grades:", dict(Counter(v["grade"] for v in answered.values())))
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
