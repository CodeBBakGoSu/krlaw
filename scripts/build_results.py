"""Assemble the published error table (lean-us-law style).

Every row has
  family : reference | numbering | wording | logic | outdated
  kind   : closed FaultKind code
  source : legacy origin (internal, external, text, norm, norm-reading)
  basis  : proved (Lean kernel theorem) | mechanical (structural check, not proved) | reading (found/confirmed by reading)
  grade  : certain | probable | candidate

Inputs : results/api_findings.json, api_future_check.json, api_unresolved.json, api_text.json, logic_candidates.json,
         verify/final.json (3-reader adjudication of proved findings), verify/outdated.json (224 name rows, read one by one),
         data/norm/*.json observations, verify/second_queue.json, verify/second/s*.json
Outputs: results/errors.csv, results/errors.json, results/summary.json and the published rows in KrLaw/FaultKind.lean
"""
import csv
import json
import urllib.parse
from collections import Counter

from fault_kinds import KINDS, kind_for_row, validate_kind
from krlaw import RESULTS, desig_str

VERIFY = RESULTS / "verify"
NORM = RESULTS.parent / "data" / "norm"
FAULT_KIND_LEAN = RESULTS.parent / "KrLaw" / "FaultKind.lean"
FIELDS = [
    "id", "family", "kind", "basis", "grade", "source", "class", "verdict", "note",
    "citing", "citing_art", "target", "target_art", "target_deleted_on", "fix_scheduled",
    "saving_clause", "quote", "theorem", "citing_url", "target_url",
]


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
    next_id = max((int(rid[1:]) for rid in queued_ids.values()), default=0)
    for p in sorted(NORM.glob("*.json")):
        d = json.loads(p.read_text(encoding="utf-8"))
        for o in d.get("observations", []):
            key = (p.stem, o["key"], o["quote"])
            rid = queued_ids.get(key)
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
            }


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
    second = {}
    for p in sorted((VERIFY / "second").glob("s[0-9][0-9].json")):
        for v in json.loads(p.read_text(encoding="utf-8"))["verdicts"]:
            second[v["id"]] = v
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
    od = json.loads((VERIFY / "outdated.json").read_text())
    for i, u in enumerate(json.loads((RESULTS / "api_unresolved.json").read_text()), 1):
        rid = f"N{i:05d}"
        v = od["rows"][rid]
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
            "id": c["id"], "family": "logic", "basis": "proved", "grade": "candidate",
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
    published = []
    for r in rows:
        if r["grade"] == "excluded":
            continue
        r["kind"] = kind_for_row(r, observation=observations.get(r["id"]))
        r["family"] = KINDS[r["kind"]].family
        validate_kind(r)
        published.append({field: r[field] for field in FIELDS})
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
    }
    (RESULTS / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=1), encoding="utf-8")
    if lean != FAULT_KIND_LEAN.read_text(encoding="utf-8"):
        FAULT_KIND_LEAN.write_text(lean, encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
