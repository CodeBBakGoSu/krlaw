"""Validate data/norm/<법령ID>.json against the shared contract. Exit 1 on any error.

Contract:
{"act_id": "011357", "act_name": "...", "reader": "<worker name>",
 "norms": [{"key": "2900:1", "art": 2900, "para": 1, "kind": "duty", "subject": "개인정보처리자",
            "quote": "<verbatim substring of the unit text, >=15 chars>",
            "targets": [[7500, 2]],   # for penalty / reference-bearing norms: (art, para) sanctioned/used, para 0 = whole article
            "note": "<optional Korean note>"}],
 "observations": [{"key": "...", "family": "logic|reference|wording|numbering|outdated", "note": "...", "quote": "..."}]}
Review files (data/norm/review/parts/<id>_<lo>_<hi>.json, always strict) also need on every norm
"rule": a code from docs/NORM_GUIDE.md whose kind matches, and penalty norms need targets.
Decree files (data/norm_decree/<id>.json, docs/NORM_DECREE_BRIEF.md) follow the same contract, plus optional
"act_refs": [[art, para], ...], the provisions of the parent act (법) that the norm fills or cites, and for a
시행규칙 optional "decree_refs", the same for the 시행령 (영).
Every live unit (scripts/norm_units.py) needs >= 1 norm. Part files data/norm/parts/<id>_<lo>_<hi>.json
cover units[lo:hi] (index order of norm_units.py) and are merged by scripts/norm_merge.py. Deleted units need none.
"""
import json
import re
import sys
import unicodedata
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from norm_units import norm_ws, units  # noqa: E402

KINDS = {"duty", "prohibition", "permission", "power", "definition", "penalty", "procedure", "other"}
NORM = Path(__file__).resolve().parent.parent / "data" / "norm"
NORM_DECREE = NORM.parent / "norm_decree"  # 시행령 (docs/NORM_DECREE_BRIEF.md)


def norm_path(lid: str) -> Path:
    """data/norm/<id>.json for an act, data/norm_decree/<id>.json for a decree."""
    return NORM / f"{lid}.json" if (NORM.parent / "api" / f"{lid}.json").exists() else NORM_DECREE / f"{lid}.json"
GUIDE = NORM.parent.parent / "docs" / "NORM_GUIDE.md"


def guide_rules() -> dict[str, str]:
    """Rule code -> kind, read from the tables under '### <kind>: ...' in docs/NORM_GUIDE.md."""
    rules, kind = {}, None
    for line in GUIDE.read_text(encoding="utf-8").splitlines():
        m = re.match(r"### (\w+):", line)
        if m:
            kind = m.group(1) if m.group(1) in KINDS else None
        m = re.match(r"\| `([A-Z]{3}\d)` \|", line)
        if m and kind:
            rules[m.group(1)] = kind
    return rules


def validate(lid: str, path: Path | None = None, lo: int = 0, hi: int = 10**9, strict: bool = False) -> list[str]:
    """Validate a whole act file, or a part file covering units[lo:hi] (data/norm/parts/<id>_<lo>_<hi>.json).

    strict (review files, docs/NORM_GUIDE.md): every norm has a guide rule code whose kind equals its kind,
    and every penalty norm has targets."""
    errs = []
    rules = guide_rules() if strict else {}
    doc = json.loads((path or norm_path(lid)).read_text(encoding="utf-8"))
    us = {u["key"]: u for u in units(lid)[lo:hi]}
    seen = set()
    for i, n in enumerate(doc.get("norms", [])):
        k = n.get("key")
        if k not in us:
            errs.append(f"norm[{i}] unknown key {k}")
            continue
        u = us[k]
        if n.get("kind") not in KINDS:
            errs.append(f"norm[{i}] {k} bad kind {n.get('kind')}")
        # NFC on both sides: CJK compatibility ideographs in the text come back unified in written quotes.
        q = unicodedata.normalize("NFC", norm_ws(n.get("quote", "")))
        hay = unicodedata.normalize("NFC", u["text"] + " " + u.get("lead", ""))
        # >=15 chars, or the whole unit when the unit itself is shorter ("② 협회는 법인으로 한다.").
        if q not in hay or (len(q) < 15 and q.lstrip("①②③④⑤⑥⑦⑧⑨⑩ ") != unicodedata.normalize("NFC", u["text"]).lstrip("①②③④⑤⑥⑦⑧⑨⑩ ")):
            errs.append(f"norm[{i}] {k} quote not verbatim / too short: {q[:40]!r}")
        if strict:
            r = n.get("rule")
            if r not in rules:
                errs.append(f"norm[{i}] {k} missing/unknown rule {r!r}")
            elif rules[r] != n.get("kind"):
                errs.append(f"norm[{i}] {k} rule {r} is {rules[r]}, not {n.get('kind')}")
            if n.get("kind") == "penalty" and not n.get("targets"):
                errs.append(f"norm[{i}] {k} penalty without targets")
        for f in ("targets", "act_refs", "decree_refs"):
            for t in n.get(f, []):
                if not (isinstance(t, list) and len(t) == 2 and all(isinstance(x, int) for x in t)):
                    errs.append(f"norm[{i}] {k} bad {f} {t}")
                # 제1조 is 100; art 0 is only the whole text of an act without articles.
                elif t[1] < 0 or (t[0] < 100 and not (f == "targets" and t[0] == 0 and "0:0" in us)):
                    errs.append(f"norm[{i}] {k} {f} {t} is not an article (제n조 -> n*100)")
        seen.add(k)
    for k, u in us.items():
        if not u["deleted"] and k not in seen:
            errs.append(f"unit {k} has no norm")
    for i, o in enumerate(doc.get("observations", [])):
        u = us.get(o.get("key"))
        if not u or unicodedata.normalize("NFC", norm_ws(o.get("quote", ""))) not in \
                unicodedata.normalize("NFC", u["text"] + " " + u.get("lead", "")):
            errs.append(f"observation[{i}] bad key or quote")
    return errs


if __name__ == "__main__":
    bad = 0
    strict = "--strict" in sys.argv
    for arg in [a for a in sys.argv[1:] if a != "--strict"]:
        if arg.endswith(".json"):  # part file: <id>_<lo>_<hi>.json
            lid, lo, hi = Path(arg).stem.split("_")
            e = validate(lid, Path(arg), int(lo), int(hi), strict or "/review/" in arg)
        else:
            e = validate(arg, strict=strict)
        print(arg, "OK" if not e else f"{len(e)} errors")
        for x in e[:30]:
            print("  ", x)
        bad += bool(e)
    sys.exit(1 if bad else 0)
