"""Assemble the published error table (lean-us-law style).

Every row has
  family : reference | numbering | wording | logic | outdated
  kind   : closed FaultKind code
  source : legacy origin (internal, external, text, norm, norm-reading)
  basis  : proved (Lean kernel theorem) | mechanical (structural check, not proved) | reading (found/confirmed by reading)
  grade  : certain | probable | candidate

Inputs : results/api_findings.json, api_future_check.json, api_unresolved.json, api_text.json, logic_candidates.json,
         verify/final.json (3-reader adjudication of proved findings), verify/outdated.json (224 name rows, read one by one),
         data/norm/*.json observations, verify/second_queue.json and verify/observation_ids.json (observation IDs),
         verify/second/s*.json, verify/second3 (+ check/, via scripts/second3_final.py; later_review.json),
         verify/logic_formal/c-logic*.json and verify/logic_specs/formal_d.json (formalisation of logic faults;
         wins over earlier readings),
         verify/logic_adjudication.json (third reading of disputed logic faults, where not formalised),
         verify/second2/*.json with verify/<source>_reading.json and candidates/<source>.json (A-stage candidates)
Outputs: results/errors.csv, results/errors.json, results/summary.json, results/retracted.json and the published rows
         in KrLaw/FaultKind.lean
"""
import csv
import json
import re
import urllib.parse
from pathlib import Path
from collections import Counter, defaultdict

from fault_kinds import KINDS, kind_for_row, validate_kind
from krlaw import RESULTS, desig_str
from second_validate import fields as act_fields, quoted

VERIFY = RESULTS / "verify"
ROOT = RESULTS.parent
NORM = ROOT / "data" / "norm"
DECREE = ROOT / "data" / "decree"
FAULT_KIND_LEAN = ROOT / "KrLaw" / "FaultKind.lean"
FIELDS = [
    "id", "family", "kind", "basis", "grade", "source", "class", "verdict", "note",
    "citing", "citing_art", "target", "target_art", "target_deleted_on", "fix_scheduled",
    "saving_clause", "quote", "theorem", "citing_url", "target_url", "decree_quote",
]
# A-stage sources: the published ID is the candidate's hash with a per-source prefix (never a position).
# text: E = expired-deadline candidates, F = figure candidates (both read in the text pass).
A_STAGE = {  # source: {candidate prefix: published prefix}
    "text": {"E": "TE", "F": "TF"}, "homok": {"HM": "H"}, "defs": {"DEF-": "D"},
    "ccourt": {"CC-": "C"}, "const": {"CONST-": "Z"}, "numbering": {"M": "M"},
}
# Rows that report the same fault as another row: id -> the row that is kept.
DUPLICATES = {"D9fb2b09286622fb1": "R01462"}  # 지방세특례제한법 제153조 감면한도 정의 충돌 (둘 다 형식화됨)
# Numbering duplicates with a kernel-checked witness (scripts/check_numbering.py --prove).
NUMBERING_LEAN = ROOT / "KrLaw" / "Gen" / "Numbering.lean"


def law_url(title: str, art: str = "") -> str:
    path = "법령/" + title.replace(" ", "") + (f"/{art}" if art else "")
    return "https://www.law.go.kr/" + urllib.parse.quote(path)


