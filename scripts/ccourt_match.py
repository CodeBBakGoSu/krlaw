"""Extract statutory holdings and compare their wording to the reference-date law.

Run ccourt_fetch.py first, then run this script with --fetch-history to fill
the historical law cache. Subsequent runs are offline. Use --validate to
check the published candidate file and the separate, hand-written readings.
"""

from __future__ import annotations

import argparse
from calendar import monthrange
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict, dataclass, replace
from datetime import date, timedelta
from functools import lru_cache
import json
import re
import unicodedata

from ccourt_fetch import CACHE, DECISION_ID, REF_DATE, ROOT, Client, case_numbers, decision_date, extract_order, read_json, write_json
from krlaw import CIRCLED, desig
from law_api import API, as_list, texts

OUTPUT = ROOT / "results" / "candidates" / "ccourt.json"
READINGS = ROOT / "results" / "verify" / "ccourt_reading.json"
OUTCOME_SITE = "https://www.law.go.kr/LSW/detcSc.do?edRltCd=430301,430302,430303,430304"
COURT_CATALOG = "https://isearch.ccourt.go.kr/search.do"
COURT_STATISTICS = "https://opendata.ccourt.go.kr/opendataView/CourtStatistics/VioconstitDecsnLawSttusView"

SENTENCE_END = re.compile(r"(?<=[다함임됨음])\s*[.。]|(?<=다)(?=\s*(?:\d+[)\.]\s|위\s+(?:법률)?조항))")
ENUMERATOR = re.compile(r"^\s*(?:(?:\d+|[가-하])[.)](?!\d)\s*)+")
TRANSLATE = str.maketrans("第條項號附則憲法違反各同舊中及並製改正（）", "제조항호부칙헌법위반각동구중및병제개정()")
QUOTE_STYLE = str.maketrans("“”‘’", "\"\"''")
DATE = r"(\d{4})\s*(?:[.．]|년)\s*(\d{1,2})\s*(?:[.．]|월)\s*(\d{1,2})\s*(?:[.．]|일)?"
DATE_RE = re.compile(DATE)
AMENDMENT_NUMBER = re.compile(r"(?:제\s*)?(\d+(?:-\d+)?)\s*호")
VERSION = re.compile(r"[（(]([^（）()]*(?:법률|대통령령|조례|부령|규칙|고시|[개제]정)[^（）()]*)[）)]\s*$")
RESULT = re.compile(
    r"(?:헌\s*법\s*에\s*(?:위\s*반\s*(?:된\s*다|한\s*다|되\s*고)|위반되는 것이다|위반됨을 확인한다|위배된다|"
    r"합치\s*(?:되지\s*아니(?:한다|함을\s*확인한다)|되지\s*않는다|하지\s*아니한다|하지\s*않는다|"
    r"되는 것으로 해석한다)|합치한다|위반되지\s*아니한다)|위\s*헌\s*(?:이다|임을\s*확인한다|임을\s*선언한다|으로\s*확인한다))\s*[.。,]?\s*$"
)
LIMIT = re.compile(r"(?:해석|적용|포함|보는|보지\s*아니|있는|없는|한정|한하여|한)\s*(?:하는|하지\s*않는|하지\s*아니하는|되는|한)?\s*한(?:도에서)?\s*$")
APPLY_STOP = re.compile(r"적용.{0,30}(?:중지|하지\s*아니)|중지.{0,20}적용")
APPLY_KEEP = re.compile(r"계속\s*(?:하여\s*)?적용|잠정\s*적용|까지\s*적용|효력을\s*지속한다|그때까지\s*효력")
SHARED_DIRECTIVE = re.compile(r"위\s*(?:각\s*(?:법률)?조항|(?:법률)?조항들)")
DEADLINE = re.compile(DATE + r"\s*(?:을\s*(?:입법\s*)?시한|까지|\s*이내)")
PREVIOUS_DAY = re.compile(DATE + r"\s*(?:의\s*)?전일(?:까지)?")
END_OF_MONTH = re.compile(r"(\d{4})년\s*(\d{1,2})월\s*말")
RESTRICTION = re.compile(r"(?:^|\s)(?:중|가운데|범위\s*내에서|에\s*관하여)(?:\s|$)")
COORDINATE = re.compile(
    r"(?=제\s*\d+\s*(?:조|항|호)|[가-하]목)"
    r"(?:제\s*(?P<article>\d+)\s*조(?:\s*의\s*(?P<branch>\d+))?\s*)?"
    r"(?:제\s*(?P<paragraph>\d+)\s*항\s*)?"
    r"(?:(?P<division>본문|단서|전단|후단|전문|후문)\s*)?"
    r"(?:제\s*(?P<item>\d+)\s*호(?:\s*의\s*(?P<item_branch>\d+))?\s*)?"
    r"(?:(?P<subitem>[가-하])목)?"
)
TARGET_SEP = re.compile(r"[,;]|\s+(?:및|또는|과|와)\s+|(?:내지|에서|부터)(?=\s*제\s*\d)|[~～∼]")
RANGE = re.compile(r"(?:내지|부터|에서|[~～∼])(?=\s*(?:제|$))")
AMENDMENT_TAGS = re.compile(r"<\s*(?:신설|개정|전문개정|일부개정|타법개정|이동|법률\s+제)[^>]*>")
DELETION = re.compile(r"^\s*(?:제\d+조(?:의\d+)?\s*(?:\([^)]*\))?|\d+\.\s*|[①-㊿]\s*)?삭제(?:\s|<|$)")
CONJUNCTION = re.compile(r"^(?:아울러\s+|그리고\s+|같은\s*법\s*상\s+)")
APPENDIX = re.compile(r"(?:\[\s*)?별표\s*(\d+)(?:\s*\])?")
PAIR = {"(": ")", "（": "）", "[": "]", "‘": "’", "“": "”", "\"": "\"", "'": "'", "「": "」", "『": "』"}

