"""Queue mechanical text checks against the 2026-12-10 law.go.kr snapshot.

Run without arguments to regenerate both candidate files and the Lean count checks.
Use --validate to verify those files and all recorded first readings against the source.
"""

from __future__ import annotations

import argparse
import json
import re
from calendar import monthrange
from collections import Counter
from dataclasses import dataclass, replace
from datetime import date
from decimal import Decimal
from fractions import Fraction
from hashlib import sha256

from krlaw import CIRCLED, RESULTS, ROOT, desig, desig_str
from law_api import API, ART_DELETED


REF_DATE = date(2026, 12, 10)
REF_DATE_KEY = REF_DATE.strftime("%Y%m%d")
ACT_FILE = "[0-9]" * 6 + ".json"
CANDIDATES = RESULTS / "candidates"
READING = RESULTS / "verify" / "text_reading.json"
FIGURES_LEAN = ROOT / "KrLaw" / "Gen" / "Figures.lean"
PARA_MARK = rf"(?:[{''.join(CIRCLED)}]|<[0-9]+>)"
ITEM_MARK = r"[0-9]{1,3}(?:의[0-9]+)?\."
SUBITEM_MARK = r"[가-힣]+\."
ADD_ARTICLE = re.compile(r"^\s*(제([0-9]+)조(?:의([0-9]+))?)(?=\s|\(|$)\s*(?:\(([^()]*)\))?")
ADD_PARAGRAPH = re.compile(rf"\s*({PARA_MARK})\s*(?:\(([^()]*)\))?")
ADD_ITEM = re.compile(rf"^\s*({ITEM_MARK})\s*")
ADD_SUBITEM = re.compile(rf"^\s*({SUBITEM_MARK})\s+")
ADD_HEADER = re.compile(r"^\s*부\s*칙(?=\s|\(|<|$)")
DELETED = re.compile(r"^삭제(?=\s|<|$)")


@dataclass(frozen=True)
class Clause:
    path: tuple[str | int, ...]
    text: str
    citing_art: str
    art: int | None
    para: int = 0
    heading: str = ""
    promulgation: str = ""
    promulgated: str = ""
    children: tuple[str, ...] = ()
    items: tuple[str, ...] = ()


def iter_acts():
    """Use canonical ID files, including the Constitution, and skip history and the index."""
    for path in sorted(API.glob(ACT_FILE)):
        law = json.loads(path.read_text(encoding="utf-8"))["법령"]
        info = law["기본정보"]
        if info["법령ID"] != path.stem:
            raise ValueError(f"Act ID does not match {path.name}")
        if info["시행일자"] > REF_DATE_KEY:
            raise ValueError(f"{path.name} is newer than REF_DATE")
        yield path.stem, law


def entries(node, path, key):
    """Retain array indices for both singleton objects and lists in DRF JSON."""
    data = node.get(key)
    if isinstance(data, list):
        for index, child in enumerate(data):
            yield (*path, key, index), child
    elif isinstance(data, dict):
        yield (*path, key), data


def paragraph_number(marker):
    if marker in CIRCLED:
        return CIRCLED[marker]
    return int(marker[1:-1]) if re.fullmatch(r"<[0-9]+>", marker) else 0


def live_text(node, kind):
    raw = node.get(f"{kind}내용", "")
    if isinstance(raw, list):
        raw = next((value for _, value in string_leaves(raw, ())), "")
    marker = node.get(f"{kind}번호", "").strip()
    body = raw.strip().removeprefix(marker).strip()
    return raw if body and not DELETED.match(body) else ""


def list_items(items):
    return tuple(node["호번호"].strip() for _, node in items if live_text(node, "호"))


def list_texts(nodes, kind):
    return tuple(raw for _, node in nodes if (raw := live_text(node, kind)))


def item_designation(marker):
    main, _, branch = marker.strip().removesuffix(".").partition("의")
    return f"제{main}호" + (f"의{branch}" if branch else "")


def iter_items(items, owner):
    for path, item in items:
        raw = live_text(item, "호")
        if not raw:
            continue
        label = owner.citing_art + item_designation(item["호번호"])
        children = list(entries(item, path, "목"))
        yield replace(owner, path=(*path, "호내용"), text=raw, citing_art=label,
                      children=list_texts(children, "목"), items=())
        for subpath, subitem in children:
            if not live_text(subitem, "목"):
                continue
            sublabel = f"{label}{subitem['목번호'].strip().removesuffix('.')}목"
            for leaf_path, subtext in string_leaves(subitem["목내용"], (*subpath, "목내용")):
                yield replace(owner, path=leaf_path, text=subtext, citing_art=sublabel, children=(), items=())


def iter_articles(law):
    for path, node in entries(law.get("조문") or {}, ("조문",), "조문단위"):
        if node.get("조문여부") != "조문":
            continue
        raw = node["조문내용"]
        if ART_DELETED.match(raw.strip()):
            continue
        if node.get("조문시행일자", "") > REF_DATE_KEY:
            continue
        branch = node.get("조문가지번호")
        art = desig(int(node["조문번호"]), int(branch) if branch else None)
        label = desig_str(art)
        paragraphs = list(entries(node, path, "항"))
        direct_items = list(entries(node, path, "호"))
        # A 호 list directly under an unnumbered article can be wrapped in an empty 항.
        for ppath, paragraph in paragraphs:
            if not (paragraph.get("항번호") or paragraph.get("항내용")):
                direct_items.extend(entries(paragraph, ppath, "호"))
        owner = Clause((*path, "조문내용"), raw, label, art, heading=node.get("조문제목", ""),
                       children=list_texts(direct_items, "호") or list_texts(paragraphs, "항"),
                       items=list_items(direct_items))
        if raw.strip():
            yield owner
        yield from iter_items(direct_items, owner)
        for ppath, paragraph in paragraphs:
            raw = live_text(paragraph, "항")
            if not raw:
                continue
            para = paragraph_number(paragraph.get("항번호", "").strip())
            plabel = f"{label}제{para}항" if para else label
            items = list(entries(paragraph, ppath, "호"))
            owner = Clause((*ppath, "항내용"), raw, plabel, art, para, owner.heading,
                           children=list_texts(items, "호"), items=list_items(items))
            yield owner
            yield from iter_items(items, owner)


