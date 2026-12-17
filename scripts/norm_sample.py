"""Second reading of a random sample of Norm units, to measure how far the 4th layer (data/norm) can be trusted.

Every unit of data/norm was classified once (with one review pass). A second reader classifies a fixed random
sample of units again, blind to data/norm, following docs/NORM_GUIDE.md; this script compares the two.

Sample: results/verify/norm_sample/sample.json (python3 scripts/norm_sample.py --sample; seed and size fixed below)
  {"seed", "size", "units": [{"act_id", "act_name", "key", "art_str", "para"}]}

Reader files: results/verify/norm_sample/<reader>.json
  {"reader": "dot-s1" .. "dot-s6" | "claude-s1" .. "claude-s2", "source": "norm-sample", "guide": "docs/NORM_GUIDE.md",
   "units": [{"act_id", "key", "norms": [{"kind", "rule", "subject", "quote", "targets", "note"?}]}]}
  Norms follow the data/norm contract (scripts/norm_validate.py, strict): rule is a guide code whose kind matches,
  quote is verbatim from the unit (>= 15 chars or the whole unit), penalty norms have targets [[art, para], ...].
  One norm per independent normative sentence (main text and 단서 apart). Each sampled unit is answered once.

Comparison (printed, and written to report.json when coverage is complete):
  unit level   the set of kinds (and of rule codes) in the unit is the same in both readings
  norm level   reader norms are paired with data/norm norms of the same unit by quote overlap; on the pairs:
               kind agreement, Cohen's kappa over kinds, rule agreement, penalty target agreement
  unpaired     norms that one reading has and the other does not (different sentence splits, missed sentences)

  python3 scripts/norm_sample.py --sample   # write the sample (once; do not regenerate after reading starts)
  python3 scripts/norm_sample.py            # validate reader files, print coverage and agreement

Decrees (--decree): the same for data/norm_decree (시행령 and 시행규칙), in results/verify/norm_sample_decree/.
  Readers "dot-s1" .. "dot-s6" | "claude-s1" .. "claude-s2". Each sampled unit lists in "avoid" the reader names that
  must not answer it: a subagent never reclassifies a decree it classified. The Norm readers are named "dot-d<i>" in
  data/norm_decree; "dot-d<i>" and "dot-s<i>" are the same subagent, so "dot-s<i>" is avoided wherever "dot-d<i>" read.
"""
import argparse
import json
import random
import sys
import unicodedata
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from norm_units import norm_ws, units  # noqa: E402
from norm_validate import KINDS, guide_rules  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
NORM = ROOT / "data" / "norm"
DIR = ROOT / "results" / "verify" / "norm_sample"
SAMPLE = DIR / "sample.json"
REPORT = DIR / "report.json"
SEED, SIZE = 20261218, 1500
READERS = {f"dot-s{i}" for i in range(1, 7)} | {"claude-s1", "claude-s2"}


def use_decrees():
    global NORM, DIR, SAMPLE, REPORT
    NORM = ROOT / "data" / "norm_decree"
    DIR = ROOT / "results" / "verify" / "norm_sample_decree"
    SAMPLE, REPORT = DIR / "sample.json", DIR / "report.json"


def avoid_for(reader_field):
    """Sample readers who must not answer a unit of a file read by reader_field ("dot-d1, dot-d3")."""
    out = []
    for r in str(reader_field).split(","):
        r = r.strip()
        if r.startswith("dot-d") and r[5:].isdigit():
            out.append(f"dot-s{r[5:]}")
    return out


def read(p):
    return json.loads(Path(p).read_text(encoding="utf-8"))