# Direct readings of discrepancies in the published outcome metadata.
NON_STATUTORY_ORDERS = {
    "137486": "외국인산업기술연수생의 보호 및 관리에 관한 노동부 지침 제4조, 제8조제1항, 제17조",
    "145480": "보건복지부 지침 2015년 보육사업안내 부록 2의 재외국민 제외 부분",
    "166623": "서울특별시 조례 별표의 마포구·강서구·강남구 부분. 계속적용 시한은 2021년 12월 31일.",
    "19951": "요양급여의 적용기준 및 방법에 관한 보건복지부 고시 제2010-20호의 연령 부분",
    "22836": "대통령긴급조치 제1호·제2호·제9호 전체",
    "16100": "서울광장 통행 제지 행위에 대한 위헌확인",
    "135451": "수사·재판 중 재소자용 의류 착용 조치에 대한 위헌확인",
}
INDEX_DISAGREEMENTS = {
    "15514": "법제처 화면은 한정합헌으로 분류한다. 주문은 심판대상 문구가 헌법에 위반되지 아니한다고 선고한다.",
    "135294": "DRF 전문에는 이유만 있다. 헌법재판소 원문의 주문에서 심판대상 의료법 조항의 합헌을 확인했다.",
    "145760": "DRF 전문은 비어 있다. 헌법재판소 원문의 주문에서 심판대상 민법 제1004조의 합헌을 확인했다.",
}


@dataclass(frozen=True)
class Reference:
    act: str
    article: int
    paragraph: int = 0
    item: str = ""
    subitem: str = ""
    part: str = ""
    addendum: bool = False
    appendix: str = ""


def act_key(name: str) -> str:
    return re.sub(r"[\sㆍ·・,‘’'\"「」『』]", "", unicodedata.normalize("NFC", name))


def text_key(text: str) -> str:
    # Numbering, punctuation and actual wording are retained. Amendments shown
    # as editorial tags and PDF/HTML line wrapping are outside the legal text.
    clean = AMENDMENT_TAGS.sub("", text)
    return "".join(unicodedata.normalize("NFC", clean).replace("ㆍ", "·").split())


def date_from_match(m: re.Match) -> str:
    y, mth, d = map(int, m.groups()[:3])
    return f"{y:04d}{mth:02d}{d:02d}"


def version_fields(version: str) -> dict:
    dates = list(DATE_RE.finditer(version))
    changes = []
    for index, m in enumerate(dates):
        end = dates[index + 1].start() if index + 1 < len(dates) else len(version)
        suffix = version[m.end():end]
        no = AMENDMENT_NUMBER.search(suffix)
        changes.append({"promulgated": date_from_match(m), "number": no[1] if no else None,
                        "before": bool(re.search(r"전(?:의|에|\s+것)|이전", suffix))})
    return {"description": version, "changes": changes}


def holding_clauses(order: str, indexed_outcomes: set[str]) -> list[dict]:
    text = order.translate(TRANSLATE)
    masked = outside_delimiters(text)
    boundaries = sorted({0, *(m.end() for m in SENTENCE_END.finditer(masked)),
                         *(m.end() for m in re.finditer(r"헌법에\s*위반되고\s*,", masked)), len(text)})
    clauses = []
    for start, stop in zip(boundaries, boundaries[1:]):
        sentence = text[start:stop].strip()
        conclusion = RESULT.search(sentence)
        if conclusion is None:
            continue
        phrase = conclusion[0]
        prefix = sentence[:conclusion.start()].rstrip()
        limited = LIMIT.search(prefix)
        if "합치" in phrase and re.search(r"아니|않", phrase):
            label = "헌법불합치"
        elif "합치" in phrase or "위반되지" in phrase:
            label = "한정합헌" if "한정합헌" in indexed_outcomes and (
                limited or re.search(r"해석하에|해석하는 한|부분 이외", prefix)) else None
        elif limited or ("한정위헌" in indexed_outcomes and "위헌" not in indexed_outcomes):
            label = "한정위헌"
        else:
            label = "위헌"
        if label:
            clauses.append({"outcome": label, "quote": order[start:stop].strip(), "scope": ENUMERATOR.sub("", prefix),
                            "start": start, "stop": stop})
    return clauses


def deadline_from(quote: str) -> list[str]:
    days = {date_from_match(m) for m in DEADLINE.finditer(quote)}
    for m in PREVIOUS_DAY.finditer(quote):
        day = date(*map(int, m.groups()[:3])) - timedelta(days=1)
        days.add(day.strftime("%Y%m%d"))
    for m in END_OF_MONTH.finditer(quote):
        year, month = map(int, m.groups())
        days.add(f"{year:04d}{month:02d}{monthrange(year, month)[1]:02d}")
    return sorted(days)


def outside_delimiters(scope: str) -> str:
    stack = []
    masked = []
    for ch in scope:
        if stack and ch == stack[-1]:
            stack.pop()
            masked.append("\x00")
        elif ch in PAIR:
            stack.append(PAIR[ch])
            masked.append("\x00")
        else:
            masked.append("\x00" if stack else ch)
    return "".join(masked)


def safe_split(scope: str) -> list[str]:
    # Designators inside a version, quotation or article title belong to it.
    parts = []
    start = 0
    masked = outside_delimiters(scope)
    for sep in TARGET_SEP.finditer(masked):
        leading = masked[start:sep.start()]
        if sep[0].strip() in {"및", "또는", "과", "와"} and COORDINATE.search(leading) is None:
            continue
        parts.extend((scope[start:sep.start()].strip(), sep[0].strip()))
        start = sep.end()
    return [*parts, scope[start:].strip()]