def string_leaves(value, path):
    if isinstance(value, str):
        yield path, value
    elif isinstance(value, list):
        for i, child in enumerate(value):
            yield from string_leaves(child, (*path, i))


def iter_addenda(law):
    for path, node in entries(law.get("부칙") or {}, ("부칙",), "부칙단위"):
        number = node["부칙공포번호"]
        published = node["부칙공포일자"]
        if published > REF_DATE_KEY:
            continue
        prefix = f"부칙 제{int(number)}호"
        art, para, article_heading, heading = None, 0, "", ""
        clauses = []
        lead = None
        children, items = [], []
        source = node["부칙내용"]
        for text_path, raw in string_leaves(source, (*path, "부칙내용")):
            if not raw.strip() or ADD_HEADER.match(raw):
                continue
            art_match = ADD_ARTICLE.match(raw)
            start = 0
            if art_match:
                _, main, branch, article_heading = art_match.groups()
                art = desig(int(main), int(branch) if branch else None)
                para = 0
                article_heading = article_heading or ""
                heading = article_heading
                start = art_match.end()
            if para_match := ADD_PARAGRAPH.match(raw, start):
                para = paragraph_number(para_match[1])
                heading = para_match[2] or article_heading
            label = prefix + (f" {desig_str(art)}" if art else "")
            if para:
                label += f"제{para}항"
            item = ADD_ITEM.match(raw) if not art_match and not para_match else None
            if item:
                label += item_designation(item[1])
                if lead is not None and not DELETED.match(raw[item.end():]):
                    children.append(raw)
                    items.append(item[1])
            elif not ADD_SUBITEM.match(raw):
                if lead is not None and items:
                    clauses[lead] = replace(clauses[lead], children=tuple(children), items=tuple(items))
                lead = len(clauses)
                children, items = [], []
            clauses.append(Clause(text_path, raw, label, art, para, heading, number, published))
        if lead is not None and items:
            clauses[lead] = replace(clauses[lead], children=tuple(children), items=tuple(items))
        yield from clauses


def iter_clauses(law):
    yield from iter_articles(law)
    yield from iter_addenda(law)
    # The API also carries text for some annexes. Visit the text fields only.
    for path, node in entries(law.get("별표") or {}, ("별표",), "별표단위"):
        number = int(node["별표번호"])
        branch = int(node.get("별표가지번호") or "0")
        label = f"별표 {number}" if number else "별표"
        if branch:
            label += f"의{branch}"
        for leaf_path, raw in string_leaves(node.get("별표내용"), (*path, "별표내용")):
            if raw.strip():
                yield Clause(leaf_path, raw, label, None, heading=node.get("별표제목", ""))


def collect_hits(act_id, title, clause, check, hits):
    expired = check == "fixedDeadline"
    rows = []
    seen = Counter()
    for start, end, evidence in hits:
        if not 0 <= start < end <= len(clause.text):
            raise ValueError(f"Invalid span for {act_id} {clause.citing_art} ({check})")
        quote = clause.text[start:end]
        # Use source wording and designation so unrelated new matches do not renumber reviews.
        key = [act_id, clause.citing_art, check, quote, evidence]
        encoded = json.dumps(key, sort_keys=True, ensure_ascii=False)
        seen[encoded] += 1
        if seen[encoded] > 1:
            encoded += f"#{seen[encoded]}"
        digest = sha256(encoded.encode()).hexdigest()[:16]
        row = dict(id=f"{'E' if expired else 'F'}{digest}",
                   family="outdated" if expired else "wording", kind="expired" if expired else "figureSlip",
                   check=check, basis="mechanical", grade="candidate", act_id=act_id, citing=title,
                   citing_art=clause.citing_art, art=clause.art, para=clause.para,
                   source=list(clause.path), offset=start, quote=quote, evidence=evidence)
        if clause.promulgation:
            row["promulgation"] = clause.promulgation
            row["promulgated"] = clause.promulgated
        if check == "listCount" and evidence["stated"] != evidence["actual"]:
            row["basis"] = "proved"
            row["theorem"] = f"KrLaw.Gen.Figures.f_{row['id']}"
        rows.append(row)
    return rows