def observation_rows():
    """Keep the IDs assigned when the observations were queued for review."""
    queue = json.loads((VERIFY / "second_queue.json").read_text(encoding="utf-8"))["items"]
    queued_ids = {}
    for item in queue:
        if item["id"].startswith("R"):
            key = (item["act_id"], item["key"], item["quote"])
            if key in queued_ids:
                raise ValueError(f"{item['id']}: duplicate queued observation")
            queued_ids[key] = item["id"]
    # Observations outside the queue keep the ID they were first given (verify/observation_ids.json, by second3
    # ID O<act>:<key>:<n>); the quote must still match, so an edited Norm file cannot silently move an ID.
    pinned = {}
    for item in json.loads((VERIFY / "observation_ids.json").read_text(encoding="utf-8")):
        if item["id"] in queued_ids.values() or item["oid"] in pinned:
            raise ValueError(f"{item['id']}: pinned observation ID clashes")
        pinned[item["oid"]] = item
    next_id = max((int(rid[1:]) for rid in [*queued_ids.values(), *(i["id"] for i in pinned.values())]), default=0)
    for p in sorted(NORM.glob("*.json")):
        d = json.loads(p.read_text(encoding="utf-8"))
        count = Counter()
        for o in d.get("observations", []):
            count[o["key"]] += 1
            oid = f"O{p.stem}:{o['key']}:{count[o['key']]}"
            key = (p.stem, o["key"], o["quote"])
            rid = queued_ids.get(key)
            if rid is None and oid in pinned:
                if pinned[oid]["quote"] != o["quote"]:
                    raise ValueError(f"{oid}: quote differs from the pinned {pinned[oid]['id']}")
                rid = pinned[oid]["id"]
            if rid is None:
                next_id += 1
                rid = f"R{next_id:05d}"
            art, para = map(int, o["key"].split(":"))
            citing = d.get("act_name", "")
            yield key, {
                "id": rid, "family": o["family"], "basis": "reading", "grade": "candidate",
                "source": "norm-reading", "class": "observation", "verdict": "", "note": o["note"],
                "citing": citing, "citing_art": desig_str(art) + (f"제{para}항" if para else ""),
                "target": "", "target_art": "", "target_deleted_on": "", "fix_scheduled": "", "saving_clause": "",
                "quote": o["quote"], "theorem": "", "citing_url": law_url(citing, desig_str(art)), "target_url": "",
                "_oid": oid,  # second3 ID
            }


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def act_name(act_id: str) -> str:
    for p in (ROOT / "data" / "api" / f"{act_id}.json", ROOT / "data" / "api" / "names" / f"{act_id}.json"):
        if p.exists():
            return read(p)["법령"]["기본정보"]["법령명_한글"]
    return ""


def first_readings(src):
    """First reading of each A-stage candidate: id -> {grade, class, target (law id, article)}."""
    d = read(VERIFY / f"{src}_reading.json")
    rows = d.get("rows") or d.get("verdicts") or d.get("readings") if isinstance(d, dict) else d
    if isinstance(rows, dict):
        rows = [dict(v, id=k) for k, v in rows.items()]
    out = {r["id"]: {"grade": r["grade"], "class": r.get("check") or r.get("kind") or "", "target": None}
           for r in rows}
    cpath = RESULTS / "candidates" / f"{src}.json"
    if cpath.exists():
        c = read(cpath)
        for cand in (c["candidates"] if isinstance(c, dict) else c):
            o = out.get(cand["id"])
            if o is None:
                continue
            o["class"] = cand.get("kind") or o["class"]
            t = cand.get("target")
            if src == "homok":
                o["target"] = (t["law_id"], t["art"])
            elif src == "defs":
                o["target"] = (t.get("act_id"), t.get("article"))
            elif src == "ccourt":
                o["court"] = f"헌법재판소 {cand['decision_date'][:4]}.{cand['decision_date'][4:6]}.{cand['decision_date'][6:]}. " \
                             f"{cand['case_number']} {cand['outcome']}"
    if src == "const":
        for r in rows:
            out[r["id"]]["target"] = (r["target"]["law_id"], r["target"]["art"])
    return out


def numbering_theorems():
    text = NUMBERING_LEAN.read_text(encoding="utf-8") if NUMBERING_LEAN.exists() else ""
    return {m: f"KrLaw.Gen.Numbering.f_{m}" for m in re.findall(r"^theorem f_(\w+)\s*:", text, re.M)}


def decree_ok(q: str) -> bool:
    """Each line of a decree quote is a whitespace-insensitive substring of a string field of a cached decree."""
    lines = [re.sub(r"\s+", "", x) for x in q.split("\n") if x.strip()]
    files = sorted(DECREE.glob("*.json"))
    return bool(lines) and all(any(any(x in f for f in act_fields_from(p)) for p in files) for x in lines)


_decree_cache = {}


def act_fields_from(path):
    if path not in _decree_cache:
        from second_validate import strings
        _decree_cache[path] = [re.sub(r"\s+", "", s) for s in strings(read(path))]
    return _decree_cache[path]


