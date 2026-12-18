"""Faults in and around decrees (시행령, 시행규칙), from the decree Norm layer (data/norm_decree).

Candidates (python3 scripts/decree_check.py --candidates): results/verify/decree/candidates.json
  observation  O<decree>:<key>:<n>   an observation recorded while classifying the decree (data/norm_decree)
  act_ref      A<decree>:<key>:<art>:<para>   a decree norm cites 법 제art조(제para항) that the parent act does not have,
                                     or that is deleted
  decree_ref   V<rule>:<key>:<art>:<para>     a 시행규칙 norm cites 영 제art조(제para항) that the 시행령 does not have,
                                     or that is deleted
  unfilled     G<act>:<art>          an act article delegates to 대통령령 ("대통령령으로 정하…", found by a pattern: a
                                     candidate only) and no norm of its 시행령 names that article in act_refs
  Sentences of one unit citing the same ref share one candidate; their quotes are listed in "quotes".
  act_ref/decree_ref candidates often come from a mis-encoded act_ref in the Norm layer, not from the decree: if the
  decree text cites a provision that exists, the verdict is excluded with a note saying the Norm entry was wrong.
  act_refs/decree_refs with art < 100 are rejected by scripts/norm_validate.py (제n조 -> n*100).
Scripts only find candidates; each one is read twice before anything is published (AGENTS.md).

Assignment (python3 scripts/decree_check.py --assign): results/verify/decree/assign.json
  every candidate gets a primary and a cross reader among dot-e1 .. dot-e6, never a reader who classified that decree
  ("dot-d<i>" in data/norm_decree is the same subagent as "dot-e<i>"), and the two differ. Run once, after all
  candidates exist; rerunning keeps existing assignments and adds new candidates.

Reader files: results/verify/decree/<reader>.json
  {"reader": "dot-e1" .. "dot-e6" | "claude-e1" .. "claude-e2", "source": "decree-check", "verdicts": [...]}
  verdict: {"id", "grade": certain|probable|excluded, "family", "kind" (scripts/fault_kinds.py; "-" for excluded),
            "act_id": the act or decree that has the fault, "citing_art": provision as printed ("제5조제2항"),
            "evidence_quote": verbatim from act_id (data/api or data/decree; a quote may span lines, one field each),
            "target_act_id", "target_quote": required for a non-excluded reference fault,
            "note": Korean reason, also for exclusions}
  A reader writes a verdict for every ID assigned to them as primary or cross, without opening the other reader's
  file. Certain needs both readers on the same grade, kind, act_id and citing_art; otherwise the primary verdict is
  kept at most probable.

Same-reason check (python3 scripts/decree_check.py --check-queue): results/verify/decree/check_queue.json
  Agreement on grade, kind, act_id and citing_art does not show that the two notes describe the same fault. Every
  corroborated certain goes to a third reader (dot-e1 .. dot-e6, neither primary nor cross, nor the decree's Norm
  reader), who reads both verdicts and the text and answers in results/verify/decree/check/<reader>.json:
  {"reader", "source": "decree-check-reason", "checks": [{"id", "task": "same_reason", "same": true|false,
   "note": Korean reason}]}
  A row stays certain only with same: true; same: false makes it probable.

  python3 scripts/decree_check.py --check-queue  # queue the same-reason check
  python3 scripts/decree_check.py --candidates   # (re)build candidates from data/norm_decree
  python3 scripts/decree_check.py --assign       # assign readers
  python3 scripts/decree_check.py                # validate reader files, coverage, corroboration
"""
import argparse
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from fault_kinds import KINDS  # noqa: E402
from norm_units import units  # noqa: E402
from second_validate import quoted  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
ND = ROOT / "data" / "norm_decree"
INDEX = ROOT / "data" / "decree" / "index.json"
DIR = ROOT / "results" / "verify" / "decree"
CANDS, ASSIGN = DIR / "candidates.json", DIR / "assign.json"
READERS = [f"dot-e{i}" for i in range(1, 7)]
ALL_READERS = set(READERS) | {"claude-e1", "claude-e2"}
GRADES = {"certain", "probable", "excluded"}
DELEGATES = re.compile(r"대통령령으로\s*정하")


def read(p):
    return json.loads(Path(p).read_text(encoding="utf-8"))


def art_str(art, para=0):
    s = f"제{art // 100}조" + (f"의{art % 100}" if art % 100 else "")
    return s + (f"제{para}항" if para else "")