_YEAR = r'[1-9][0-9]{3}'
_MONTH_DAY = r'[0-9]{1,2}'
_KOREAN_DATE = (
    rf'{_YEAR}\s*(?:회계연도|년(?:도)?)'
    rf'(?:\s*{_MONTH_DAY}\s*월(?:\s*(?:{_MONTH_DAY}\s*일|말(?:일)?))?'
    r'|\s*말(?:일)?)?'
)
_DOTTED_DATE = rf'{_YEAR}\.\s*{_MONTH_DAY}\.\s*{_MONTH_DAY}\.?'
_FULL_DATE = rf'(?:{_KOREAN_DATE}|{_DOTTED_DATE})'
_DEADLINE_END = r'(?:까지|이내(?:에서|에)?|(?:이전|전)(?:까지|에))'
_RANGE_END = (
    rf'(?:{_FULL_DATE}|{_MONTH_DAY}\s*월(?:\s*(?:{_MONTH_DAY}\s*일|말(?:일)?))?'
    rf'|{_MONTH_DAY}\s*일)'
)
_FIXED_DEADLINE = re.compile(
    rf'(?<![0-9])(?:(?P<start>{_FULL_DATE})\s*(?:부터|[~∼])\s*(?={_RANGE_END}\s*{_DEADLINE_END}))?'
    rf'(?P<end>(?(start){_RANGE_END}|{_FULL_DATE}))\s*(?P<marker>{_DEADLINE_END})'
)
_DATE_AS_TERM = re.compile(
    r'(?:기한|시한|(?:만료|종료|마감)일|(?:존속|유효|적용)기간)\s*(?:은|는|을|를|이|가)\s*'
    rf'(?P<end>{_FULL_DATE})\s*(?P<marker>[으]?로\s*(?:한다|정한다|본다)|이다)'
)
_SENTENCE_BREAK = re.compile(r'(?<=[가-힣]다\.)\s+|\n')
# A leading deadline modifier on a fixed-date clause often delimits historical eligibility.
# Supplemental leads need an express obligation or a finite date-as-term construction to queue.
_DUTY = re.compile(r'(?:여|어|아|려|워|춰|켜|해)야\s*(?:한다|된다)')
_TERM = re.compile(
    r'^\s*(?:(?:로\s*한다|이다|로\s*정한다)|(?:는\s*)?(?:그\s*)?'
    r'(?:효력을\s*(?:가진다|유지한다)|존속한다|유효하다|운영한다|적용한다|지급한다|시행한다))'
)
_ADDENDUM_HISTORY = re.compile(r'^(?:시행일|유효기간(?:\s*등)?|다른\s*법률의\s*개정|.*에\s*관한\s*적용례)$')
_FINITE_END = re.compile(r'[가-힣]다(?:\.|$)')
_CONDITION = re.compile(
    r'(?:경우|때|것|사람|법인|사업자|기업|자|주택|금액)\s*'
    r'(?:에는|로서|로써|에게|에\s*한정|에\s*대하여|에\s*대해)'
    r'|[가-힣]+(?:한|된|하는|되는)\s*(?:경우|때|자|사람)(?:[^가-힣]|$)'
)



def _calendar_bound(raw, *, first=False, year=None, month=None):
    """Resolve a calendar expression to its first or last date at the written precision."""
    values = [int(n) for n in re.findall(r'[0-9]+', raw)]
    has_year = bool(re.match(_YEAR, raw))
    if has_year:
        year = values.pop(0)
    if len(values) == 2 or ('월' in raw and values):
        month = values.pop(0)
    elif has_year:
        month = None
    if values and month is None:
        return None  # A short day needs a month in one of the endpoints.
    precision = 'day' if values else 'month' if month is not None else 'year'
    try:
        month = month if month is not None else (1 if first else 12)
        day = values[0] if values else (1 if first else monthrange(year, month)[1])
        return date(year, month, day), precision
    except ValueError:
        return None


def expired_hits(text, *, addendum=False, heading=''):
    """Find expired calendar markers for individual reading, retaining exact spans."""
    if not any('0' <= char <= '9' for char in text):
        return
    if addendum and _ADDENDUM_HISTORY.fullmatch(heading.strip('() ')):
        return
    for match in _DATE_AS_TERM.finditer(text):
        end = _calendar_bound(match['end'])
        if end and end[0] < REF_DATE:
            yield *match.span(), {'deadline': end[0].isoformat(), 'precision': end[1], 'marker': match['marker']}
    position = 0
    # Split at sentence breaks to keep evidence attached to the date-bearing statement.
    for segment in [*list(_SENTENCE_BREAK.finditer(text)), None]:
        stop = segment.start() if segment else len(text)
        for match in _FIXED_DEADLINE.finditer(text, position, stop):
            raw_start, raw_end = match.group('start', 'end')
            begin = _calendar_bound(raw_start, first=True) if raw_start else None
            if raw_start and begin is None:
                continue
            if begin:
                start, start_precision = begin
                end = _calendar_bound(raw_end, year=start.year,
                                      month=start.month if start_precision != 'year' else None)
            else:
                end = _calendar_bound(raw_end)
            if end is None or end[0] >= REF_DATE:
                continue
            tail = text[match.end():stop]
            direct = _DUTY.search(tail) or _TERM.match(tail)
            if not direct:
                if addendum or match['marker'].startswith(('이전', '전')):
                    continue
                # A terminal date may complete a date-bearing 호 whose lead contains the predicate.
                terminal = tail.strip() in ('', '.', ')', '.)')
                if not terminal and (not _FINITE_END.search(tail) or _CONDITION.search(tail)):
                    continue
            evidence = {'deadline': end[0].isoformat(), 'precision': end[1], 'marker': match['marker']}
            if begin:
                evidence['start_date'] = begin[0].isoformat()
            yield match.start(), match.end(), evidence
        if segment:
            position = segment.end()


