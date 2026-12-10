"""For every finding, check whether a scheduled (not yet in force) version fixes it.

Writes results/api_future_check.json: id -> {citing_future, target_future, status}
  status: fixedByCitingAmendment | fixedByTargetAmendment | stillBroken | noFutureVersion
"""
import json
from collections import Counter
from pathlib import Path

from krlaw import RESULTS, check, extract_internal_refs, extract_refs, norm_name
from law_api import API, load_act

FUT = API / "future"


def latest(law_id):
    fs = sorted(FUT.glob(f"{law_id}_*.json"))
    if not fs:
        return None, None
    try:
        return load_act(fs[-1]), fs[-1].stem.split("_")[1]
    except Exception as e:
        print("cannot parse", fs[-1].name, e)
        return None, None


def main():
    findings = json.loads((RESULTS / "api_findings.json").read_text())
    out, cnt = {}, Counter()
    for f in findings:
        cit, cdate = latest(f["citing_id"])
        tgt, tdate = latest(f["target_id"]) if f["target_id"] else (None, None)
        status = "noFutureVersion" if cit is None and tgt is None else "stillBroken"
        if cit is not None:
            refs = extract_internal_refs(cit) if f["kind"] == "internal" else extract_refs(cit, f["citing_id"])
            same = [r for r in refs if r.art == f["art"] and r.para == f["para"]
                    and (f["kind"] == "internal" or norm_name(r.target_name) == norm_name(f["target_name"]))]
            if not same:
                status = "fixedByCitingAmendment"
        if status == "stillBroken" and tgt is not None:
            if check(tgt, f["art"], f["para"]) == "ok":
                status = "fixedByTargetAmendment"
        out[f["id"]] = {"status": status, "citing_future": cdate, "target_future": tdate}
        cnt[status] += 1
    (RESULTS / "api_future_check.json").write_text(json.dumps(out, ensure_ascii=False, indent=1))
    print(dict(cnt))
    for f in findings:
        s = out[f["id"]]
        if s["status"].startswith("fixed"):
            print(f["id"], s["status"], s["citing_future"] or s["target_future"], f["citing_title"][:20], f["citing_art"], "→", f["target_name"][:20], f["art_str"], f["para"] or "")


if __name__ == "__main__":
    main()
