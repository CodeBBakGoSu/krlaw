"""Copy the Lean side of the published faults into docs/data/lean.json for docs/explore.html.

  python3 scripts/build_lean.py      (run after build_site.py and build_map.py)

Every formula and every proof is cut out of the .lean files as it stands; nothing is retyped here. The script fails
when a published theorem is not found, or when its coordinates differ from the published fault.
"""
import json
import re
from collections import Counter

from krlaw import ROOT, desig_str

LEAN = ROOT / "KrLaw"
DATA = ROOT / "docs" / "data"
ART = re.compile(r"제(\d+)조(?:의(\d+))?(?:제(\d+)항)?")


def text(path):
    return (LEAN / path).read_text(encoding="utf-8")


def one(pattern, source, what):
    found = re.findall(pattern, source, re.S | re.M)
    if len(found) != 1:
        raise ValueError(f"{what}: expected one match, found {len(found)}")
    return found[0]


def squeeze(s):
    return re.sub(r"\s+", " ", s).strip()


def place(art, para):
    return desig_str(int(art)) + (f"제{int(para)}항" if int(para) else "")


def same_article(published, art):
    m = ART.match(published or "")
    return bool(m) and int(m[1]) * 100 + int(m[2] or 0) == int(art)


def formulas():
    """The statement behind each kind of proof, from its definition."""
    kernel, logic, model = text("Sound/Kernel.lean"), text("Logic.lean"), text("Model.lean")
    holds = one(r"^def Holds : Fault L → Prop\n(.*?)\n\n", kernel, "Fault.Holds")
    out = {m[1]: squeeze(m[2]) for m in re.finditer(r"\| \.(\w+)[^\n=]*=>(.*?)(?=\n  \| \.|\Z)", holds, re.S)}
    out["conflictingDefinition"] = squeeze(one(r"^def DefinitionConflict [^\n]*:=\n(.*?)\n\n", kernel, "DefinitionConflict"))
    for name in ("penaltyWithoutRule", "penaltyOnDeleted"):
        out[name] = one(rf"^(def {name} .*?)\n\n", logic, name)
    for name in ("articleDeleted", "articleMissing", "paraDeleted", "paraMissing"):
        one(rf"^  \| ({name})$", model, name)
        out[name] = f"check A ⟨n, 조, 항⟩ = .{name}"
    out["duplicate"] = one(r"^(def duplicates .*?)\n\n", model, "duplicates")
    return out


def single(source, name):
    """A theorem that stands alone in a file of many, with the definition right above it when it has one."""
    return one(rf"^(theorem {name}\b.*?)(?=\n\n|\nend )", source, name)


def fault(row, files):
    name = row["theorem"]
    m = re.fullmatch(r"KrLaw\.((?:Sound\.Faults\.\w+)|Findings|LogicFindings|Gen\.Numbering)\.(\w+)", name)
    if not m:
        raise ValueError(f"{row['id']}: unknown theorem {name}")
    path = m[1].replace(".", "/") + ".lean"
    source = files.setdefault(path, text(path))
    out = {"file": f"KrLaw/{path}"}
    if m[1].startswith("Sound"):
        doc = one(r"^/-!\n(.*?)\n-/", source, f"{name} doc")
        body = one(rf"^namespace [\w.]+\n(.*)^end ", source, f"{name} body")
        code = re.sub(r"/-!\n.*?\n-/\n*", "", body, count=1, flags=re.S).strip()
        kind = one(r": Fault \w+ :=\s*\.?(\w+)", source, f"{name} fault")
        if kind not in ("contradiction", "gap", "deadRule", "unmeetableDuty", "circular", "conflictingDefinition", "inverted"):
            kind = one(r"\.(contradiction|gap|deadRule|unmeetableDuty|circular|conflictingDefinition|inverted)\b(?! )?", source, name)
        return {**out, "shape": kind, "says": re.sub(r"\s*\(`data/api/\d+\.json`\)", "", squeeze(doc)), "code": code}
    code = single(source, m[2])
    flat = squeeze(code)
    if m[1] == "Findings":
        art, para, shape = re.search(r"⟨\d+, (\d+), (\d+)⟩ = \.(\w+)", flat).groups()
        if not same_article(row.get("target_art"), art):
            raise ValueError(f"{row['id']}: theorem is about {place(art, para)}, fault about {row.get('target_art')}")
        end = {"articleDeleted": "삭제된 조문입니다", "paraDeleted": "삭제된 항입니다",
               "articleMissing": "없는 조문입니다", "paraMissing": "없는 항입니다"}[shape]
        says = f"「{row['target']}」 {place(art, para)}은 {end}."
        if place(art, para)[-1] == "조" or place(art, para)[-1] in "245679":
            says = says.replace(f"{place(art, para)}은", f"{place(art, para)}는", 1)
    elif m[1] == "LogicFindings":
        shape, a, p, b, q = re.search(r"(penalty\w+) \w+ \w+ \((\d+), (\d+)\) \((\d+), (\d+)\) = true", flat).groups()
        if not same_article(row["citing_art"], a) or not same_article(row.get("target_art"), b):
            raise ValueError(f"{row['id']}: coordinates differ from the published fault")
        says = f"{place(a, p)}의 벌칙이 {place(b, q)} 위반을 가리킵니다. " + (
            "그런데 그곳은 삭제됐습니다." if shape == "penaltyOnDeleted" else
            "그런데 그곳에는 의무, 금지, 허용, 권한, 벌칙으로 분류한 규칙이 없습니다.")
    else:
        shape = "duplicate"
        numbers = one(rf"^(def siblings_{m[2][2:]} .*?)$", source, name)
        code = numbers + "\n\n" + code
        says = f"{row['citing_art']}에 달린 번호를 차례로 적으면 같은 번호가 두 번 나옵니다."
    return {**out, "shape": shape, "says": says, "code": code}


def main():
    rows = json.loads((DATA / "errors.json").read_text(encoding="utf-8"))
    files = {}
    faults = {r["id"]: fault(r, files) for r in rows if r.get("theorem")}
    refs = json.loads((ROOT / "results" / "refs_summary.json").read_text(encoding="utf-8"))
    short = {n[0]: n[2] for n in json.loads((DATA / "map.json").read_text(encoding="utf-8"))["nodes"]}
    acts = {}
    for act_id, a in refs["acts"].items():
        source = text(f"Refs/R{act_id}.lean")
        acts[a["title"]] = [act_id, a["all"], a["proved"], a["excluded_faults"], a["unparsed"], short.get(act_id, "")]
        if a["proved"] and "theorem refs_ok" not in source:
            raise ValueError(f"{act_id}: no refs_ok theorem")
    refs_code = one(r"^(theorem refs_ok .*?)\n\n", text("Refs/R000001.lean"), "refs_ok")
    formula = formulas()
    used = Counter(f["shape"] for f in faults.values())
    if used.keys() - formula.keys():
        raise ValueError(f"no formula for {used.keys() - formula.keys()}")
    (DATA / "lean.json").write_text(json.dumps(
        {"formulas": {k: formula[k] for k in used}, "faults": faults, "refs_ok": refs_code, "acts": acts},
        ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"docs/data/lean.json: {len(faults)} proofs, {dict(used)}")


if __name__ == "__main__":
    main()