ARABIC_NUMBER = r"(?:[0-9]{1,3}(?:,[0-9]{3})+|[0-9]+)(?:\.[0-9]+)?"
WORD_DIGITS = "영공일이삼사오육칠팔구零〇一二三四五六七八九壹貳參"
SCALES = "십백천만억조十百千萬億兆拾佰仟"
NUMBER_TRANSLATION = str.maketrans({
    **dict(zip("영공일이삼사오육칠팔구", "00123456789")),
    **dict(zip("零〇一二三四五六七八九壹貳參", "00123456789123")),
    **dict(zip("十百千萬億兆拾佰仟", "십백천만억조십백천")),
})
NATIVE_ONES = {
    "하나": 1, "한": 1, "둘": 2, "두": 2, "셋": 3, "세": 3, "넷": 4, "네": 4,
    "다섯": 5, "여섯": 6, "일곱": 7, "여덟": 8, "아홉": 9,
}
NATIVE_TENS = {
    word: value * 10 for value, word in enumerate(
        ("열", "스물", "서른", "마흔", "쉰", "예순", "일흔", "여든", "아흔"), 1
    )
}
NATIVE_TENS["스무"] = 20
NATIVE_SINGLE = "|".join(sorted(NATIVE_ONES, key=len, reverse=True))
NATIVE_NUMBER = rf"(?:{'|'.join(NATIVE_TENS)})(?:\s*(?:{NATIVE_SINGLE}))?|{NATIVE_SINGLE}"
DIGIT = rf"(?:{ARABIC_NUMBER}|[{WORD_DIGITS}])"
NUMBER = rf"(?:{NATIVE_NUMBER}|{DIGIT}(?:\s*[{SCALES}](?:\s*{DIGIT})?)*|[{SCALES}](?:\s*(?:{DIGIT}|[{SCALES}]))*)"
SIGNED_NUMBER = rf"(?:[+−-]|영하\s+)?{NUMBER}"
UNITS = {
    "원": ("won", 1), "圓": ("won", 1), "달러": ("dollar", 1),
    "인": ("people", 1), "명": ("people", 1), "사람": ("people", 1),
    "세": ("age", 1), "살": ("age", 1),
    "년": ("months", 12), "개월": ("months", 1), "달": ("months", 1),
    "주": ("seconds", 604800), "일": ("seconds", 86400),
    "시간": ("seconds", 3600), "분": ("seconds", 60), "초": ("seconds", 1),
    "킬로미터": ("metres", 1000), "km": ("metres", 1000), "㎞": ("metres", 1000),
    "해리": ("metres", 1852), "미터": ("metres", 1), "m": ("metres", 1),
    "센티미터": ("metres", Fraction(1, 100)), "cm": ("metres", Fraction(1, 100)),
    "㎝": ("metres", Fraction(1, 100)),
    "밀리미터": ("metres", Fraction(1, 1000)), "mm": ("metres", Fraction(1, 1000)),
    "㎜": ("metres", Fraction(1, 1000)),
    "제곱킬로미터": ("square_metres", 10**6), "㎢": ("square_metres", 10**6),
    "제곱미터": ("square_metres", 1), "㎡": ("square_metres", 1),
    "톤": ("grams", 10**6), "킬로그램": ("grams", 1000), "㎏": ("grams", 1000),
    "kg": ("grams", 1000), "그램": ("grams", 1), "g": ("grams", 1),
    "리터": ("millilitres", 1000), "L": ("millilitres", 1000),
    "밀리리터": ("millilitres", 1), "mL": ("millilitres", 1),
    "퍼센트": ("ratio", Fraction(1, 100)), "%": ("ratio", Fraction(1, 100)),
    "퍼밀": ("ratio", Fraction(1, 1000)), "‰": ("ratio", Fraction(1, 1000)),
    "할": ("ratio", Fraction(1, 10)), "배": ("ratio", 1),
    **{unit: (unit, 1) for unit in ("급", "등급", "곳", "개", "건", "가지", "회", "차", "장", "필", "도", "℃", "시", "학년", "번", "마리")},
}
UNIT = "|".join(map(re.escape, sorted(UNITS, key=lambda unit: (-len(unit), unit))))
# Try a fraction first so "분의" cannot be split into a minute value and a particle.
QUANTITY = rf"(?:{NUMBER}\s*분의\s*{SIGNED_NUMBER}|(?:금\s*)?{SIGNED_NUMBER})(?:\s*(?:{UNIT}))?"
QUANTITY_START = r"(?<![가-힣A-Za-z0-9.,+*/×÷-])"
RANGE_JOIN = r"(?:(?:에서부터|부터|에서|내지)|[~∼～〜–]|(?<=\s)[-—](?=\s))"
RANGE_MARKERS = ("부터", "에서", "내지", "~", "∼", "～", "〜", "–", "-", "—", "이후")
UPPER = {"이하", "미만"}
LOWER = {"이상", "초과"}
BOUND = r"이상|초과|이하|미만"
QUANTITY_RE = re.compile(rf"(?:금\s*)?(?P<value>{SIGNED_NUMBER})(?:\s*(?P<unit>{UNIT}))?")
FRACTION_RE = re.compile(rf"(?P<denom>{NUMBER})\s*분의\s*(?P<num>{SIGNED_NUMBER})(?:\s*(?P<unit>{UNIT}))?")
BOUND_PAIR_RE = re.compile(
    rf"{QUANTITY_START}(?P<first>{QUANTITY})\s*(?P<first_op>{BOUND})\s*"
    rf"(?:(?:이고 동시에|이고|이며|이면서|하고|하며|으로 하되|으로 하고|으로 하며|로 하되|로 하고|로 하며|및|그리고|[ㆍ│|])\s*)?,?\s*"
    rf"(?P<second>{QUANTITY})\s*(?P<second_op>{BOUND})"
)
ENDPOINT_PAIR_RE = re.compile(
    rf"{QUANTITY_START}(?P<first>{QUANTITY})\s*(?:{RANGE_JOIN})\s*"
    rf"(?P<second>{QUANTITY})(?P<until>\s*(?:까지|사이))?"
    r"(?=(?:의|으로|로|을|를|에|에서|과|와|은|는|이면|인|이|가|이다|이라|만|별)(?![0-9])|$|[^가-힣A-Za-z0-9.,]|[.,](?![0-9]))"
)
CALENDAR_MONTH = r"[0-9]{1,2}월(?:\s*[0-9]{1,2}일)?"
CALENDAR_DATE = (
    rf"(?:[0-9]{{4}}년(?:\s*{CALENDAR_MONTH})?|{CALENDAR_MONTH}"
    r"|[0-9]{4}\.\s*[0-9]{1,2}\.\s*[0-9]{1,2}\.|[0-9]{4}-[0-9]{2}-[0-9]{2})"
)
CALENDAR_PAIR_RE = re.compile(
    rf"{QUANTITY_START}(?P<first>{CALENDAR_DATE})\s*"
    rf"(?P<join>{RANGE_JOIN}|이후)\s*(?P<second>{CALENDAR_DATE})"
    r"(?P<until>\s*(?:까지|이전|이내|사이))?(?![0-9])"
)
CLOCK_TIME = r"(?:오전|오후)\s*[0-9]{1,2}시(?:\s*[0-9]{1,2}분)?"
CLOCK_PAIR_RE = re.compile(
    rf"(?P<first>{CLOCK_TIME})\s*(?:{RANGE_JOIN})\s*(?P<second>{CLOCK_TIME})(?:\s*까지)?"
)
CITATION = r"제\s*[0-9]+\s*[조항호](?:\s*의\s*[0-9]+)?"
CITATION_PART_RE = re.compile(r"제\s*([0-9]+)\s*([조항호])(?:\s*의\s*([0-9]+))?")
CITATION_PAIR_RE = re.compile(
    rf"(?P<first>{CITATION}(?:\s*{CITATION}){{0,2}})\s*(?:{RANGE_JOIN})\s*"
    rf"(?P<second>{CITATION}(?:\s*{CITATION}){{0,2}})(?:\s*까지)?"
)
CONVERSION_PAIR_RE = re.compile(
    rf"{QUANTITY_START}(?P<first>{QUANTITY})\s*"
    rf"(?:[（(]\s*(?:(?:한글|숫자)\s*[:：]\s*)?(?P<parenthesized>{QUANTITY})\s*[）)]|"
    rf"(?:[=＝]|즉\s+)\s*(?P<equated>{QUANTITY})(?![A-Za-z0-9]|[.,][0-9])|"
    rf"(?:을|를)\s*(?P<converted>{QUANTITY})\s*(?:으로|로)\s*(?:환산|계산한다))"
)


