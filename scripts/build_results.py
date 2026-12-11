"""Assemble the published error table (lean-us-law style).

Every row has
  family : reference | numbering | wording | logic | outdated
  basis  : proved (Lean kernel theorem) | mechanical (structural check, not proved) | reading (found/confirmed by reading)
  grade  : certain | probable | candidate (not yet read) | excluded (kept only in verify file)

Inputs : results/api_findings.json, api_future_check.json, api_unresolved.json, api_text.json,
         verify/final.json (3-reader adjudication of proved findings), verify/outdated.json (224 name rows, read one by one),
         data/norm/*.json observations (found by reading while encoding norms; single reader),
         verify/sample.json (random-sample double reading)
Outputs: results/errors.csv, results/errors.json, results/summary.json
"""
import csv
import json
import urllib.parse
from collections import Counter

from krlaw import RESULTS, desig_str

VERIFY = RESULTS / "verify"
NORM = RESULTS.parent / "data" / "norm"
PUBLISH = {"broken", "stale_saved", "stale_inert"}


def law_url(title: str, art: str = "") -> str:
    path = "법령/" + title.replace(" ", "") + (f"/{art}" if art else "")
    return "https://www.law.go.kr/" + urllib.parse.quote(path)


def main():
    findings = json.loads((RESULTS / "api_findings.json").read_text())
    future = json.loads((RESULTS / "api_future_check.json").read_text())
    final = json.loads((VERIFY / "final.json").read_text())["rows"]
    rows = []
    for f in findings:
        o = final[f["id"]]
        fut = future.get(f["id"], {})
        rows.append({
            "id": f["id"], "family": o["family"] if o["class"] in PUBLISH else "-", "basis": "proved",
            "grade": o["grade"] if o["class"] in PUBLISH else "excluded",
            "kind": f["kind"], "class": f["verdict"], "verdict": o["class"], "note": o.get("note", ""),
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
            "grade": v["grade"], "kind": "external", "class": "staleActName", "verdict": v["class"],
            "note": v["note"], "citing": u["citing_title"], "citing_art": u["citing_art"],
            "target": u["target_name"], "target_art": u["art_str"], "target_deleted_on": "", "fix_scheduled": "",
            "saving_clause": nm.get("deeming_clause", "") if v["class"] == "renamed_deemed" else "",
            "quote": v.get("citing_quote", u["snippet"]).strip(), "theorem": "",
            "citing_url": law_url(u["citing_title"], u["citing_art"]), "target_url": "",
        })
    for i, t in enumerate(json.loads((RESULTS / "api_text.json").read_text()), 1):
        fam, cls = {"repeatedWord": ("wording", "repeatedWord"), "invalidDate": ("wording", "invalidDate"),
                    "duplicateArticle": ("numbering", "duplicateArticle")}[t["class"]]
        rows.append({
            "id": f"T{i:05d}", "family": fam, "basis": "mechanical", "grade": "candidate",
            "kind": "text", "class": cls, "verdict": "", "note": "",
            "citing": t["act"], "citing_art": t["art"], "target": "", "target_art": "",
            "target_deleted_on": "", "fix_scheduled": "", "saving_clause": "",
            "quote": " ".join(t.get("words", [])) or t.get("snippet", ""), "theorem": "",
            "citing_url": law_url(t["act"], t["art"]), "target_url": "",
        })
    # Logic family: Lean-proved checks over the Norm layer (KrLaw/LogicFindings.lean); not yet read.
    from norm_units import units
    ucache = {}
    # Current logic findings, plus earlier ones that the guide-based Norm review no longer flags but whose
    # second reading confirmed a real (non-logic) problem: they stay published, without a Lean theorem.
    logic = json.loads((RESULTS / "logic_candidates.json").read_text())
    current = {c["id"] for c in logic}
    v1 = RESULTS / "verify" / "logic_candidates_v1.json"
    if v1.exists():
        kept = {v["id"] for p in sorted((VERIFY / "second").glob("s[0-9][0-9].json"))
                for v in json.loads(p.read_text(encoding="utf-8"))["verdicts"] if v["grade"] != "excluded"}
        logic += [dict(c, retired=True) for c in json.loads(v1.read_text()) if c["id"] in kept and c["id"] not in current]
    for c in logic:
        us = ucache.setdefault(c["act_id"], {u["key"]: u for u in units(c["act_id"])})
        sa, sp = map(int, c["source"].split(":"))
        ta, tp = map(int, c["target"].split(":"))
        rows.append({
            "id": c["id"], "family": "logic", "basis": "proved", "grade": "candidate",
            "kind": "norm", "class": c["check"], "verdict": c["verdict"], "note": "",
            "citing": c["act_name"], "citing_art": desig_str(sa) + (f"제{sp}항" if sp else ""),
            "target": c["act_name"], "target_art": desig_str(ta) + (f"제{tp}항" if tp else ""),
            "target_deleted_on": "", "fix_scheduled": "", "saving_clause": "",
            "quote": us.get(c["source"], {}).get("text", "")[:300], "theorem": "" if c.get("retired") else f"KrLaw.LogicFindings.f_{c['id']}",
            "citing_url": law_url(c["act_name"], desig_str(sa)), "target_url": law_url(c["act_name"], desig_str(ta)),
        })
    # Found by reading while encoding the Norm layer (single reader; candidate until a second read).
    # Ids are stable: an observation keeps the id the frozen second-reading queue gave it (matched on act, unit
    # key and quote); observations added later get new ids after the highest one. Never number by position.
    queue_ids = {}
    for it in json.loads((VERIFY / "second_queue.json").read_text(encoding="utf-8"))["items"]:
        if it["id"].startswith("R"):
            queue_ids.setdefault((it["act_id"], it["key"], it["quote"]), it["id"])
    nxt = max((int(x[1:]) for x in queue_ids.values()), default=0)
    used = set()
    for p in sorted(NORM.glob("*.json")):
        d = json.loads(p.read_text(encoding="utf-8"))
        for o in d.get("observations", []):
            rid = queue_ids.get((p.stem, o["key"], o["quote"]))
            if rid is None or rid in used:
                nxt += 1
                rid = f"R{nxt:05d}"
            used.add(rid)
            art = int(o["key"].split(":")[0])
            para = int(o["key"].split(":")[1])
            rows.append({
                "id": rid, "family": o["family"], "basis": "reading", "grade": "candidate",
                "kind": "norm-reading", "class": "observation", "verdict": "", "note": o["note"],
                "citing": d.get("act_name", ""), "citing_art": desig_str(art) + (f"제{para}항" if para else ""),
                "target": "", "target_art": "", "target_deleted_on": "", "fix_scheduled": "", "saving_clause": "",
                "quote": o["quote"], "theorem": "",
                "citing_url": law_url(d.get("act_name", ""), desig_str(art)), "target_url": "",
            })
    # Second, independent reading of every L/R candidate (results/verify/second/s*.json).
    second = {}
    for p in sorted((VERIFY / "second").glob("s[0-9][0-9].json")):
        for v in json.loads(p.read_text(encoding="utf-8"))["verdicts"]:
            second[v["id"]] = v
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
    published = [r for r in rows if r["grade"] != "excluded"]
    (RESULTS / "errors.json").write_text(json.dumps(published, ensure_ascii=False, indent=1), encoding="utf-8")
    with open(RESULTS / "errors.csv", "w", newline="", encoding="utf-8-sig") as fh:
        w = csv.DictWriter(fh, fieldnames=list(published[0].keys()))
        w.writeheader()
        w.writerows(published)
    summary = {
        "by_family": dict(Counter(r["family"] for r in published)),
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
    print(json.dumps(summary, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