def prefix_act(prefix: str, names: dict[str, str]) -> tuple[str, str, bool]:
    prefix = CONJUNCTION.sub("", prefix.strip())
    prefix = re.sub(r"^위\s+(?=\S)", "", prefix)
    addendum = bool(re.search(r"부칙", prefix))
    prefix = re.sub(r"\s*부칙\s*(?=[(（]|$)", "", prefix)
    version = VERSION.search(prefix)
    if version:
        prefix = prefix[:version.start()].strip()
    name = re.sub(r"^(?:구\s*|같은\s*법\s*중\s*|동\s*법\s*중\s*)", "", prefix).strip(" ‘’'\"「」『』")
    key = act_key(name)
    if key in {"같은법", "같은법률", "동법", "동", "위법", "이법", "법률", "법", "조례", "시행령", "시행규칙"}:
        name = ""
    elif key in names:
        name = names[key]
    elif not (name == "헌법" or re.search(r"(?:법|법률|규칙|조례|령|규정|고시|준칙|정관|예규|협정|명령|요령|기준)$", name)):
        name = ""
    return name, version[1] if version else "", addendum


def target_parts(scope: str, names: dict[str, str], hint: str = "") -> list[tuple[Reference, str, str]]:
    subparts = safe_split(scope)
    found: list[tuple[Reference, str, str]] = []
    context: Reference | None = None
    version = ""
    restrict = False
    for index, part in enumerate(subparts[::2]):
        visible = outside_delimiters(part)
        coords = next((m for m in COORDINATE.finditer(visible) if m[0]), None)
        restricted = RESTRICTION.search(visible)
        if restricted and (coords is None or restricted.start() < coords.start()):
            name, edition, addendum = prefix_act(part[:restricted.start()], names)
            if name and addendum:
                found.append((Reference(name, 0, addendum=True), edition, part))
                continue
        if coords is None:
            name, new_version, addendum = prefix_act(re.sub(r"(?:은|는|이|가|모두|각)\s*$", "", part), names)
            if name and not restrict:
                found.append((Reference(name, 0, addendum=addendum), new_version, part))
            if re.search(r"부분|경우|적용", part):
                restrict = False
            continue
        lead = part[:coords.start()]
        name, new_version, addendum = prefix_act(lead, names)
        if restrict:
            if re.search(r"부분|경우|적용", part[coords.end():]):
                restrict = False
            continue
        if RESTRICTION.search(lead):
            continue
        if lead.strip() and not name and not re.fullmatch(r"\s*(?:같은\s*법|동\s*법|위\s*법|이\s*법|부칙|및|구)*\s*", lead):
            # A long grammatical prefix (for example an act that is merely
            # being applied by the challenged clause) needs a source reading.
            continue
        if name or addendum:
            context = None
        if new_version or name:
            version = new_version
        act = name or (context.act if context else hint)
        article = coords["article"]
        if not act or (not article and not context and not addendum):
            continue
        rest = part[coords.end():].strip()
        division = re.match(r"(본문|단서|전단|후단|전문|후문|제\s*\d+\s*문)", rest)
        appendix = APPENDIX.match(rest)
        reference = Reference(
            act,
            desig(int(article), int(coords["branch"] or 0)) if article else context.article if context else 0,
            int(coords["paragraph"]) if coords["paragraph"] else (context.paragraph if context and not article else 0),
            (coords["item"] + (f"의{coords['item_branch']}" if coords["item_branch"] else "")) if coords["item"] else "",
            coords["subitem"] or "",
            division[0] if division else coords["division"] or "",
            addendum or bool(context and context.addendum),
            appendix[1] if appendix else "",
        )
        if found and index and RANGE.search(subparts[2 * index - 1]):
            previous, _, _ = found[-1]
            for expanded in expand_range(previous, reference):
                found.append((expanded, version, part))
        found.append((reference, version, part))
        context = reference
        restrict = bool(RESTRICTION.search(rest) and not re.search(r"부분|경우|적용", rest))
    return found


def expand_range(first: Reference, last: Reference) -> list[Reference]:
    if first.act != last.act or first.addendum != last.addendum:
        return []
    if first.article == last.article and first.paragraph == last.paragraph and first.item.isdigit() and last.item.isdigit():
        return [replace(first, item=str(n)) for n in range(int(first.item) + 1, int(last.item))]
    if first.article == last.article and first.paragraph and last.paragraph and not (first.item or last.item):
        return [replace(first, paragraph=n) for n in range(first.paragraph + 1, last.paragraph)]
    if not any((first.paragraph, last.paragraph, first.item, last.item, first.article % 100, last.article % 100)):
        return [replace(first, article=n) for n in range(first.article + 100, last.article, 100)]
    return []


def law_articles(law: dict) -> dict[int, dict]:
    units = (law.get("조문") or {}).get("조문단위") if isinstance(law.get("조문"), dict) else None
    return {desig(int(u["조문번호"]), int(u.get("조문가지번호") or 0)): u for u in as_list(units)
            if u.get("조문여부") == "조문"}


def load_current() -> tuple[dict[str, dict], dict[str, str]]:
    laws = {}
    names = {}
    for path in sorted(API.glob("[0-9]*.json")):
        law = read_json(path)["법령"]
        info = law["기본정보"]
        if info["시행일자"] > REF_DATE:
            continue
        name = info["법령명_한글"]
        laws[name] = {"law": law, "articles": law_articles(law), "id": info["법령ID"]}
        for alias in (name, info.get("법령명_한자"), info.get("법령명약칭"), name.translate(TRANSLATE)):
            if alias:
                names.setdefault(act_key(alias), name)
    return laws, names


def identify_unit(articles: dict[int, dict], ref: Reference) -> dict | None:
    node = articles.get(ref.article)
    if node is None:
        return None
    if ref.paragraph:
        def paragraph_number(unit):
            symbol = unit.get("항번호", "").strip()
            enclosed = re.fullmatch(r"<(\d+)>", symbol)
            return CIRCLED.get(symbol) or (int(enclosed[1]) if enclosed else 0)

        node = next((u for u in as_list(node.get("항")) if paragraph_number(u) == ref.paragraph), None)
    if node is not None and ref.item:
        children = [*as_list(node.get("호"))]
        for paragraph in as_list(node.get("항")):
            if not paragraph.get("항번호"):
                children.extend(as_list(paragraph.get("호")))
        node = next((u for u in children if u.get("호번호", "").strip(". ") == ref.item), None)
    if node is not None and ref.subitem:
        node = next((u for u in as_list(node.get("목")) if u.get("목번호", "").strip(". ") == ref.subitem), None)
    return node