def quantity_number(raw):
    """Read decimal Arabic numbers or positional Korean numerals exactly."""
    raw = re.sub(r"[\s,]", "", raw)
    sign = -1 if raw.startswith(("-", "−", "영하")) else 1
    raw = raw.removeprefix("영하").lstrip("+−-")
    if raw in NATIVE_ONES:
        return Fraction(sign * NATIVE_ONES[raw])
    for word, tens in NATIVE_TENS.items():
        if raw.startswith(word):
            return Fraction(sign * (tens + NATIVE_ONES.get(raw[len(word):], 0)))
    raw = raw.translate(NUMBER_TRANSLATION)
    amount = group = Fraction(0)
    small_limit, large_limit = 10000, 10**16
    pending = ""
    for part in re.split(r"([십백천만억조])", raw):
        if part in {"십", "백", "천"}:
            scale = {"십": 10, "백": 100, "천": 1000}[part]
            if scale >= small_limit:
                return None
            group += Fraction(pending or "1") * scale
            pending, small_limit = "", scale
        elif part in {"만", "억", "조"}:
            scale = {"만": 10**4, "억": 10**8, "조": 10**12}[part]
            if scale >= large_limit:
                return None
            amount += (group + Fraction(pending or ("0" if group else "1"))) * scale
            pending, group, small_limit, large_limit = "", Fraction(0), 10000, scale
        else:
            pending = part
    return sign * (amount + group + Fraction(pending or "0"))


def quantity_value(raw):
    if fraction := FRACTION_RE.fullmatch(raw):
        denominator = quantity_number(fraction["denom"])
        numerator = quantity_number(fraction["num"])
        if denominator and numerator is not None:
            return numerator / denominator, fraction["unit"] or "fraction"
        return None, ""
    measure = QUANTITY_RE.fullmatch(raw)
    return quantity_number(measure["value"]), measure["unit"] or ""


def comparable_values(first, second):
    a, unit_a = quantity_value(first)
    b, unit_b = quantity_value(second)
    if a is None or b is None:
        return None
    unit_a, unit_b = unit_a or unit_b, unit_b or unit_a
    dim_a, scale_a = ("ratio", 1) if unit_a == "fraction" else UNITS.get(unit_a, ("number", 1))
    dim_b, scale_b = ("ratio", 1) if unit_b == "fraction" else UNITS.get(unit_b, ("number", 1))
    if dim_a == dim_b:
        return a * scale_a, b * scale_b, dim_a


def calendar_interval(raw):
    start = _calendar_bound(raw, first=True, year=2000)
    end = _calendar_bound(raw, year=2000)
    if not start or not end:
        return None
    fields = [int(n) for n in re.findall(r"[0-9]+", raw)]
    return bool(re.match(_YEAR, raw)), start[0], end[0], fields


def clock_minutes(raw):
    hour, *minute = map(int, re.findall(r"[0-9]+", raw))
    minute = minute[0] if minute else 0
    if 1 <= hour <= 12 and 0 <= minute <= 59:
        return (hour % 12 + (12 if raw.startswith("오후") else 0)) * 60 + minute


def citation_key(raw):
    return [(unit, (int(number), int(branch or 0))) for number, unit, branch
            in CITATION_PART_RE.findall(raw)]


