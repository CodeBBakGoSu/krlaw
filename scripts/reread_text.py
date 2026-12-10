"""Read-only access to original API article text for the manual reread."""
import argparse
import json
import random
import re
from functools import lru_cache

from krlaw import REF, RESULTS, desig, desig_str, extract_internal_refs, norm_name
from law_api import API, as_list, load_act


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


@lru_cache(maxsize=64)
def law(lid):
    return read(API / f"{lid}.json")["법령"]


def units(act):
    return as_list((act.get("조문") or {}).get("조문단위"))


def article_number(unit):
    return desig(int(unit["조문번호"]), int(unit.get("조문가지번호") or 0))


def article(act, number):
    return next((u for u in units(act) if u.get("조문여부") == "조문" and article_number(u) == number), None)


def parts(unit):
    """Return unedited source strings in article, paragraph, item and subitem order."""
    if unit is None:
        return []
    out = []
    for key in ("조문", "항", "호", "목"):
        out.extend(s for s in strings(unit.get(key + "내용")) if s.strip())
        for child in as_list(unit.get(key)):
            if isinstance(child, dict):
                out.extend(parts(child))
    return out


def full_text(unit):
    return "\n".join(parts(unit))


def strings(value):
    if isinstance(value, str):
        yield value
    elif isinstance(value, list):
        for item in value:
            yield from strings(item)


def headings(act):
    rows = [u for u in units(act) if u.get("조문여부") == "조문"]
    if not rows:
        return "\n".join(u.get("조문내용", "") for u in units(act))
    return " / ".join(desig_str(article_number(u)) + " " + (u.get("조문제목") or "") for u in rows)


def nearest(act, number):
    rows = sorted((u for u in units(act) if u.get("조문여부") == "조문"), key=article_number)
    below = [u for u in rows if article_number(u) < number]
    above = [u for u in rows if article_number(u) > number]
    return below[-1:] + above[:1] if below and above else below[-2:] + above[:2]


def heading(unit):
    body = unit["조문내용"]
    label = desig_str(article_number(unit))
    title = unit.get("조문제목")
    if title:
        titled = re.match(rf"\s*{re.escape(label)}\s*\({re.escape(title)}\)", body)
        if titled:
            return titled.group().strip()
    return body.splitlines()[0].strip()


def sample():
    frame = []
    seen = set()
    index = read(API / "index.json")
    for entry in index:
        lid = entry["법령ID"]
        if entry["법령구분명"] != "법률" or entry["현행연혁코드"] != "현행" or lid in seen:
            continue
        seen.add(lid)
        act = load_act(API / f"{lid}.json")
        internal = {
            r.citing_art for r in extract_internal_refs(act)
            if re.search(rf"{desig_str(r.art)}(?!의\d)(?:\s|제|\W|$)?", r.snippet)
        }
        for a in act.articles.values():
            if a.deleted or a.in_force_from > "20261210":
                continue
            if a.num in internal or REF.search("\n".join(a.body)):
                frame.append((lid, a.num, act.title))
    random.seed(20261210)
    return len(frame), random.sample(frame, 60)


def show_finding(finding):
    citing = law(finding["citing_id"])
    n, branch = re.fullmatch(r"제(\d+)조(?:의(\d+))?", finding["citing_art"]).groups()
    citing_unit = article(citing, desig(int(n), int(branch or 0)))
    print(f"\n## {finding['id']} {finding['citing_id']} {finding['citing_title']} {finding['citing_art']} → "
          f"{finding['target_id']} {finding['target_name']} {finding['art_str']} 항={finding['para']}")
    print(f"[스니펫] {finding['snippet']}")
    print(full_text(citing_unit))
    target = law(finding["target_id"])
    target_unit = article(target, finding["art"])
    print("[대상 현행 본문]")
    if target_unit:
        print(full_text(target_unit))
        moved = target_unit.get("조문이동이후")
        if moved and moved != "000000":
            print("[이동이후]", moved)
    else:
        print("(해당 조문 없음)")
        neighbors = nearest(target, finding["art"])
        for u in neighbors:
            print("[인접 조문]", heading(u))
        if not neighbors:
            print(headings(target))


def number(value):
    match = re.fullmatch(r"(?:제)?(\d+)(?:조)?(?:의(\d+))?", value)
    n, branch = match.groups()
    return desig(int(n), int(branch or 0))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="mode", required=True)
    group = sub.add_parser("findings")
    group.add_argument("lo", type=int)
    group.add_argument("hi", type=int)
    group = sub.add_parser("sample")
    group.add_argument("lo", type=int, nargs="?", default=1)
    group.add_argument("hi", type=int, nargs="?", default=60)
    group.add_argument("--list", action="store_true")
    group = sub.add_parser("law")
    group.add_argument("lid")
    group.add_argument("articles", nargs="*", type=number)
    group = sub.add_parser("find")
    group.add_argument("title")
    group = sub.add_parser("addenda")
    group.add_argument("lid")
    group.add_argument("pattern")
    group.add_argument("--since", default="00000000")
    group.add_argument("--context", type=int, default=1)
    args = parser.parse_args()
    if args.mode == "findings":
        for f in read(RESULTS / "api_findings.json")[args.lo - 1:args.hi]:
            show_finding(f)
    elif args.mode == "sample":
        count, chosen = sample()
        print("모집단", count)
        for i, (lid, n, title) in enumerate(chosen[args.lo - 1:args.hi], args.lo):
            body = full_text(article(law(lid), n))
            print(f"\n## {i} {lid} {title} {desig_str(n)} [{len(body)}자]")
            if not args.list:
                print(body)
    elif args.mode == "law":
        act = law(args.lid)
        print(act["기본정보"]["법령명_한글"])
        if not args.articles:
            print(headings(act))
        for n in args.articles:
            print(desig_str(n), full_text(article(act, n)) or "(해당 조문 없음)")
    elif args.mode == "find":
        key = norm_name(args.title)
        for entry in read(API / "index.json"):
            if key in norm_name(entry["법령명한글"]) or key == norm_name(entry.get("법령약칭명", "")):
                print(entry["법령ID"], entry["법령명한글"], (API / f"{entry['법령ID']}.json").exists())
    else:
        pattern = re.compile(args.pattern)
        for u in as_list((law(args.lid).get("부칙") or {}).get("부칙단위")):
            date = u.get("부칙공포일자", "")
            if date < args.since:
                continue
            lines = [line for body in strings(u.get("부칙내용")) for line in body.splitlines()]
            matches = {j for i, line in enumerate(lines) if pattern.search(line)
                       for j in range(max(0, i - args.context), min(len(lines), i + args.context + 1))}
            if matches:
                print(f"\n<부칙 {date} 제{u.get('부칙공포번호')}호>")
                print("\n".join(lines[j] for j in sorted(matches)))


if __name__ == "__main__":
    main()