def unit_text(node: dict | None) -> list[str]:
    if not node:
        return []
    return [s for s in texts(node) if s] + [s for p in as_list(node.get("항")) for s in unit_text(p)]


def source_outcomes(entry: dict) -> set[str]:
    labels = {*entry.get("law_go_kr_outcomes", []), *(r["outcome"] for r in entry.get("ledger", []))}
    for value in entry.get("court_outcomes", []):
        labels.update(re.findall(r"한정위헌|한정합헌|헌법불합치|헌법불일치|(?<!한정)위헌", value))
    if "헌법불일치" in labels:
        labels.remove("헌법불일치")
        labels.add("헌법불합치")
    return labels


def load_decision(identifier: str, court_only: bool, fallback: str = "") -> tuple[str, str, str, str, str]:
    if court_only or fallback:
        doc_id = fallback or identifier
        source = read_json(CACHE / "court_decisions" / f"{doc_id}.json")["returnObject"]["00"]
        return (source["eventNo"], source["date"], source["eventName"], source["content"],
                f"https://isearch.ccourt.go.kr/view.do?idx=00&docId={source.get('docId') or doc_id}")
    source = read_json(CACHE / "decisions" / f"{identifier}.json")["DetcService"]
    return (source["사건번호"], decision_date(source["종국일자"]), source["사건명"], source.get("전문", ""),
            f"https://www.law.go.kr/LSW/detcInfoP.do?detcSeq={identifier}")


def append_target(targets: dict, ref: Reference, version: str, scope: str, label: str, source: str) -> None:
    fields = version_fields(version)
    version_key = tuple((c["promulgated"], c["number"], c["before"]) for c in fields["changes"])
    key = (ref, version_key, label)
    item = targets.setdefault(key, {"target": asdict(ref), "act_version": fields, "scope": scope, "outcome": label,
                                   "sources": [], "order_clause": None})
    if source not in item["sources"]:
        item["sources"].append(source)


def extract_decision(identifier: str, item: dict, court_only: bool, names: dict[str, str]) -> dict:
    fallback = item.get("order_fallback", "")
    case, day, title, raw, link = load_decision(identifier, court_only, fallback)
    labels = source_outcomes(item)
    aliases = list(dict.fromkeys([*case_numbers(case), *item.get("court_cases", []), *item.get("cases", [])]))
    order = extract_order(raw)
    clauses = holding_clauses(order, labels)
    referenced = {}
    for i, clause in enumerate(clauses):
        limit = clauses[i + 1]["start"] if i + 1 < len(clauses) else len(order)
        directive = order[clause["stop"]:limit].strip()
        clause["directive"] = directive
        clause["deadlines"] = deadline_from(directive)
        clause["application"] = "적용중지" if APPLY_STOP.search(directive) else "계속적용" if APPLY_KEEP.search(directive) else None
        for ref, version, scope in target_parts(clause["scope"], names):
            append_target(referenced, ref, version, scope, clause["outcome"], "order")
    for i, clause in enumerate(clauses):
        if clause["outcome"] != "헌법불합치" or not SHARED_DIRECTIVE.search(clause["directive"]):
            continue
        for earlier in reversed(clauses[:i]):
            if earlier["outcome"] != "헌법불합치" or earlier["application"] or earlier["deadlines"]:
                break
            for field in ("application", "deadlines", "directive"):
                earlier[field] = clause[field]
    hints = {r.act for r, _, _ in referenced}
    ledger = []
    for row in item.get("ledger", []):
        # The Court's statute-specific index records statutory outcomes, unlike
        # the public decision list which can label an annulled act '위헌'.
        scope = row["provision"].translate(TRANSLATE)
        hint = next(iter(hints)) if len(hints) == 1 else ""
        parsed = target_parts(scope, names, hint)
        if not parsed and identifier == "31753":
            parsed = [(ref, target["act_version"]["description"], scope)
                      for (ref, _, label), target in referenced.items() if ref.paragraph == 4 and label == row["outcome"]]
        if not parsed and identifier == "164335":
            # The ledger gives the continuation of each part in a separate cell.
            # These references are qualifiers of Article 16-3(1) in the order.
            qualifier = "제13조 제2항 제1호" if "제1호" in scope else "제13조 제2항 제3호"
            edition = next((c["scope"] for c in clauses if qualifier in c["scope"]), "")
            parsed = [(ref, version, scope) for ref, version, _ in target_parts(edition, names) if ref.article == 1603]
        ledger.append({**row, "parsed_targets": [asdict(ref) for ref, _, _ in parsed]})
        for ref, version, part in parsed:
            if not version:
                existing = [t for (r, _, label), t in referenced.items() if r == ref and label == row["outcome"]]
                if len(existing) == 1:
                    version = existing[0]["act_version"]["description"]
            append_target(referenced, ref, version, part, row["outcome"], "court_statute_index")
            hints.add(ref.act)

    for key, entry in list(referenced.items()):
        label = entry["outcome"]
        ref, version_key, _ = key
        limited = referenced.get((ref, version_key, "한정위헌"))
        if label == "위헌" and entry["sources"] == ["order"] and limited and "court_statute_index" in limited["sources"]:
            del referenced[key]
            continue
        ready = [c for c in clauses if c["outcome"] == label]
        match = next((c for c in ready if any(r == ref and v == entry["act_version"]["description"]
                                             for r, v, _ in target_parts(c["scope"], names))), None)
        if not match and len(ready) == 1:
            match = ready[0]
        if match:
            entry["order_clause"] = match["quote"]
        if label == "헌법불합치":
            entry["application"] = match["application"] if match else None
            entry["amendment_deadlines"] = match["deadlines"] if match else []
            if match and (match["application"] or match["deadlines"]):
                entry["application_order"] = match["directive"]

    return {"id": identifier, "case_number": case, "case_aliases": aliases, "decision_date": day,
            "title": title, "url": link, "source": "court" if court_only else "drf", "source_outcomes": sorted(labels),
            "order_fallback": fallback or None,
            "order": order, "order_outcomes": sorted({c["outcome"] for c in clauses}),
            "ledger_entries": ledger, "holdings": list(referenced.values()),
            **({"other_instrument_or_action": NON_STATUTORY_ORDERS[identifier]} if identifier in NON_STATUTORY_ORDERS else {}),
            **({"catalog_disagreement": INDEX_DISAGREEMENTS[identifier]} if identifier in INDEX_DISAGREEMENTS else {})}