def range_hits(text):
    """Yield reversed endpoints and empty pairs of inclusive/exclusive bounds."""
    bound_matches = BOUND_PAIR_RE.finditer(text) if (
        any(operator in text for operator in LOWER) and any(operator in text for operator in UPPER)
    ) else ()
    for match in bound_matches:
        op_a, op_b = match["first_op"], match["second_op"]
        if not ((op_a in LOWER and op_b in UPPER) or (op_a in UPPER and op_b in LOWER)):
            continue
        values = comparable_values(match["first"], match["second"])
        if not values:
            continue
        a, b, dimension = values
        if op_a in UPPER:
            a, b, op_a, op_b = b, a, op_b, op_a
        if a > b or (a == b and (op_a == "초과" or op_b == "미만")):
            yield *match.span(), {"lower": str(a), "upper": str(b), "lower_operator": op_a,
                                  "upper_operator": op_b, "dimension": dimension}
    if not any(marker in text for marker in RANGE_MARKERS):
        return
    occupied = set()
    for match in CALENDAR_PAIR_RE.finditer(text):
        occupied.add(match.end("first"))
        if match["join"] in {"부터", "에서", "에서부터", "이후"} and match["until"] is None:
            continue
        a, b = (calendar_interval(match[name]) for name in ("first", "second"))
        if a and b and a[0] == b[0] and a[1] > b[2]:
            yield *match.span(), {"first": list(a[3]), "last": list(b[3]), "dimension": "calendar"}
    for match in CLOCK_PAIR_RE.finditer(text):
        occupied.add(match.end("first"))
        a, b = (clock_minutes(match[name]) for name in ("first", "second"))
        if a is not None and b is not None and a > b:
            yield *match.span(), {"first": a, "last": b, "dimension": "clock_minutes"}
    for match in ENDPOINT_PAIR_RE.finditer(text):
        if match.end("first") in occupied:
            continue
        connector = text[match.end("first"):match.start("second")].strip()
        if connector.endswith(("부터", "에서")) and match["until"] is None:
            continue
        values = comparable_values(match["first"], match["second"])
        if values:
            a, b, dimension = values
            if a > b:
                yield *match.span(), {"first": str(a), "last": str(b), "dimension": dimension}
    for match in CITATION_PAIR_RE.finditer(text):
        left, right = (citation_key(match[name]) for name in ("first", "second"))
        units_a, units_b = ([unit for unit, _ in parts] for parts in (left, right))
        if len(right) > len(left) or units_a[-len(right):] != units_b:
            continue
        right = left[:len(left) - len(right)] + right
        a, b = ([number for _, number in parts] for parts in (left, right))
        if a > b:
            yield *match.span(), {"first": [list(part) for part in a], "last": [list(part) for part in b],
                                  "dimension": "citation"}


def conversion_hits(text):
    """Compare explicit equivalent quantities in compatible units."""
    if not any(marker in text for marker in ("(", "（", "=", "＝", "즉", "환산", "계산한다")):
        return
    for match in CONVERSION_PAIR_RE.finditer(text):
        right = match["parenthesized"] or match["equated"] or match["converted"]
        left = match["first"]
        values = comparable_values(left, right)
        if not values:
            continue
        a, b, dimension = values
        if a == b:
            continue
        if match["parenthesized"]:
            _, unit_a = quantity_value(left)
            _, unit_b = quantity_value(right)
            mixed_script = bool(re.search(r"[0-9]", left)) != bool(re.search(r"[0-9]", right))
            if not mixed_script and not (unit_a and unit_b):
                continue
        yield *match.span(), {"stated_value": str(a), "equivalent_value": str(b), "dimension": dimension}


SHARE_NUMBER = r"[0-9]+(?:,[0-9]{3})*(?:\.[0-9]+)?"
SHARE = re.compile(
    rf"(?<![0-9,.])(?:(?:100|백)\s*분의\s*(?P<fraction>{SHARE_NUMBER})(?![0-9]|[,.][0-9])"
    rf"|(?P<percent>{SHARE_NUMBER})\s*(?:%|퍼센트)(?!포인트))"
)
SHARE_BOUND = re.compile(
    r"\s*(?:[은는을를이가]\s*)?(?:이상|이하|미만|초과|이내|보다|까지|에서|씩|한도|만큼|"
    r"의?\s*범위|[~∼～])"
)
SHARE_ALLOCATION = re.compile(
    r"(?:배분|분배|배정|귀속|안분|할당|분담)(?:하|한|되|된|비율|(?=[\sㆍ·)]|$))|"
    r"부담(?:하(?:며|고|여|도록|게)|한다)|구성\s*비율|"
    r"(?:비율|비중|지분)(?:은|는)\s*(?:각각|다음\s*각\s*[호목])|비율로\s*(?:구성|배치)"
)
SHARE_REMAINDER = re.compile(r"(?:나머지|잔여(?:분|액)?)(?:에\s*해당하는)?\s*$")
SHARE_PARALLEL = re.compile(r"(?:으로|로)\s*하고\s*[,，].*(?:으로|로)\s*한다")
SHARE_POOL = re.compile(r"재원|배분액|배정액|분담금|부담분|부담비율")
SHARE_TOTAL = re.compile(
    r"\s*(?:=|(?:을|를|의)?\s*(?:합계\s*(?:는|가|로)?|총합\s*(?:은|이)?|"
    r"합\s*(?:은|이)|합하면|합한\s*(?:비율|비중|값)\s*(?:은|이)))\s*(?:총\s*)?$"
)
SHARE_JOIN = re.compile(r"\s*(?:과|와|및|에|,|ㆍ|\+)\s*$")
SHARE_SENTENCE = re.compile(r"(?P<open>[\[(])|(?P<close>[\])])|(?<=[가-힣)\]])\.(?=\s|$)")
SHARE_LIST_TOTAL = re.compile(r"(?:비율|비중|지분)의?\s*(?:합계|합)\s*(?:는|은|가|이)?\s*$")