def live_keys(lid):
    """(art, para) pairs of live units, and live articles."""
    keys, arts = set(), set()
    for u in units(lid):
        if not u["deleted"]:
            keys.add((u["art"], u["para"]))
            arts.add(u["art"])
    return keys, arts


def resolves(ref, keys, arts):
    art, para = ref
    return art in arts if para == 0 else (art, para) in keys or ((art, 0) in keys and para == 1)


def parents():
    """decree ID -> (kind, parent act ID); act ID -> its 시행령 ID."""
    up, decree_of = {}, {}
    for aid, lst in read(INDEX).items():
        for kind, _, did in lst:
            up.setdefault(did, (kind, aid))
            if kind == "시행령":
                decree_of.setdefault(aid, did)
    return up, decree_of


def write_candidates():
    up, decree_of = parents()
    out, cache, by_id = [], {}, {}

    def add(c):
        """One candidate per (decree, unit, ref): sentences of one unit citing the same ref share it."""
        if c["id"] in by_id:
            q = by_id[c["id"]].setdefault("quotes", [by_id[c["id"]]["quote"]])
            if c["quote"] not in q:
                q.append(c["quote"])
            return
        by_id[c["id"]] = c
        out.append(c)

    def live(lid):
        if lid not in cache:
            cache[lid] = live_keys(lid)
        return cache[lid]

    done = {p.stem: read(p) for p in sorted(ND.glob("*.json"))}
    cited = defaultdict(set)  # act ID -> articles named in act_refs of its 시행령
    for did, d in done.items():
        kind, aid = up.get(did, ("", ""))
        readers = d.get("reader", "")
        base = {"decree_id": did, "decree_kind": kind, "act_id": aid, "norm_readers": readers}
        per_key = Counter()
        for o in d.get("observations", []):
            per_key[o["key"]] += 1
            out.append({"id": f"O{did}:{o['key']}:{per_key[o['key']]}", "source": "observation", **base,
                        "key": o["key"], "family": o.get("family", ""), "quote": o.get("quote", ""),
                        "note": o.get("note", "")})
        for n in d.get("norms", []):
            for art, para in n.get("act_refs", []):
                if kind == "시행령":
                    cited[aid].add(art)
                if aid and not resolves((art, para), *live(aid)):
                    add({"id": f"A{did}:{n['key']}:{art}:{para}", "source": "act_ref", **base, "key": n["key"],
                         "ref": art_str(art, para), "quote": n.get("quote", "")})
            sid = decree_of.get(aid)
            for art, para in n.get("decree_refs", []):
                if sid and (ND / f"{sid}.json").exists() and not resolves((art, para), *live(sid)):
                    add({"id": f"V{did}:{n['key']}:{art}:{para}", "source": "decree_ref", **base,
                         "decree_of_act": sid, "key": n["key"], "ref": art_str(art, para),
                         "quote": n.get("quote", "")})
    for aid, sid in sorted(decree_of.items()):
        if sid not in done or not (ROOT / "data" / "api" / f"{aid}.json").exists():
            continue
        seen = set()
        for u in units(aid):
            if u["deleted"] or u["art"] in seen or u["art"] in cited[aid] or not DELEGATES.search(u["text"]):
                continue
            seen.add(u["art"])
            out.append({"id": f"G{aid}:{u['art']}", "source": "unfilled", "decree_id": sid, "decree_kind": "시행령",
                        "act_id": aid, "norm_readers": done[sid].get("reader", ""), "key": u["key"],
                        "ref": art_str(u["art"])})
    ids = Counter(c["id"] for c in out)
    dup = [i for i, n in ids.items() if n > 1]
    if dup:
        sys.exit(f"duplicate candidate IDs: {dup[:5]}")
    DIR.mkdir(parents=True, exist_ok=True)
    CANDS.write_text(json.dumps({"source": "decree-check", "items": out}, ensure_ascii=False, indent=1) + "\n",
                     encoding="utf-8")
    print(f"wrote {CANDS.relative_to(ROOT)}: {len(out)} candidates from {len(done)} decrees",
          dict(Counter(c["source"] for c in out)))


def avoid(norm_readers):
    return {f"dot-e{r.strip()[5:]}" for r in str(norm_readers).split(",")
            if r.strip().startswith("dot-d") and r.strip()[5:].isdigit()}