def flatten(value) -> list[str]:
    if isinstance(value, str):
        return [value]
    return [s for item in as_list(value) for s in flatten(item)]


def supplementary_text(law: dict, ref: Reference, changes: list[dict]) -> list[str]:
    if ref.appendix:
        unit = (law.get("별표") or {}).get("별표단위")
        return [s for a in as_list(unit) if a.get("별표번호", "").lstrip("0") == ref.appendix
                and a.get("별표구분") == "별표" for s in flatten(a.get("별표내용"))]
    if not changes:
        return []
    unit = (law.get("부칙") or {}).get("부칙단위")
    for a in as_list(unit):
        if a.get("부칙공포일자") != changes[0]["promulgated"]:
            continue
        if not ref.article:
            pieces = flatten(a.get("부칙내용"))
            if ref.paragraph:
                return [s for s in pieces if CIRCLED.get(s.lstrip()[:1]) == ref.paragraph]
            return pieces
        selected = []
        active = False
        n, branch = divmod(ref.article, 100)
        number = rf"제\s*{n}\s*조" + (rf"\s*의\s*{branch}\b" if branch else r"(?!\s*의\s*\d)")
        for s in flatten(a.get("부칙내용")):
            if re.match(r"^\s*제\s*\d+\s*조", s):
                active = bool(re.match(r"^\s*" + number, s))
            if active:
                selected.append(s)
        if selected:
            return selected
    return []


def reference_text(law: dict, articles: dict, ref: Reference, changes: list[dict]) -> list[str]:
    if ref.addendum or ref.appendix:
        return supplementary_text(law, ref, changes)
    if not ref.article:
        return [s for unit in articles.values() for s in unit_text(unit)]
    node = identify_unit(articles, ref)
    return unit_text(node)


def same_text(first: list[str], second: list[str]) -> bool:
    return bool(first and second) and text_key("".join(first)) == text_key("".join(second))


class History:
    def __init__(self, client: Client) -> None:
        self.client = client

    @lru_cache(maxsize=None)
    def timeline(self, act: str) -> tuple[dict, ...]:
        rows = []
        for page in range(1, 31):
            try:
                found = self.client.history_page(act, page)
            except FileNotFoundError:
                return ()
            rows.extend(r for r in found if r["kind"] in {"법률", "헌법"} and act_key(r["name"]) == act_key(act)
                        and r["promulgated"] and r["effective"] and r["number"])
            if len(found) < 100:
                return tuple(sorted(rows, key=lambda r: (r["effective"], r["promulgated"], int(r["number"]))))
        raise ValueError(f"Law history exceeds 30 pages: {act}")

    @lru_cache(maxsize=24)
    def version(self, mst: str, effective: str) -> tuple[dict, dict] | None:
        try:
            doc = self.client.law_version(mst, effective)
        except FileNotFoundError:
            return None
        return doc, law_articles(doc)

    def get(self, row: dict | None, law: dict, articles: dict, ref: Reference, changes: list[dict]) -> list[str]:
        if row is None:
            return []
        meta = law["기본정보"]
        if (row["effective"], row["promulgated"], row["number"]) == (
            meta["시행일자"], meta["공포일자"], meta["공포번호"].lstrip("0")
        ):
            return reference_text(law, articles, ref, changes)
        version = self.version(row["mst"], row["effective"])
        if version:
            doc, units = version
            got = doc["기본정보"]
            if (got["법령ID"], got["공포일자"], got["공포번호"].lstrip("0")) == (
                meta["법령ID"], row["promulgated"], row["number"]
            ):
                return reference_text(doc, units, ref, changes)
        return []

    def resolve_names(self, acts: list[str], current: dict) -> dict:
        by_id = {entry["id"]: entry for entry in current.values()}
        resolved = dict(current)
        for name in acts:
            if name in current:
                continue
            old = applicable_version(self.timeline(name), REF_DATE)
            if not old:
                continue
            doc = self.version(old["mst"], old["effective"])
            if doc and (law_id := doc[0]["기본정보"]["법령ID"]) in by_id:
                resolved[name] = by_id[law_id]
        return resolved

    @lru_cache(maxsize=None)
    def lineage(self, cited_name: str, current_name: str) -> tuple[dict, ...]:
        if cited_name == current_name:
            return self.timeline(cited_name)
        rows = {r["mst"]: r for act in (cited_name, current_name) for r in self.timeline(act)}
        return tuple(sorted(rows.values(), key=lambda r: (r["effective"], r["promulgated"], int(r["number"]))))

    @lru_cache(maxsize=None)
    def by_amendment(self, promulgated: str, number: str) -> tuple[dict, ...]:
        try:
            rows = self.client.history_page("", 1, promulgated=promulgated, number=number)
        except FileNotFoundError:
            return ()
        return tuple(r for r in rows if r["promulgated"] == promulgated and r["number"] == number.lstrip("0")
                     and r["kind"] == "법률" and r["effective"])

    def cited(self, act: str, current_name: str, changes: list[dict], day: str) -> dict | None:
        timeline = self.lineage(act, current_name)
        selected = cited_version(timeline, changes, day)
        lower = lower_bound(changes)
        if selected or not lower or not lower["number"]:
            return selected
        rows = self.by_amendment(lower["promulgated"], lower["number"])
        matching = [r for r in rows if act_key(r["name"]) in {act_key(act), act_key(current_name)}]
        usable = matching or (list(rows) if len({r["name"] for r in rows}) == 1 else [])
        return cited_version(tuple(sorted(usable, key=lambda r: r["effective"])), changes, day)


