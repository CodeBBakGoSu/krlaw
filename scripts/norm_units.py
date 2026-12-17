"""Reading units for the Norm layer: one unit per (article, paragraph), with 호·목 text included.

  python3 scripts/norm_units.py <법령ID> [--from N] [--to M]   # print units N..M-1 for reading
  python3 scripts/norm_units.py <법령ID> --count
"""
import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from krlaw import CIRCLED, desig, desig_str  # noqa: E402
from law_api import API, as_list, texts  # noqa: E402

DELETED = re.compile(r"^\s*(?:제\d+조(?:의\d+)?\s*)?(?:\([^)]*\)\s*)?삭제\s*<")


def norm_ws(s: str) -> str:
    return re.sub(r"\s+", " ", s).strip()


def units(lid: str) -> list[dict]:
    src = API / f"{lid}.json"
    if not src.exists():  # a decree (시행령/시행규칙), cached by scripts/decree.py
        src = API.parent / "decree" / f"{lid}.json"
    L = json.loads(src.read_text(encoding="utf-8"))["법령"]
    out = []
    entries = as_list(L["조문"]["조문단위"]) if L.get("조문") else []
    articles = [u for u in entries if u.get("조문여부") == "조문"]
    if not articles:
        # A short act may consist solely of a 전문 at 0. Never include the preamble of a numbered act.
        for u in entries:
            if u.get("조문여부") == "전문" and u.get("조문번호") == "0":
                body = norm_ws(u.get("조문내용") or "")
                if body:
                    return [{"art": 0, "art_str": "전문", "title": u.get("조문제목", ""),
                             "para": 0, "key": "0:0", "deleted": False, "moved": False, "text": body}]
    for u in articles:
        art = desig(int(u["조문번호"]), int(u["조문가지번호"]) if u.get("조문가지번호") else None)
        head = u.get("조문내용", "").strip()
        paras = as_list(u.get("항"))
        base = {"art": art, "art_str": desig_str(art), "title": u.get("조문제목", "")}
        if DELETED.match(head):
            out.append({**base, "para": 0, "key": f"{art}:0", "deleted": True, "text": norm_ws(head)})
            continue
        numbered = [p for p in paras if (p.get("항번호") or "").strip()]
        if not numbered:
            body = norm_ws(" ".join([head] + [t for p in paras for t in texts(p)]))
            # A bare "제19조의2" with no text is a stub left where an article moved away
            # ([종전 제19조의2는 제16조의2로 이동]); like a deleted article it needs no norm.
            stub = bool(re.fullmatch(r"제\d+조(?:의\d+)?", body))
            out.append({**base, "para": 0, "key": f"{art}:0", "deleted": stub, "moved": stub, "text": body})
            continue
        seen = set()
        for p in numbered:
            sym = p["항번호"].strip()
            m = re.fullmatch(r"<(\d+)>", sym)
            pno = CIRCLED.get(sym) or (int(m.group(1)) if m else 0)
            extra = {}
            if pno in seen:
                # The official text repeats a paragraph number (수산종자산업육성법 제19조 has two ②, fault
                # M00a81c83134183). Give the repeat its own unit, numbered after the highest so far, so it is
                # not overwritten; numbered_as keeps the number the text prints.
                extra = {"numbered_as": pno}
                pno = max(seen) + 1
            seen.add(pno)
            t = norm_ws(" ".join(texts(p)))
            out.append({**base, "para": pno, "key": f"{art}:{pno}",
                        "deleted": bool(re.match(rf"^{re.escape(sym)}?\s*삭제\s*<", t)), "text": t,
                        "lead": norm_ws(head), **extra})
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("lid")
    ap.add_argument("--from", dest="lo", type=int, default=0)
    ap.add_argument("--to", dest="hi", type=int, default=10**9)
    ap.add_argument("--count", action="store_true")
    a = ap.parse_args()
    us = units(a.lid)
    if a.count:
        print(len(us), "units,", sum(not u["deleted"] for u in us), "live")
        sys.exit()
    for i, u in enumerate(us[a.lo:a.hi], a.lo):
        print(f"[{i}] {u['key']} {u['art_str']}{'제%d항' % u['para'] if u['para'] else ''} ({u['title']})"
              f"{' DELETED' if u['deleted'] else ''}\n{u['text']}\n")