def share_sentences(text):
    """Keep sentence spans intact when a parenthetical contains a period."""
    depth = start = 0
    for mark in SHARE_SENTENCE.finditer(text):
        if mark.lastgroup == "open":
            depth += 1
        elif mark.lastgroup == "close":
            depth = max(0, depth - 1)
        elif depth == 0:
            yield start, mark.end()
            start = mark.end()
    if start < len(text):
        yield start, len(text)


def exact_shares(text):
    return [match for match in SHARE.finditer(text) if not SHARE_BOUND.match(text, match.end())]


def share_number(match):
    return Decimal((match["fraction"] or match["percent"]).replace(",", ""))


def share_mismatch(matches, form, expected=Decimal(100)):
    numerators = [share_number(match) for match in matches]
    total = sum(numerators)
    if total != expected:
        return {
            "form": form,
            "denominator": 100,
            "numerators": [format(n, "f") for n in numerators],
            "sum": format(total, "f"),
            "expected_sum": format(expected, "f"),
        }
    return None


def share_hits(text, items=()):
    """Queue mismatched explicit sums and apparent partitions of a single whole."""
    if not items and not any(unit in text for unit in ("분의", "%", "퍼센트")):
        return
    previous = None
    for start, end in share_sentences(text):
        sentence = text[start:end]
        matches = exact_shares(sentence)
        stated_total = False
        for i in range(2, len(matches)):
            last, target = matches[i - 1:i + 1]
            if not SHARE_TOTAL.fullmatch(sentence[last.end():target.start()]):
                continue
            first = i - 1
            while first and SHARE_JOIN.fullmatch(sentence[matches[first - 1].end():matches[first].start()]):
                first -= 1
            if i - first >= 2:
                stated_total = True
                if evidence := share_mismatch(matches[first:i], "statedTotal", share_number(target)):
                    yield start + matches[first].start(), start + target.end(), evidence

        if matches and not stated_total:
            remainder = SHARE_REMAINDER.search(sentence[:matches[-1].start()])
            if remainder and len(matches) == 1 and previous:
                before_start, before_matches = previous
                if evidence := share_mismatch(before_matches + matches, "statedRemainder"):
                    yield before_start, end, evidence
            elif len(matches) >= 2 and (
                remainder or SHARE_ALLOCATION.search(sentence)
                or (SHARE_POOL.search(sentence) and SHARE_PARALLEL.search(sentence))
            ):
                form = "statedRemainder" if remainder else "inlineAllocation"
                if evidence := share_mismatch(matches, form):
                    yield start, end, evidence
        previous = (start, matches) if matches else None

    if len(items) < 2 or not text.strip():
        return
    matched = []
    for item in items:
        if len(matches := exact_shares(item)) == 1:
            matched.append((item, matches[0]))
    if len(matched) < 2:
        return
    matched_items, matches = zip(*matched)
    remainder = SHARE_REMAINDER.search(matched_items[-1][:matches[-1].start()])
    every_item = len(matched) == len(items)
    allocation = SHARE_ALLOCATION.search(text)
    item_allocations = all(SHARE_ALLOCATION.search(item) for item in matched_items)
    total = next((m for m in exact_shares(text) if SHARE_LIST_TOTAL.search(text[:m.start()])), None)
    if remainder or (every_item and (allocation or total)) or item_allocations:
        form = "listedTotal" if total else "listedAllocation"
        expected = share_number(total) if total else Decimal(100)
        if evidence := share_mismatch(matches, form, expected):
            evidence["component_quotes"] = [item.strip() for item in matched_items]
            yield len(text) - len(text.lstrip()), len(text.rstrip()), evidence


COUNT_SPEC = (
    rf"(?P<count>[0-9]+|{NATIVE_NUMBER})\s*"
    r"(?:가지|종류|항목|개\s*(?:의\s*)?(?:호|항목|종류|사항|분야|구역|부류|단계|등급)"
    r"|호(?![0-9]|의[0-9])|개(?=\s*(?:로\s*(?:하|구분|나누)|가\s*있|[.:]|$)))"
    r"(?!\s*(?:이상|이하|미만|초과))"
)
COUNT_INTRO = (
    r"(?:다음|아래)\s*(?:각\s*호\s*(?:의\s*|와\s*같이\s*|로\s*)?"
    r"|(?:과\s*같은|의|에\s*열거(?:한|된))\s*)?"
)
LIST_COUNTS = (
    re.compile(COUNT_INTRO + r"(?:(?:총|모두)\s*)?" + COUNT_SPEC),
    re.compile(r"(?<![가-힣0-9])(?:총|모두)\s*" + COUNT_SPEC + r"[^.?!]{0,45}?(?:다음|아래)\s*각\s*호"),
)


def list_counts(text, items):
    """Extract the stated total and direct live 호 labels for the same list."""
    if not items:
        return
    for pattern in LIST_COUNTS:
        for match in pattern.finditer(text):
            yield match.start(), match.end(), {
                "stated": int(quantity_number(match["count"])),
                "actual": len(items),
                "item_numbers": list(items),
            }


def field_at(law, path):
    for component in path:
        law = law[component]
    return law