def applicable_version(timeline: tuple[dict, ...], date: str) -> dict | None:
    return next((r for r in reversed(timeline) if r["effective"] <= date and r["promulgated"] <= date), None)


def lower_bound(changes: list[dict]) -> dict | None:
    return next((c for c in reversed(changes) if not c["before"]), None)


def cited_version(timeline: tuple[dict, ...], changes: list[dict], day: str) -> dict | None:
    if not changes:
        return applicable_version(timeline, day)
    lower = lower_bound(changes)
    upper = next((c for c in changes if c["before"]), None)
    if not lower:
        return next((r for r in reversed(timeline) if r["promulgated"] < upper["promulgated"]
                     and r["effective"] <= day), None)
    exact = [r for r in timeline if r["promulgated"] == lower["promulgated"]
             and (not lower["number"] or r["number"] == lower["number"].lstrip("0"))]
    return next((r for r in reversed(exact) if r["effective"] <= day), exact[0] if exact else None)


def annotation_for(articles: dict, ref: Reference, aliases: list[str]) -> str:
    raw = articles.get(ref.article, {}).get("조문참고자료") or ""
    return raw if set(case_numbers(raw)).intersection(aliases) else ""


def compare(decision: dict, holding: dict, current: dict, history: History) -> dict:
    ref = Reference(**holding["target"])
    if ref.act not in current:
        return {"status": "act_outside_current_snapshot"}

    entry = current[ref.act]
    law, articles = entry["law"], entry["articles"]
    changes = holding["act_version"]["changes"]
    now = reference_text(law, articles, ref, changes)
    current_name = law["기본정보"]["법령명_한글"]
    comparison = {"law_id": entry["id"], "current_act": current_name,
                  "snapshot_promulgated": law["기본정보"]["공포일자"], "snapshot_text": now}
    if holding["outcome"].startswith("한정"):
        return {**comparison, "status": "limited_interpretation"}
    if not decision["decision_date"]:
        return {**comparison, "status": "decision_date_unavailable"}

    timeline = history.lineage(ref.act, current_name)
    cited = history.cited(ref.act, current_name, changes, decision["decision_date"])
    at_decision = applicable_version(timeline, decision["decision_date"])
    latest = applicable_version(timeline, REF_DATE)
    challenged = history.get(cited, law, articles, ref, changes)
    decision_text = history.get(at_decision, law, articles, ref, changes)
    asof = history.get(latest, law, articles, ref, changes)
    annotation = annotation_for(articles, ref, decision["case_aliases"])
    comparison.update({"cited_version": cited, "decision_date_version": at_decision, "reference_date_version": latest,
                       "cited_text": challenged, "decision_date_text_matches": same_text(challenged, decision_text),
                       "reference_date_text_matches": same_text(challenged, asof)})
    if annotation:
        comparison["snapshot_decision_annotation"] = annotation
    if latest and not same_text(now, asof):
        comparison["reference_date_text"] = asof

    if now and DELETION.match(now[0]):
        return {**comparison, "status": "deleted"}
    if not now:
        return {**comparison, "status": "unit_absent_in_snapshot"}
    if holding["outcome"] == "헌법불합치":
        deadlines = holding["amendment_deadlines"]
        if not deadlines:
            return {**comparison, "status": "no_explicit_deadline"}
        if max(deadlines) >= REF_DATE:
            return {**comparison, "status": "deadline_open"}

    if same_text(challenged, now):
        return {**comparison, "status": "same_text"}
    if annotation or any(text_key(phrase) in text_key("".join(now))
                         and text_key(phrase) in text_key("".join(challenged))
                         for phrase in re.findall(r"[‘“\"]([^’”\"]{5,})[’”\"]", holding["scope"])):
        return {**comparison, "status": "scoped_text_or_annotation"}
    if challenged:
        status = "amended_after_decision" if same_text(challenged, decision_text) else "different_wording"
        return {**comparison, "status": status}
    return {**comparison, "status": "historical_text_unresolved"}


def cache_versions(pool: ThreadPoolExecutor, history: History, versions: set[tuple[str, str]], label: str) -> None:
    def fetch(key):
        history.client.law_version(*key)

    for complete, _ in enumerate(pool.map(fetch, sorted(versions)), 1):
        if complete % 50 == 0 or complete == len(versions):
            print(f"{label}: {complete}/{len(versions)}", flush=True)


