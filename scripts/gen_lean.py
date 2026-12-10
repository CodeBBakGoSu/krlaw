"""Generate Lean files.

  python3 scripts/gen_lean.py --act 개인정보보호법/법률.md   # KrLaw/Gen/A<법령ID>.lean only
  python3 scripts/gen_lean.py                                # from results/findings.json:
                                                             #   one Gen module per target act
                                                             #   + KrLaw/Findings.lean (one theorem per finding)
"""
import argparse
import json
import re

from krlaw import CORPUS, RESULTS, ROOT, check, desig_str, extract_internal_refs, parse_act

GEN = ROOT / "KrLaw" / "Gen"
VERDICTS = {"actRepealed", "articleDeleted", "articleMissing", "paraDeleted", "paraMissing"}


def dtree(keys):
    keys = sorted(keys)
    if not keys:
        return ".leaf"
    mid = len(keys) // 2
    return f"(.node {dtree(keys[:mid])} {keys[mid]} {dtree(keys[mid + 1:])})"


def atree(arts):
    if not arts:
        return ".leaf"
    mid = len(arts) // 2
    a = arts[mid]
    live = [p for p, d in a.paras.items() if not d]
    dead = [p for p, d in a.paras.items() if d]
    lit = (f"⟨{a.num}, {str(a.deleted).lower()}, {str(a.has_paras).lower()}, "
           f"{dtree(live)}, {dtree(dead)}⟩")
    return f"(.node {atree(arts[:mid])} {lit} {atree(arts[mid + 1:])})"


def module_name(law_id: str) -> str:
    return "A" + re.sub(r"[^0-9A-Za-z]", "_", law_id)


def gen_act(rel: str, act=None, internal: bool = False) -> str:
    act = act or parse_act(CORPUS / rel)
    name = module_name(act.law_id)
    arts = sorted(act.articles.values(), key=lambda a: a.num)
    src = (
        "import KrLaw.Model\n\n"
        f"/-! {act.title} ({rel}), 시행일자 {act.meta.get('시행일자', '?')}. "
        "scripts/gen_lean.py 가 생성 — 손으로 고치지 말 것. -/\n"
        "namespace KrLaw.Gen\nopen KrLaw\n\n"
        f"/-- {act.title} -/\n"
        f"def {name.lower()} : Act := ⟨{str(act.repealed).lower()}, {atree(arts)}⟩\n\n"
    )
    if internal:
        src += internal_theorem(act, name.lower())
    src += "end KrLaw.Gen\n"
    GEN.mkdir(parents=True, exist_ok=True)
    (GEN / f"{name}.lean").write_text(src, encoding="utf-8")
    print("wrote", GEN / f"{name}.lean", f"({len(arts)} articles)")
    return name


def internal_theorem(act, var: str) -> str:
    """One theorem over every internal reference: `broken` must equal what the Python mirror says."""
    refs = extract_internal_refs(act)
    lits = ", ".join(f"⟨{i}, {r.art}, {r.para}⟩" for i, r in enumerate(refs, 1))
    bad = [(i, v) for i, r in enumerate(refs, 1) if (v := check(act, r.art, r.para)) != "ok"]
    exp = ", ".join(f"({i}, .{v})" for i, v in bad)
    lines = "\n".join(f"  {i}. {desig_str(r.citing_art)} → {desig_str(r.art)}"
                      + (f" 제{r.para}항" if r.para else "") for i, r in enumerate(refs, 1))
    return (f"/-- 내부 인용 {len(refs)}건 (scripts/krlaw.py extract_internal_refs), 깨진 것 {len(bad)}건.\n{lines}\n-/\n"
            f"theorem {var}_internal_refs :\n    broken {var} [{lits}] = [{exp}] := by\n  decide +kernel\n\n")


def gen_findings(api: bool = False) -> None:
    """One theorem per finding. api=True reads results/api_findings.json (targets from data/api)."""
    src = "api_findings.json" if api else "findings.json"
    rows = [r for r in json.loads((RESULTS / src).read_text()) if r["verdict"] in VERDICTS]
    mods = {}
    for r in rows:
        key = r["target_id"] if api else r["target"]
        if key not in mods:
            if api:
                from law_api import API, load_act
                p = API / f"{key}.json"
                mods[key] = gen_act(p.name, act=load_act(p))
            else:
                mods[key] = gen_act(key)
        r["_mod"] = mods[key]
    lines = ["import KrLaw.Model"] + [f"import KrLaw.Gen.{m}" for m in sorted(set(mods.values()))]
    lines += ["", "set_option maxRecDepth 100000", "namespace KrLaw.Findings", "open KrLaw KrLaw.Gen", ""]
    for r in rows:
        doc = (f"{r['id']}: {r['citing_title']} {r['citing_art']} → 「{r['target_name']}」 "
               f"/ {r['snippet']}").replace("-/", "- /")
        lines.append(f"/-- {doc} -/")
        lines.append(f"theorem f_{r['id']} : check {r['_mod'].lower()} "
                     f"⟨0, {r['art']}, {r['para']}⟩ = .{r['verdict']} := by decide +kernel\n")
    lines.append("end KrLaw.Findings")
    (ROOT / "KrLaw" / "Findings.lean").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"wrote KrLaw/Findings.lean ({len(rows)} theorems, {len(mods)} target acts)")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--act", help="generate just this act (path under kr/)")
    ap.add_argument("--from-api", action="store_true", help="theorems from results/api_findings.json")
    ap.add_argument("--api", help="generate from data/api/<법령ID>.json, with an internal-reference theorem")
    a = ap.parse_args()
    if a.api:
        from pathlib import Path
        from law_api import API, load_act
        p = Path(a.api) if a.api.endswith(".json") else API / f"{a.api}.json"
        act = load_act(p)
        gen_act(str(p.name), act=act, internal=True)
    elif a.act:
        gen_act(a.act)
    else:
        gen_findings(api=a.from_api)