def write_assign():
    items = read(CANDS)["items"]
    old = {a["id"]: a for a in read(ASSIGN)["items"]} if ASSIGN.exists() else {}
    load = Counter(r for a in old.values() for r in (a["reader"], a["cross_reader"]))
    out = []
    for c in items:
        if c["id"] in old:
            out.append(old[c["id"]])
            continue
        ok = [r for r in READERS if r not in avoid(c["norm_readers"])]
        if len(ok) < 2:
            sys.exit(f"{c['id']}: fewer than two readers outside {c['norm_readers']}")
        p, x = sorted(ok, key=lambda r: (load[r], r))[:2]
        load[p] += 1
        load[x] += 1
        out.append({"id": c["id"], "source": c["source"], "reader": p, "cross_reader": x,
                    "avoid": sorted(avoid(c["norm_readers"]))})
    ASSIGN.write_text(json.dumps({"source": "decree-check", "items": out}, ensure_ascii=False, indent=1) + "\n",
                      encoding="utf-8")
    print(f"wrote {ASSIGN.relative_to(ROOT)}: {len(out)} items, load {dict(sorted(load.items()))}")


CHECK_DIR = DIR / "check"
CHECK_QUEUE = DIR / "check_queue.json"


def load_verdicts(assign):
    """reader -> {id: verdict}, and the list of (path, errors)."""
    by_reader, report = {}, []
    for p in sorted(DIR.glob("*.json")):
        if p.name in {CANDS.name, ASSIGN.name, CHECK_QUEUE.name}:
            continue
        errs, got = check_file(p, assign)
        report.append((p, errs))
        by_reader[p.stem] = got
    return by_reader, report


def slots(by_reader, x, rid):
    """Primary and cross verdicts; a claude-e* verdict fills a slot its reader withheld."""
    extra = [by_reader[r][rid] for r in sorted(by_reader) if r.startswith("claude-") and rid in by_reader[r]]
    pv = by_reader.get(x["reader"], {}).get(rid)
    cv = by_reader.get(x["cross_reader"], {}).get(rid)
    if pv is None and extra:
        pv = extra.pop(0)
    if cv is None and extra:
        cv = extra.pop(0)
    return pv, cv


def corroborated(pv, cv):
    return bool(pv and cv) and pv["grade"] == "certain" and all(pv.get(k) == cv.get(k)
                                                                 for k in ("grade", "kind", "act_id", "citing_art"))


def write_check_queue():
    assign = {x["id"]: x for x in read(ASSIGN)["items"]}
    by_reader, report = load_verdicts(assign)
    if any(e for _, e in report):
        sys.exit("reader files have errors; fix them first")
    old = {q["id"]: q for q in read(CHECK_QUEUE)["items"]} if CHECK_QUEUE.exists() else {}
    load = Counter(q["checker"] for q in old.values())
    out = []
    for rid, x in assign.items():
        pv, cv = slots(by_reader, x, rid)
        if not corroborated(pv, cv):
            continue
        if rid in old:
            out.append(old[rid])
            continue
        ok = [r for r in READERS if r not in {x["reader"], x["cross_reader"], *x.get("avoid", [])}]
        if not ok:
            sys.exit(f"{rid}: no third reader")
        c = min(ok, key=lambda r: (load[r], r))
        load[c] += 1
        out.append({"id": rid, "task": "same_reason", "checker": c, "reader": x["reader"],
                    "cross_reader": x["cross_reader"]})
    CHECK_QUEUE.write_text(json.dumps({"source": "decree-check-reason", "items": out}, ensure_ascii=False, indent=1)
                           + "\n", encoding="utf-8")
    print(f"wrote {CHECK_QUEUE.relative_to(ROOT)}: {len(out)} items, load {dict(sorted(load.items()))}")


def load_checks():
    """id -> (check, checker), and errors."""
    queue = {q["id"]: q for q in read(CHECK_QUEUE)["items"]} if CHECK_QUEUE.exists() else {}
    got, errs = {}, []
    for p in sorted(CHECK_DIR.glob("*.json")):
        d = read(p)
        me = d.get("reader")
        if me != p.stem or me not in ALL_READERS or d.get("source") != "decree-check-reason":
            errs.append(f"{p.name}: reader must be the file name, one of {sorted(ALL_READERS)}, "
                        "and source decree-check-reason")
            continue
        for c in d.get("checks", []):
            q = queue.get(c.get("id"))
            if not q:
                errs.append(f"{p.name}: {c.get('id')} not in check_queue")
            elif q["checker"] != me and not me.startswith("claude-"):
                errs.append(f"{p.name}: {c['id']} is assigned to {q['checker']}")
            elif me in {q["reader"], q["cross_reader"]}:
                errs.append(f"{p.name}: {c['id']} {me} wrote one of the two verdicts")
            elif c.get("task") != "same_reason" or not isinstance(c.get("same"), bool) \
                    or not str(c.get("note", "")).strip():
                errs.append(f"{p.name}: {c['id']} needs task same_reason, boolean same and a note")
            elif c["id"] in got and got[c["id"]][1].startswith("claude-") == me.startswith("claude-"):
                errs.append(f"{p.name}: {c['id']} twice")
            elif c["id"] not in got or me.startswith("claude-"):
                got[c["id"]] = (c, me)  # a claude-* check (for an item the checker withheld) wins
    return queue, got, errs