def check_revisions(pool: ThreadPoolExecutor, history: History, current: dict, targets: list, online: bool) -> None:
    tasks = []
    needed = set()
    for decision, h in targets:
        ref = Reference(**h["target"])
        law = current[ref.act]["law"]
        info = law["기본정보"]
        possible = history.lineage(ref.act, info["법령명_한글"])
        rows = [r for r in possible if r["promulgated"] <= REF_DATE
                and (r["effective"] > decision["decision_date"] or r["promulgated"] > decision["decision_date"])]
        tasks.append((ref, h, rows))
        needed.update((r["mst"], r["effective"]) for r in rows
                      if (r["promulgated"], r["effective"], r["number"]) != (
                          info["공포일자"], info["시행일자"], info["공포번호"].lstrip("0")))
    if online:
        cache_versions(pool, history, needed, "Post-decision law versions")
    for ref, h, rows in tasks:
        law, articles = current[ref.act]["law"], current[ref.act]["articles"]
        comparison = h["comparison"]
        changes = h["act_version"]["changes"]
        now = comparison["snapshot_text"]
        divergent = []
        scheduled = []
        unavailable = []
        for row in rows:
            actual = history.get(row, law, articles, ref, changes)
            if not actual and not (ref.addendum or ref.appendix or history.version(row["mst"], row["effective"])):
                unavailable.append(row["mst"])
            elif not same_text(now, actual):
                changes_in_force = divergent if row["effective"] <= REF_DATE else scheduled
                changes_in_force.append({**row, "text": actual})
        comparison["post_decision_versions_checked"] = len(rows) - len(unavailable)
        comparison["post_decision_different_text"] = divergent
        if scheduled:
            comparison["promulgated_pending_versions"] = scheduled
        if unavailable:
            comparison["post_decision_versions_unavailable"] = unavailable


def build(history: History, online: bool) -> dict:
    current, names = load_current()
    index = read_json(CACHE / "index.json")
    selected = read_json(CACHE / "selection.json")
    decisions = [extract_decision(serial, item, group == "court_only", names)
                 for group in ("decisions", "court_only") for serial, item in selected[group].items()]
    decisions.sort(key=lambda d: (d["decision_date"], d["case_number"], d["id"]))
    seen_orders = {}
    for d in decisions:
        signature = text_key(d["order"].translate(QUOTE_STYLE))
        keys = [(d["decision_date"], case, signature) for case in d["case_aliases"]]
        if signature:
            for key in keys:
                first_id = seen_orders.setdefault(key, d["id"])
                if first_id != d["id"]:
                    d["duplicate_of"] = first_id

    acts = sorted({h["target"]["act"] for d in decisions for h in d["holdings"]
                   if h["target"]["act"] in current or h["target"]["act"].endswith(("법", "법률"))})
    with ThreadPoolExecutor(max_workers=4) as pool:
        if online:
            for completed, _ in enumerate(pool.map(history.timeline, acts), 1):
                if completed % 50 == 0 or completed == len(acts):
                    print(f"Law histories: {completed}/{len(acts)}", flush=True)
            old = [applicable_version(history.timeline(act), REF_DATE) for act in acts if act not in current]
            cache_versions(pool, history, {(r["mst"], r["effective"]) for r in old if r}, "Former-title law versions")
        current = history.resolve_names(acts, current)
        if online:
            versions = set()
            for d in decisions:
                for h in d["holdings"]:
                    act = h["target"]["act"]
                    if act not in current or h["outcome"].startswith("한정"):
                        continue
                    meta = current[act]["law"]["기본정보"]
                    timeline = history.lineage(act, meta["법령명_한글"])
                    local = (meta["시행일자"], meta["공포일자"], meta["공포번호"].lstrip("0"))
                    for row in (history.cited(act, meta["법령명_한글"], h["act_version"]["changes"], d["decision_date"]),
                                applicable_version(timeline, d["decision_date"]), applicable_version(timeline, REF_DATE)):
                        if row and (row["effective"], row["promulgated"], row["number"]) != local:
                            versions.add((row["mst"], row["effective"]))

            cache_versions(pool, history, versions, "Historical texts")

        candidates = []
        pending_readings = []
        statuses: Counter = Counter()
        for d in decisions:
            for i, h in enumerate(d["holdings"], 1):
                c = compare(d, h, current, history)
                h["comparison"] = c
                statuses[c["status"]] += 1
                if c["status"] in {"same_text", "scoped_text_or_annotation"}:
                    pending_readings.append((d, h))
                    candidates.append({"id": f"CC-{d['id']}-{i:02d}", "family": "outdated", "kind": "heldUnconstitutional",
                                       "decision_id": d["id"], "holding_index": i, "case_number": d["case_number"],
                                       "decision_date": d["decision_date"], "target": h["target"], "outcome": h["outcome"],
                                       "law_id": c["law_id"], "assessment": c["status"]})
        check_revisions(pool, history, current, pending_readings, online)

    sanity = [h for d in decisions if "2009헌바17" in d["case_aliases"] for h in d["holdings"]
              if h["target"]["act"] == "형법" and h["target"]["article"] == 24100]
    if not sanity or not all(h["comparison"]["status"] == "deleted" for h in sanity):
        raise ValueError("Adultery sanity check failed (2009헌바17, Criminal Act Article 241)")
    distinct = [d for d in decisions if not d.get("duplicate_of")]
    outcome_counts = Counter(label for d in distinct for label in {h["outcome"] for h in d["holdings"]})
    order_counts = Counter(label for d in distinct for label in d["order_outcomes"])
    applications = Counter(mode for d in distinct for mode in {
        h["application"] or "주문에 명시되지 않음" for h in d["holdings"] if h["outcome"] == "헌법불합치"
    })
    return {"as_of": REF_DATE, "inventory": {"drf_total": len(index), "drf_bodies_read": len(selected["decisions"]),
            "drf_index_dates_missing": selected["drf_index_dates_missing"], "court_only_bodies": len(selected["court_only"]),
            "court_order_replacements": sum(bool(d["order_fallback"]) for d in decisions), "distinct_orders": len(distinct),
            "court_catalog_total": selected["court_catalog_total"], "court_ledger_rows": selected["court_ledger_total"],
            "unmatched_ledger": selected["unmatched_ledger"], "sources": [OUTCOME_SITE, COURT_CATALOG, COURT_STATISTICS]},
            "counts": {"decisions_by_statutory_outcome": dict(outcome_counts), "decisions_by_order_outcome": dict(order_counts),
                       "incompatibility_decisions_by_application": dict(applications),
                       "holdings_by_comparison": dict(statuses), "candidates": len(candidates)},
            "sanity_check": {"case_number": "2009헌바17", "act": "형법", "article": 24100,
                             "status": "deleted", "deleted_on": "20160106", "law_number": "13719",
                             "current_quote": "제241조 삭제 <2016.1.6>"},
            "decisions": decisions, "candidates": candidates}