def a_stage_rows():
    """New rows from the A-stage candidates: first reading probable + second reading (verify/second2)."""
    theorems = numbering_theorems()
    rows, retracted = [], []
    for path in sorted((VERIFY / "second2").glob("*.json")):
        d = read(path)
        src, reader = d["source"], d["reader"]
        first = first_readings(src)
        for v in d["verdicts"]:
            cid = v["id"]
            cprefix = next((c for c in A_STAGE[src] if cid.startswith(c)), None)
            if cprefix is None:
                raise ValueError(f"{cid}: unexpected prefix for {src}")
            rid = A_STAGE[src][cprefix] + cid[len(cprefix):]
            f = first[cid]
            if f["grade"] != "probable":
                raise ValueError(f"{cid}: first reading is {f['grade']}, expected probable")
            citing = act_name(v["act_id"])
            trail = f"A-stage {src} {cid}: 1차 probable, 2차 {v['grade']} ({reader})"
            if v["grade"] == "excluded":
                retracted.append({
                    "id": rid, "candidate": cid, "former_grade": f["grade"], "former_family": "", "former_kind": "",
                    "published_before": False, "excluded_by": f"results/verify/second2/{path.name} ({reader})",
                    "reason": v["note"], "citing": citing, "citing_art": v["citing_art"],
                    "quote": v["evidence_quote"],
                })
                continue
            if not quoted(v["evidence_quote"], v["act_id"], 1):
                raise ValueError(f"{rid}: evidence_quote is not verbatim in {v['act_id']}")
            if v.get("decree_quote") and not decree_ok(v["decree_quote"]):
                raise ValueError(f"{rid}: decree_quote is not verbatim in data/decree")
            grade = {"certain": "certain", "probable": "probable"}[v["grade"]]
            basis, theorem = "reading", ""
            if v["kind"] == "duplicateDesignation" and cid in theorems:
                basis, theorem = "mechanical", theorems[cid]
            target = target_art = ""
            if v.get("target_act_id"):
                target = act_name(v["target_act_id"])
                t = f.get("target")
                if t and t[0] == v["target_act_id"] and t[1]:
                    target_art = desig_str(t[1])
            if f.get("court"):
                target = f["court"]
            art = re.match(r"제\d+조(?:의\d+)?", v["citing_art"])
            rows.append({
                "id": rid, "family": v["family"], "kind": v["kind"], "basis": basis, "grade": grade,
                "source": f"a-{src}", "class": f["class"], "verdict": trail, "note": v["note"],
                "citing": citing, "citing_art": v["citing_art"], "target": target, "target_art": target_art,
                "target_deleted_on": "", "fix_scheduled": "",
                "saving_clause": v.get("target_quote", "") if v["kind"] == "staleSaved" else "",
                "quote": v["evidence_quote"], "theorem": theorem,
                "citing_url": law_url(citing, art.group() if art else ""),
                "target_url": law_url(target, target_art) if v.get("target_act_id") and target else "",
                "decree_quote": v.get("decree_quote", ""),
            })
    return rows, retracted


def render_lean(rows):
    """Write the ID, family, and kind of each JSON row into the Lean certificate."""
    template = FAULT_KIND_LEAN.read_text(encoding="utf-8")
    head, start, block = template.partition("-- BEGIN GENERATED PUBLISHED FAULTS\n")
    _, end, tail = block.partition("-- END GENERATED PUBLISHED FAULTS\n")
    if not start or not end:
        raise ValueError(f"generated block missing in {FAULT_KIND_LEAN}")
    triples = ",\n".join(
        f"  ⟨{json.dumps(r['id'])}, .{r['family']}, .{r['kind']}⟩" for r in rows
    )
    return head + start + f"def publishedFaults : List PublishedFault := [\n{triples}\n]\n" + end + tail