def check_quote(row, law, quote):
    raw = field_at(law, row["source"])
    hit = row["quote"]
    offset = row["offset"]
    if not raw.startswith(hit, offset):
        raise ValueError(f"Candidate quote is out of place for {row['id']}")
    # Match the occurrence at the candidate offset, even if the same date appears twice.
    hit_start = offset + len(hit) - len(hit.lstrip())
    hit_end = offset + len(hit.rstrip())
    start = max(0, hit_end - len(quote))
    end = hit_start + len(quote)
    if not quote.strip() or raw.find(quote, start, end) < 0:
        raise ValueError(f"Reading quote does not cover the source hit for {row['id']}")


def scan(readings=None):
    expired, figures, agreeing = [], [], []
    seen = set()
    acts = 0
    for act_id, law in iter_acts():
        acts += 1
        title = law["기본정보"]["법령명_한글"]
        for clause in iter_clauses(law):
            text = clause.text
            checks = (
                ("fixedDeadline", expired_hits(text, addendum=bool(clause.promulgation), heading=clause.heading)),
                ("listCount", list_counts(text, clause.items)),
                ("shareTotal", share_hits(text, clause.children)),
                ("reversedRange", range_hits(text)),
                ("conversionMismatch", conversion_hits(text)),
            )
            for check, hits in checks:
                for row in collect_hits(act_id, title, clause, check, hits):
                    if check == "listCount" and row["evidence"]["stated"] == row["evidence"]["actual"]:
                        agreeing.append(row)
                        continue
                    row_id = row["id"]
                    if row_id in seen:
                        raise ValueError(f"Duplicate candidate {row_id} in {act_id} {clause.citing_art}")
                    seen.add(row_id)
                    check_quote(row, law, row["quote"])
                    if any(not any(quote in child for child in clause.children)
                           for quote in row["evidence"].get("component_quotes", ())):
                        raise ValueError(f"List component quote is out of place for {row_id}")
                    if readings is not None:
                        verify_reading(row, law, readings.get(row_id))
                    (expired if check == "fixedDeadline" else figures).append(row)
    if readings is not None and readings.keys() - seen:
        raise ValueError(f"Readings without candidates: {sorted(readings.keys() - seen)}")
    return acts, expired, figures, agreeing


READING_FIELDS = ("id", "family", "kind", "check", "basis", "act_id", "citing", "citing_art", "theorem")


def verify_reading(row, law, reading):
    if not reading:
        raise ValueError(f"Missing reading for {row['id']}")
    if reading["grade"] not in {"probable", "excluded"} or not re.search(r"[가-힣]", reading["note"]):
        raise ValueError(f"Invalid first reading for {row['id']}")
    if any(row.get(key) != reading.get(key) for key in READING_FIELDS):
        raise ValueError(f"Reading metadata disagrees with candidate {row['id']}")
    check_quote(row, law, reading["quote"])


def figures_lean(figures, agreeing):
    lines = [
        "/- Generated by scripts/check_text.py from the law.go.kr snapshot. -/",
        "namespace KrLaw.Gen.Figures",
        "",
        "/-- Compare the written total to the number of live direct 호 labels. -/",
        "def itemCountMismatch (stated : Nat) (items : List String) : Bool :=",
        "  decide (items.length ≠ stated)",
        "",
        "theorem itemCountMismatch_iff (stated : Nat) (items : List String) :",
        "    itemCountMismatch stated items = true ↔ items.length ≠ stated := by",
        "  simp [itemCountMismatch]",
        "",
    ]
    for row in [*figures, *agreeing]:
        if row["check"] != "listCount":
            continue
        evidence = row["evidence"]
        mismatch = str(evidence["actual"] != evidence["stated"]).lower()
        items = json.dumps(evidence["item_numbers"], ensure_ascii=False)
        label = f"{row['citing']} {row['citing_art']}".replace("-/", "- /")
        name = f"f_{row['id']}" if mismatch == "true" else f"matches_{row['id']}"
        lines += [f"/-- {label}, {row['act_id']}. -/",
                  f"theorem {name} : itemCountMismatch {evidence['stated']} {items} = {mismatch} := by",
                  "  decide +kernel", ""]
    return "\n".join([*lines, "end KrLaw.Gen.Figures", ""])


def json_output(value):
    return json.dumps(value, ensure_ascii=False, indent=2) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--validate", action="store_true", help="recompute and check artifacts and first readings")
    args = parser.parse_args()
    reading = json.loads(READING.read_text(encoding="utf-8")) if args.validate else None
    acts, expired, figures, agreeing = scan(reading["rows"] if reading else None)
    if not acts:
        raise SystemExit("No canonical law.go.kr snapshots in data/api")
    artifacts = {
        CANDIDATES / "expired.json": json_output(expired),
        CANDIDATES / "figures.json": json_output(figures),
        FIGURES_LEAN: figures_lean(figures, agreeing),
    }
    for path, output in artifacts.items():
        if args.validate:
            if not path.is_file() or path.read_text(encoding="utf-8") != output:
                raise SystemExit(f"Generated artifact is stale: {path.relative_to(ROOT)}")
        else:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(output, encoding="utf-8")
    if reading and (reading["ref_date"], reading["acts"], reading["pass"]) != (REF_DATE.isoformat(), acts, 1):
        raise SystemExit("First-reading snapshot metadata is stale")
    totals = Counter(row["check"] for row in expired + figures)
    print(f"{acts} acts as of {REF_DATE}, {len(agreeing)} matching stated list counts")
    for check in ("fixedDeadline", "listCount", "shareTotal", "reversedRange", "conversionMismatch"):
        print(f"{check}: {totals[check]}")
    if reading:
        grades = Counter(row["grade"] for row in reading["rows"].values())
        print(f"Validated all {sum(grades.values())} first readings and verbatim quotes: {dict(grades)}")


if __name__ == "__main__":
    main()