def validate(result: dict) -> None:
    index = read_json(CACHE / "index.json")
    inventory = {row[DECISION_ID] for row in index}
    if len(index) != len(inventory) or len(index) != result["inventory"]["drf_total"]:
        raise ValueError("Decision inventory count or uniqueness mismatch")
    selection = read_json(CACHE / "selection.json")
    decisions = {d["id"]: d for d in result["decisions"]}
    if set(decisions) != set(selection["decisions"]) | set(selection["court_only"]) or selection["unmatched_ledger"]:
        raise ValueError("The outcome index and parsed decision inventory differ")
    for decision in decisions.values():
        raw = load_decision(decision["id"], decision["source"] == "court", decision["order_fallback"] or "")[3]
        if decision["order"] != extract_order(raw):
            raise ValueError(f"Order extraction mismatch: {decision['id']}")
        if not decision["order"] and not decision.get("catalog_disagreement"):
            raise ValueError(f"Unresolved missing order: {decision['id']}")
        for holding in decision["holdings"]:
            for key in ("order_clause", "application_order"):
                if (quote := holding.get(key)) and quote not in decision["order"]:
                    raise ValueError(f"Holding or application quote mismatch: {decision['id']}")

    sanity = result["sanity_check"]
    criminal = read_json(API / "001692.json")["법령"]
    if sanity["current_quote"] not in unit_text(law_articles(criminal).get(sanity["article"])):
        raise ValueError("The deletion check does not match the Criminal Act")

    readings = read_json(READINGS)
    if readings["as_of"] != result["as_of"]:
        raise ValueError("Reference date mismatch")
    verdicts = {r["id"]: r for r in readings["readings"]}
    if len(verdicts) != len(readings["readings"]) or set(verdicts) != {c["id"] for c in result["candidates"]}:
        raise ValueError("First-reading IDs do not match the candidates exactly")
    if Counter(v["grade"] for v in verdicts.values()) != readings["counts"]:
        raise ValueError("First-reading counts do not match the verdicts")
    for candidate in result["candidates"]:
        verdict = verdicts[candidate["id"]]
        decision = decisions[candidate["decision_id"]]
        holding = decision["holdings"][candidate["holding_index"] - 1]
        raw = load_decision(decision["id"], decision["source"] == "court", decision["order_fallback"] or "")[3]
        comparison = holding["comparison"]
        if (verdict["grade"] not in {"probable", "excluded"} or verdict["basis"] != "reading"
                or not re.search(r"[가-힣]", verdict["note"])):
            raise ValueError(f"Invalid first reading: {candidate['id']}")
        quote = verdict["order_quote"]
        if not quote or quote not in decision["order"] or quote not in raw:
            raise ValueError(f"Order quote mismatch: {candidate['id']}")
        ref = Reference(**candidate["target"])
        if ((ref.act == sanity["act"] and ref.article == sanity["article"]) or holding["outcome"].startswith("한정")
                or (holding["outcome"] == "헌법불합치" and not (holding["amendment_deadlines"]
                    and max(holding["amendment_deadlines"]) < REF_DATE))):
            raise ValueError(f"Candidate outside the review criteria: {candidate['id']}")
        law = read_json(API / f"{candidate['law_id']}.json")["법령"]
        current = reference_text(law, law_articles(law), ref, holding["act_version"]["changes"])
        if source := verdict.get("current_version"):
            if not any(verdict["snapshot_quote"] in unit for unit in current):
                raise ValueError(f"Snapshot quote mismatch: {candidate['id']}")
            law = read_json(CACHE / "versions" / f"{source['mst']}-{source['effective']}.json")["법령"]
            info = law["기본정보"]
            if info["법령ID"] != candidate["law_id"] or info["공포번호"].lstrip("0") != source["number"]:
                raise ValueError(f"Mismatched current law version: {candidate['id']}")
            current = reference_text(law, law_articles(law), ref, holding["act_version"]["changes"])
        quote = verdict["current_quote"]
        if not quote or not any(quote in unit for unit in current):
            raise ValueError(f"Current provision quote mismatch: {candidate['id']}")
        if verdict["grade"] == "probable" and not (comparison["cited_text"] and comparison["reference_date_version"]):
            raise ValueError(f"Missing law history for first-reading retention: {candidate['id']}")

    manual_checks = {(v["decision_id"], v["holding_index"]): v for v in readings["historical_wording_checks"]}
    unknown = {(d["id"], i): h for d in decisions.values() for i, h in enumerate(d["holdings"], 1)
               if h["comparison"]["status"] == "historical_text_unresolved"}
    if set(manual_checks) != set(unknown):
        raise ValueError("Missing first reading for a historical API text gap")
    for key, holding in unknown.items():
        check = manual_checks[key]
        if (check["target"] != holding["target"] or check["grade"] != "excluded"
                or not check["order_quote"] or check["order_quote"] not in decisions[key[0]]["order"]
                or not check["current_quote"]
                or not any(check["current_quote"] in s for s in holding["comparison"]["snapshot_text"])):
            raise ValueError(f"Invalid historical wording check: {key}")
    print(f"Verified {len(inventory)} index rows, {len(decisions)} orders, {len(verdicts)} first readings, "
          f"and {len(manual_checks)} manual history checks")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fetch-history", action="store_true")
    parser.add_argument("--validate", action="store_true")
    args = parser.parse_args()
    if args.validate:
        validate(read_json(OUTPUT))
        return
    history = History(Client(offline=not args.fetch_history))
    result = build(history, args.fetch_history)
    write_json(OUTPUT, result)
    print(json.dumps(result["counts"], ensure_ascii=False))


if __name__ == "__main__":
    main()