def write_sample():
    if SAMPLE.exists():
        sys.exit(f"{SAMPLE.relative_to(ROOT)} exists; the sample is fixed once reading starts")
    pool = []
    for p in sorted(NORM.glob("*.json")):
        d = read(p)
        for k in sorted({n["key"] for n in d["norms"]}):
            pool.append((d["act_id"], d.get("act_name", ""), k, tuple(avoid_for(d.get("reader", "")))))
    picked = sorted(random.Random(SEED).sample(pool, min(SIZE, len(pool))))
    out = []
    for aid in sorted({a for a, _, _, _ in picked}):
        us = {u["key"]: u for u in units(aid)}
        for a, name, k, avoid in picked:
            if a == aid:
                out.append({"act_id": a, "act_name": name, "key": k, "art_str": us[k]["art_str"],
                            "para": us[k]["para"], **({"avoid": list(avoid)} if avoid else {})})
    DIR.mkdir(parents=True, exist_ok=True)
    SAMPLE.write_text(json.dumps({"seed": SEED, "size": SIZE, "pool": len(pool), "units": out}, ensure_ascii=False,
                                 indent=1) + "\n", encoding="utf-8")
    print(f"wrote {SAMPLE.relative_to(ROOT)}: {len(out)} of {len(pool)} units, {len({u['act_id'] for u in out})} acts")


def check_norms(norms, u, rules):
    errs = []
    if not norms:
        errs.append("no norm")
    hay = unicodedata.normalize("NFC", u["text"] + " " + u.get("lead", ""))  # see second_validate.nfc
    for i, n in enumerate(norms):
        if n.get("kind") not in KINDS:
            errs.append(f"norm[{i}] bad kind {n.get('kind')}")
        r = n.get("rule")
        if r not in rules or rules[r] != n.get("kind"):
            errs.append(f"norm[{i}] rule {r!r} does not match kind {n.get('kind')}")
        q = unicodedata.normalize("NFC", norm_ws(n.get("quote", "")))
        if q not in hay or (len(q) < 15 and q.lstrip("①②③④⑤⑥⑦⑧⑨⑩ ") != unicodedata.normalize("NFC", u["text"]).lstrip("①②③④⑤⑥⑦⑧⑨⑩ ")):
            errs.append(f"norm[{i}] quote not verbatim / too short: {q[:40]!r}")
        if n.get("kind") == "penalty" and not n.get("targets"):
            errs.append(f"norm[{i}] penalty without targets")
        for t in n.get("targets", []):
            if not (isinstance(t, list) and len(t) == 2 and all(isinstance(x, int) for x in t)):
                errs.append(f"norm[{i}] bad target {t}")
    return errs


def overlap(a, b):
    a, b = norm_ws(a).replace(" ", ""), norm_ws(b).replace(" ", "")
    if not a or not b:
        return 0.0
    short, long_ = sorted((a, b), key=len)
    if short in long_:
        return 1.0
    # longest common substring, relative to the shorter quote
    best, prev = 0, [0] * (len(long_) + 1)
    for ch in short:
        cur = [0] * (len(long_) + 1)
        for j, c in enumerate(long_, 1):
            if ch == c:
                cur[j] = prev[j - 1] + 1
                best = max(best, cur[j])
        prev = cur
    return best / len(short)


def pair(mine, theirs):
    """Greedy pairing by quote overlap (>= 0.5 of the shorter quote)."""
    cand = sorted(((overlap(m["quote"], t["quote"]), i, j) for i, m in enumerate(mine) for j, t in enumerate(theirs)),
                  reverse=True)
    used_i, used_j, pairs = set(), set(), []
    for s, i, j in cand:
        if s < 0.5 or i in used_i or j in used_j:
            continue
        used_i.add(i)
        used_j.add(j)
        pairs.append((mine[i], theirs[j]))
    return pairs, len(mine) - len(used_i), len(theirs) - len(used_j)


def kappa(pairs):
    n = len(pairs)
    if not n:
        return None
    po = sum(a == b for a, b in pairs) / n
    ca, cb = Counter(a for a, _ in pairs), Counter(b for _, b in pairs)
    pe = sum(ca[k] * cb[k] for k in set(ca) | set(cb)) / n / n
    return round((po - pe) / (1 - pe), 4) if pe < 1 else 1.0