def main():
    findings = json.loads((RESULTS / "api_findings.json").read_text())
    future = json.loads((RESULTS / "api_future_check.json").read_text())
    final = json.loads((VERIFY / "final.json").read_text())["rows"]
    second, second_hist = {}, defaultdict(list)
    for p in sorted((VERIFY / "second").glob("s[0-9][0-9].json")):
        d = json.loads(p.read_text(encoding="utf-8"))
        for v in d["verdicts"]:
            second[v["id"]] = v
            second_hist[v["id"]].append((p.name, d.get("reader", ""), v))
    rows = []
    for f in findings:
        o = final[f["id"]]
        fut = future.get(f["id"], {})
        rows.append({
            "id": f["id"], "family": o["family"] if o["grade"] != "excluded" else "-", "basis": "proved",
            "grade": o["grade"],
            "source": f["kind"], "class": f["verdict"], "verdict": o["class"], "note": o.get("note", ""),
            "citing": f["citing_title"], "citing_art": f["citing_art"],
            "target": f["target_name"], "target_art": f["art_str"] + (f"제{f['para']}항" if f["para"] else ""),
            "target_deleted_on": f["deleted_on"],
            "fix_scheduled": (fut.get("citing_future") or fut.get("target_future") or "")
            if fut.get("status", "").startswith("fixed") else "",
            "saving_clause": o.get("deeming_quote", ""),
            "quote": f["snippet"].strip(), "theorem": f"KrLaw.Findings.f_{f['id']}",
            "citing_url": law_url(f["citing_title"], f["citing_art"]),
            "target_url": law_url(f["target_name"], f["art_str"]),
        })
    # Old act names, every row read one by one (verify/outdated.json).
    # Second and third readings (verify/outdated_second, scripts/outdated_second.py) settle the grade.
    od = json.loads((VERIFY / "outdated.json").read_text())
    from outdated_second import decisions as n_decisions
    n_final = n_decisions()
    for i, u in enumerate(json.loads((RESULTS / "api_unresolved.json").read_text()), 1):
        rid = f"N{i:05d}"
        v, _ = n_final[rid]
        nm = od["names"].get(v["name"], {})
        fam = "wording" if v["class"] == "typo_or_variant" else "outdated"
        rows.append({
            "id": rid, "family": fam if v["grade"] != "excluded" else "-", "basis": "mechanical",
            "grade": v["grade"], "source": "external", "class": "staleActName", "verdict": v["class"],
            "note": v["note"], "citing": u["citing_title"], "citing_art": u["citing_art"],
            "target": u["target_name"], "target_art": u["art_str"], "target_deleted_on": "", "fix_scheduled": "",
            "saving_clause": nm.get("deeming_clause", "") if v["class"] == "renamed_deemed" else "",
            "quote": v.get("citing_quote", u["snippet"]).strip(), "theorem": "",
            "citing_url": law_url(u["citing_title"], u["citing_art"]), "target_url": "",
        })
    for i, t in enumerate(json.loads((RESULTS / "api_text.json").read_text()), 1):
        rows.append({
            "id": f"T{i:05d}", "family": "", "basis": "mechanical", "grade": "candidate",
            "source": "text", "class": t["class"], "verdict": "", "note": "",
            "citing": t["act"], "citing_art": t["art"], "target": "", "target_art": "",
            "target_deleted_on": "", "fix_scheduled": "", "saving_clause": "",
            "quote": " ".join(t.get("words", [])) or t.get("snippet", ""), "theorem": "",
            "citing_url": law_url(t["act"], t["art"]), "target_url": "",
        })
    # Logic candidates start with the Lean check and receive their reviewed verdict below.
    from norm_units import units
    ucache = {}
    # Current logic findings, plus earlier ones that the guide-based Norm review no longer flags but whose
    # second reading confirmed a real (non-logic) problem: they stay published, without a Lean theorem.
    logic = json.loads((RESULTS / "logic_candidates.json").read_text())
    current = {c["id"] for c in logic}
    v1 = RESULTS / "verify" / "logic_candidates_v1.json"
    if v1.exists():
        kept = {rid for rid, v in second.items() if v["grade"] != "excluded"}
        logic += [dict(c, retired=True) for c in json.loads(v1.read_text()) if c["id"] in kept and c["id"] not in current]
    for c in logic:
        act_id = c["act_id"]
        if act_id not in ucache:
            ucache[act_id] = {u["key"]: u for u in units(act_id)}
        us = ucache[act_id]
        sa, sp = map(int, c["source"].split(":"))
        ta, tp = map(int, c["target"].split(":"))
        rows.append({
            "id": c["id"], "family": "logic", "basis": "reading" if c.get("retired") else "proved", "grade": "candidate",
            "source": "norm", "class": c["check"], "verdict": c["verdict"], "note": "",
            "citing": c["act_name"], "citing_art": desig_str(sa) + (f"제{sp}항" if sp else ""),
            "target": c["act_name"], "target_art": desig_str(ta) + (f"제{tp}항" if tp else ""),
            "target_deleted_on": "", "fix_scheduled": "", "saving_clause": "",
            "quote": us.get(c["source"], {}).get("text", "")[:300], "theorem": "" if c.get("retired") else f"KrLaw.LogicFindings.f_{c['id']}",
            "citing_url": law_url(c["act_name"], desig_str(sa)), "target_url": law_url(c["act_name"], desig_str(ta)),
        })
    observations = {}
    for key, row in observation_rows():
        rid = row["id"]
        if rid in observations:
            raise ValueError(f"{rid}: duplicate observation ID")
        observations[rid] = key
        rows.append(row)
    # Second, independent reading of every L/R candidate (results/verify/second/s*.json).
    for r in rows:
        v = second.get(r["id"])
        if not v:
            continue
        r["grade"] = v["grade"]
        r["family"] = v["family"] if v["grade"] != "excluded" else "-"
        r["verdict"] = v["class"]
        r["note"] = v["note"]
        if r["basis"] == "reading":
            r["quote"] = v["evidence_quote"]
        if v["class"] == "stale_saved":
            r["saving_clause"] = v.get("target_quote", "")
        if v.get("decree_quote"):
            r["decree_quote"] = v["decree_quote"]
    retracted = []
    # second3 rereadings and their checks (scripts/second3_final.py): logic candidates and new observations take
    # the second3 verdict; observations graded before change only through a dispute check.
    from second3_final import decisions as second3_decisions
    s3 = second3_decisions()
    # Rows that went on to a later stage (formalisation in verify/logic_formal, the logic third reading in
    # verify/logic_adjudication.json) are settled there, after a fuller reading; second3 does not reopen them.
    later = {r["id"] for p in sorted((VERIFY / "logic_formal").glob("c-logic*.json")) for r in read(p)}
    later |= {a["id"] for a in read(VERIFY / "logic_adjudication.json")}
    for r in rows:
        d = s3.get(r.get("_oid") or r["id"])
        if not d or r["id"] in later:
            continue
        if d["grade"] == "excluded":
            if d["was"] and d["was"] != "excluded":
                retracted.append({
                    "id": r["id"], "candidate": r.get("_oid", ""), "former_grade": d["was"],
                    "former_family": r["family"], "former_kind": "", "published_before": True,
                    "excluded_by": d["by"], "reason": d["note"], "citing": r["citing"],
                    "citing_art": r["citing_art"], "quote": d["evidence_quote"],
                })
            r.update(grade="excluded", family="-", verdict="second3:excluded")
            continue
        r.update(grade=d["grade"], family=d["family"], kind=d["kind"], note=d["note"],
                 verdict=f"second3: {d['by']}")
        if r["basis"] == "reading":
            r["quote"] = d["evidence_quote"]
        if d.get("target_act_id"):
            r["target"] = act_name(d["target_act_id"])
        if d["kind"] == "staleSaved":
            r["saving_clause"] = d.get("target_quote", "")
        if d.get("decree_quote"):
            r["decree_quote"] = d["decree_quote"]
    # A later second reading that excluded a row an earlier reading had kept (e.g. R01050 after reading the decree).
    by_id = {r["id"]: r for r in rows}
    for rid, hist in second_hist.items():
        name, reader, v = hist[-1]
        kept = [h for h in hist[:-1] if h[2]["grade"] != "excluded"]
        if v["grade"] == "excluded" and kept and rid in by_id:
            prev = kept[-1][2]
            retracted.append({
                "id": rid, "candidate": "", "former_grade": prev["grade"], "former_family": prev["family"],
                "former_kind": "", "published_before": True,
                "excluded_by": f"results/verify/second/{name} ({reader})", "reason": v["note"],
                "citing": by_id[rid]["citing"], "citing_art": by_id[rid]["citing_art"],
                "quote": v.get("evidence_quote", by_id[rid]["quote"]),
            })
    # Fix the kind from the earlier readings before the logic readings below overwrite the verdict.
    for r in rows:
        r.setdefault("decree_quote", "")
        if r["grade"] != "excluded" and "kind" not in r:
            r["kind"] = kind_for_row(r, observation=observations.get(r["id"]))
            r["family"] = KINDS[r["kind"]].family

    def retract(r, by, reason):
        retracted.append({
            "id": r["id"], "candidate": "", "former_grade": r["grade"], "former_family": r["family"],
            "former_kind": r["kind"], "published_before": True, "excluded_by": by, "reason": reason,
            "citing": r["citing"], "citing_art": r["citing_art"], "quote": r["quote"],
        })
        r["grade"], r["family"] = "excluded", "-"

    # Formalisation of logic faults (verify/logic_formal): the formal result wins over earlier readings.
    # The definition-stage (D) faults are formalised in verify/logic_specs/formal_d.json; their rows come from
    # the A-stage below, so they are applied after those rows exist.
    formal = {}
    for p in [*sorted((VERIFY / "logic_formal").glob("c-logic*.json")), VERIFY / "logic_specs" / "formal_d.json"]:
        for f in read(p):
            if f["id"] in formal:
                raise ValueError(f"{f['id']}: formalised twice")
            formal[f["id"]] = (str(p.relative_to(ROOT)), f)

    def apply_formal(rid, path, f):
        r = by_id[rid]
        name = Path(path).name
        if r["grade"] == "excluded":
            raise ValueError(f"{rid}: formalised but not published")
        by = path
        if f["status"] == "proved":
            module = f["lean_module"] or f"KrLaw.Sound.Faults.F{rid}"
            if module != f"KrLaw.Sound.Faults.F{rid}":
                raise ValueError(f"{rid}: unexpected module {module}")
            r.update(grade="certain", basis="proved", theorem=f"{module}.unsound", note=f["note"],
                     verdict=f"formal:proved/{f['grade'] or '-'} ({name})")
        elif f["status"] == "does_not_hold":
            retract(r, by, f["note"])
            r["verdict"] = f"formal:does_not_hold ({name})"
        elif f["status"] == "vague":
            r.update(grade="candidate" if r["grade"] == "candidate" else "probable", basis="reading", theorem="",
                     note=f["note"], verdict=f"formal:vague ({name})")
        else:
            raise ValueError(f"{rid}: unknown formal status {f['status']!r}")
        if f.get("decree_quote") and r["grade"] != "excluded":
            r["decree_quote"] = f["decree_quote"]

    for rid, (path, f) in formal.items():
        if rid in by_id:
            apply_formal(rid, path, f)
    # Third reading of disputed logic faults (verify/logic_adjudication.json), where not formalised.
    for a in read(VERIFY / "logic_adjudication.json"):
        rid = a["id"]
        if rid in formal:
            continue
        r = by_id[rid]
        if r["grade"] == "excluded":
            raise ValueError(f"{rid}: adjudicated but not published")
        by = "results/verify/logic_adjudication.json"
        if a["final"] == "not_a_fault":
            retract(r, by, a["note"])
            r["verdict"] = "adjudication:not_a_fault"
            continue
        if a["final"] not in {"logic", "other_family"} or KINDS[a["kind"]].family != a["family"]:
            raise ValueError(f"{rid}: bad adjudication {a['final']}/{a['family']}/{a['kind']}")
        if a["grade"] == "excluded":
            retract(r, by, a["note"])
            continue
        r.update(grade=a["grade"], family=a["family"], kind=a["kind"], note=a["note"], quote=a["quote"],
                 verdict=f"adjudication:{a['final']}", decree_quote=a.get("decree_quote", r["decree_quote"]))
    # Rows kept by formalisation or adjudication after a blind second3 check excluded them, read again with all
    # verdicts side by side (verify/second3/later_review.json). Only "keep" is recorded; the note is replaced.
    for v in read(VERIFY / "second3" / "later_review.json")["reviews"]:
        r = by_id[v["id"]]
        if v["decision"] != "keep" or r["grade"] != v["grade"]:
            raise ValueError(f"{v['id']}: later review {v['decision']}/{v['grade']} vs published {r['grade']}")
        for q in v["quotes"]:
            if not quoted(q["quote"], q["act_id"], 10):
                raise ValueError(f"{v['id']}: later review quote not in {q['act_id']}")
        r["note"] = v["note"]
        r["verdict"] += " + second3 later review (verify/second3/later_review.json)"
    # A-stage candidates read twice (verify/second2).
    new_rows, a_retracted = a_stage_rows()
    clash = {r["id"] for r in new_rows} & set(by_id)
    if clash:
        raise ValueError(f"A-stage IDs collide with existing rows: {sorted(clash)}")
    rows += new_rows
    retracted += a_retracted
    by_id.update((r["id"], r) for r in new_rows)
    for rid, (path, f) in formal.items():
        if rid.startswith("D"):
            if rid not in by_id:
                raise ValueError(f"{rid}: formalised but no published row")
            apply_formal(rid, path, f)
    # The same fault published twice: keep the row published first, retract the other.
    for rid, keep in DUPLICATES.items():
        r, k = by_id[rid], by_id[keep]
        if r["grade"] != "excluded" and k["grade"] != "excluded":
            retract(r, f"duplicate of {keep}",
                    f"{k['citing']} {k['citing_art']}의 {keep}와 같은 결함이어서 먼저 게시한 {keep} 행으로 합친다.")
    published = []
    for r in rows:
        if r["grade"] == "excluded":
            continue
        r["family"] = KINDS[r["kind"]].family
        validate_kind(r)
        if r["basis"] == "proved" and not r["theorem"]:
            raise ValueError(f"{r['id']}: proved without a theorem")
        published.append({field: r[field] for field in FIELDS})
    for r in published:
        # Readers recorded decree quotes as text, {act, quote} or a list of them; publish the verbatim quotes only.
        dq = r["decree_quote"]
        items = dq if isinstance(dq, list) else [dq]
        r["decree_quote"] = "\n".join(i["quote"] if isinstance(i, dict) else i for i in items if i)
        if r["decree_quote"] and not decree_ok(r["decree_quote"]):
            raise ValueError(f"{r['id']}: decree_quote is not verbatim in data/decree")
    pub_ids = [r["id"] for r in published]
    if len(pub_ids) != len(set(pub_ids)):
        raise ValueError("duplicate published IDs")
    if set(pub_ids) & {r["id"] for r in retracted}:
        raise ValueError("a retracted ID is still published")
    retracted.sort(key=lambda r: r["id"])
    (RESULTS / "retracted.json").write_text(json.dumps(retracted, ensure_ascii=False, indent=1), encoding="utf-8")
    lean = render_lean(published)
    (RESULTS / "errors.json").write_text(json.dumps(published, ensure_ascii=False, indent=1), encoding="utf-8")
    with open(RESULTS / "errors.csv", "w", newline="", encoding="utf-8-sig") as fh:
        w = csv.DictWriter(fh, fieldnames=FIELDS)
        w.writeheader()
        w.writerows(published)
    kind_counts = Counter(r["kind"] for r in published)
    grade_counts = Counter((r["kind"], r["grade"]) for r in published)
    summary = {
        "by_family": dict(Counter(r["family"] for r in published)),
        "by_kind": {k: kind_counts[k] for k in KINDS},
        "kind_x_grade": {f"{k}/{g}": grade_counts[k, g]
                         for k in KINDS for g in ("certain", "probable", "candidate")},
        "by_basis": dict(Counter(r["basis"] for r in published)),
        "by_grade": dict(Counter(r["grade"] for r in published)),
        "family_x_basis": {f"{r[0]}/{r[1]}": c for r, c in Counter((r["family"], r["basis"]) for r in published).items()},
        "proved_by_grade": dict(Counter(r["grade"] for r in published if r["basis"] == "proved")),
        "proved_by_class": dict(Counter(r["class"] for r in published if r["basis"] == "proved")),
        "fix_scheduled": sum(1 for r in published if r["fix_scheduled"]),
        "proved_by_verdict": dict(Counter(r["verdict"] for r in rows if r["basis"] == "proved")),
        "names_by_verdict": dict(Counter(r["verdict"] for r in rows if r["class"] == "staleActName")),
        "excluded": len([r for r in rows if r["grade"] == "excluded"]),
        "family_x_grade": {f"{f}/{g}": c for (f, g), c in sorted(Counter((r["family"], r["grade"]) for r in published).items())},
        "a_stage_published": dict(Counter(r["source"] for r in published if r["source"].startswith("a-"))),
        "a_stage_by_grade": {f"{s}/{g}": c for (s, g), c in sorted(
            Counter((r["source"], r["grade"]) for r in published if r["source"].startswith("a-")).items())},
        "retracted": len(retracted),
        "retracted_by_reading": dict(Counter(r["excluded_by"].split(" (")[0] for r in retracted)),
        "retracted_published_before": sum(r["published_before"] for r in retracted),
    }
    (RESULTS / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=1), encoding="utf-8")
    if lean != FAULT_KIND_LEAN.read_text(encoding="utf-8"):
        FAULT_KIND_LEAN.write_text(lean, encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