def check_file(path, assign):
    d, errs, got = read(path), [], {}
    if d.get("reader") != path.stem or d.get("reader") not in ALL_READERS or d.get("source") != "decree-check":
        return [f"reader must be the file name, one of {sorted(ALL_READERS)}, and source decree-check"], {}
    me = d["reader"]
    for i, v in enumerate(d.get("verdicts", [])):
        a = assign.get(v.get("id"))
        if not a:
            errs.append(f"verdicts[{i}] unknown id {v.get('id')}")
            continue
        rid = a["id"]
        if me not in (a["reader"], a["cross_reader"]) and not me.startswith("claude-"):
            errs.append(f"{rid} not assigned to {me}")
        if me in a.get("avoid", []):
            errs.append(f"{rid} {me} classified this decree")
        if rid in got:
            errs.append(f"{rid} twice")
        g, fam, kind = v.get("grade"), v.get("family"), v.get("kind")
        if g not in GRADES:
            errs.append(f"{rid} bad grade {g}")
        elif g == "excluded":
            if (fam, kind) != ("-", "-"):
                errs.append(f"{rid} excluded needs family and kind '-'")
        elif kind not in KINDS or KINDS[kind].family != fam:
            errs.append(f"{rid} kind {kind} / family {fam} do not match scripts/fault_kinds.py")
        if not (v.get("note") or "").strip():
            errs.append(f"{rid} no note")
        if not v.get("act_id") or not quoted(v.get("evidence_quote", ""), v["act_id"], 15):
            errs.append(f"{rid} evidence_quote not verbatim in {v.get('act_id')}")
        if g != "excluded" and fam == "reference":
            t = v.get("target_act_id", "")
            if not t or not quoted(v.get("target_quote", ""), t, 10):
                errs.append(f"{rid} reference needs a verbatim target_quote from target_act_id")
        got[rid] = v
    return errs, got


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--candidates", action="store_true")
    ap.add_argument("--assign", action="store_true")
    ap.add_argument("--check-queue", action="store_true")
    a = ap.parse_args()
    if a.check_queue:
        write_check_queue()
        return
    if a.candidates:
        write_candidates()
        return
    if a.assign:
        write_assign()
        return
    assign = {x["id"]: x for x in read(ASSIGN)["items"]}
    by_reader, report = load_verdicts(assign)
    bad = False
    for p, errs in report:
        print(p.relative_to(ROOT), "OK" if not errs else f"{len(errs)} errors")
        for e in errs[:30]:
            print("  ", e)
        bad |= bool(errs)
    queue, checks, cerrs = load_checks()
    for e in cerrs[:30]:
        print("  ", e)
    bad |= bool(cerrs)
    st, grades = Counter(), Counter()
    for rid, x in assign.items():
        pv, cv = slots(by_reader, x, rid)
        st["primary done"] += pv is not None
        st["cross done"] += cv is not None
        if pv and cv:
            final = pv["grade"] if corroborated(pv, cv) or pv["grade"] != "certain" else "probable"
            if final == "certain" and queue:
                c = checks.get(rid)
                final = "certain" if c and c[0]["same"] else "probable" if c else "certain (unchecked)"
            grades[final] += 1
            st["corroborated certain"] += corroborated(pv, cv)
    print(f"coverage: primary {st['primary done']}/{len(assign)}, cross {st['cross done']}/{len(assign)}")
    if queue:
        print(f"same-reason checks: {len(checks)}/{len(queue)}, same false: "
              f"{sum(1 for c, _ in checks.values() if c['same'] is False)}")
    print("both read, final grades:", dict(grades), "| corroborated certain:", st["corroborated certain"])
    sys.exit(1 if bad else 0)

if __name__ == "__main__":
    main()