def compare(answered, sample):
    orig = {}
    for aid in {a for a, _ in answered}:
        for n in read(NORM / f"{aid}.json")["norms"]:
            orig.setdefault((aid, n["key"]), []).append(n)
    st = Counter()
    kind_pairs, by_kind = [], Counter()
    for (aid, key), mine in answered.items():
        theirs = orig.get((aid, key), [])
        st["units"] += 1
        st["same kind set"] += {n["kind"] for n in mine} == {n["kind"] for n in theirs}
        st["same rule set"] += {n["rule"] for n in mine} == {n.get("rule") for n in theirs}
        pairs, only_mine, only_theirs = pair(mine, theirs)
        st["norms (second)"] += len(mine)
        st["norms (data/norm)"] += len(theirs)
        st["paired"] += len(pairs)
        st["only in second"] += only_mine
        st["only in data/norm"] += only_theirs
        for m, t in pairs:
            kind_pairs.append((m["kind"], t["kind"]))
            st["same kind"] += m["kind"] == t["kind"]
            st["same rule"] += m["rule"] == t.get("rule")
            if m["kind"] != t["kind"]:
                by_kind[f"{t['kind']} -> {m['kind']}"] += 1
            if m["kind"] == t["kind"] == "penalty":
                st["penalty pairs"] += 1
                st["same penalty targets"] += sorted(map(tuple, m.get("targets", []))) == \
                    sorted(map(tuple, t.get("targets", [])))
    u, p = st["units"], st["paired"]
    return {
        "units": u, "sample": len(sample),
        "unit_same_kind_set": round(st["same kind set"] / u, 4) if u else None,
        "unit_same_rule_set": round(st["same rule set"] / u, 4) if u else None,
        "norms_second": st["norms (second)"], "norms_data": st["norms (data/norm)"], "paired": p,
        "only_second": st["only in second"], "only_data": st["only in data/norm"],
        "pair_same_kind": round(st["same kind"] / p, 4) if p else None,
        "pair_kind_kappa": kappa(kind_pairs),
        "pair_same_rule": round(st["same rule"] / p, 4) if p else None,
        "penalty_pairs": st["penalty pairs"],
        "penalty_same_targets": round(st["same penalty targets"] / st["penalty pairs"], 4) if st["penalty pairs"] else None,
        "kind_changes (data/norm -> second)": dict(by_kind.most_common()),
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sample", action="store_true")
    ap.add_argument("--decree", action="store_true", help="data/norm_decree, results/verify/norm_sample_decree")
    a = ap.parse_args()
    if a.decree:
        use_decrees()
    if a.sample:
        write_sample()
        return
    sample = {(u["act_id"], u["key"]): u for u in read(SAMPLE)["units"]}
    rules = guide_rules()
    ucache, answered, bad = {}, {}, False
    for p in sorted(DIR.glob("*.json")):
        if p.name in {SAMPLE.name, REPORT.name}:
            continue
        d, errs = read(p), []
        if d.get("reader") != p.stem or d.get("reader") not in READERS or d.get("source") != "norm-sample":
            errs.append(f"reader must be the file name, one of {sorted(READERS)}, and source norm-sample")
            d = {"units": []}
        for x in d.get("units", []):
            k = (x.get("act_id"), x.get("key"))
            if k not in sample:
                errs.append(f"{k} not in the sample")
                continue
            if k in answered:
                errs.append(f"{k} answered twice")
            if d.get("reader") in sample[k].get("avoid", []):
                errs.append(f"{k} is in a file {d.get('reader')} classified (avoid)")
            if k[0] not in ucache:
                ucache[k[0]] = {u["key"]: u for u in units(k[0])}
            errs += [f"{k[0]} {k[1]} {e}" for e in check_norms(x.get("norms", []), ucache[k[0]][k[1]], rules)]
            answered[k] = x.get("norms", [])
        print(p.relative_to(ROOT), "OK" if not errs else f"{len(errs)} errors")
        for e in errs[:30]:
            print("  ", e)
        bad |= bool(errs)
    print(f"coverage: {len(answered)}/{len(sample)}")
    if answered and not bad:
        rep = compare(answered, sample)
        print(json.dumps(rep, ensure_ascii=False, indent=1))
        if len(answered) == len(sample):
            REPORT.write_text(json.dumps(rep, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
            print(f"wrote {REPORT.relative_to(ROOT)}")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
