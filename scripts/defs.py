"""Inventory and compare definitions in the cached DRF snapshot.

Run `python3 scripts/defs.py` from any directory. The local inventory in
data/defs includes raw-text pointers and imports. The candidate list is a
reading queue. Historical addenda and annex text are inventoried separately
because a quoted amendment or a transitional term has its own context.

Use `--show ID` for the raw reading dossier or `--verify` to reproduce the
inventory, check verbatim evidence, and check coverage of the first reading.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from itertools import combinations, zip_longest
from pathlib import Path

from krlaw import CIRCLED, DATA, RESULTS, desig, desig_str, norm_name
from law_api import API, as_list

REF_DATE = "20261210"
OUTPUT = DATA / "defs"
CANDIDATES = RESULTS / "candidates" / "defs.json"
READING = RESULTS / "verify" / "defs_reading.json"

CONFLICT = "conflictingDefinition"
CYCLE = "circularDefinition"
REFERENCE = "borrowedDefinitionReference"

PARENTHETICAL = r"\((?:[^()\n]|\([^()\n]{0,100}\)){0,120}\)"
QUOTED = rf"""(?:"(?:[^"()\n]|{PARENTHETICAL}){{1,120}}"|“[^”\n]{{1,120}}”|‘‘[^’\n]{{1,120}}’’|‘[^’\n]{{1,120}}’|'[^'\n]{{1,120}}')"""
QUOTED_TERM = re.compile(QUOTED)
TERM_LIST = rf"{QUOTED}(?:\s*(?:[,ㆍ·]|및|또는|와|과|이나|나)\s*{QUOTED})*"
FORWARD = re.compile(
    rf"(?P<terms>{TERM_LIST})(?:\s*\([^()]{{1,90}}\))?\s*"
    r"(?P<marker>이?라\s*함은|이?란|은|는)(?![가-힣])"
)
TERM_ENDING = re.compile(r"(?:을|를|것을)\s*(?:말한다|말하며|말하고|말하되|뜻한다|의미한다|지칭한다)")
DEFINITION_TITLE = re.compile(r"(?<![가-힣])정의(?![가-힣])")
DEFINITION_LEAD = re.compile(r"(?:용어|말)\s*(?:의\s*(?:뜻|의미)|의\s*정의)?\s*(?:은|는|를)\s*다음")
UNQUOTED = re.compile(
    r"^(?P<term>[가-힣A-Za-z][가-힣A-Za-z0-9ㆍ· ()]{0,54}?)"
    r"(?P<marker>이?라\s*함은|이?란)\s+(?=[가-힣「\d])"
)
COLON = re.compile(r"^(?P<term>[가-힣A-Za-z][가-힣A-Za-z0-9ㆍ· ()]{0,54}?)\s*:\s+(?=[가-힣「\d])")
NAMING = r"(?:이?라(?:고)?\s*(?:한다|하며|하고|하되|하는)|(?:으)?로\s*한다)"
SCOPE_END = r"(?=$|\s|에서|의|부터|까지|와|과|ㆍ|,|~)"
SCOPE_ANCHOR = rf"(?:(?:이|같은|해당)\s*(?:절차|[법편장절관조항호목])|제\s*\d+\s*[편장절관조항호](?:\s*의\s*\d+)?){SCOPE_END}"
ALIAS = re.compile(
    rf"(?:(?P<lead>이하\s*(?:[가-힣\dㆍ· ,~\s]{{0,85}}?)|"
    rf"(?:{SCOPE_ANCHOR})(?:[^.!?()\"“‘]{{0,60}}?)에서\s*))?"
    rf"(?P<terms>{TERM_LIST})(?:\s*\([^()]{{1,90}}\))?\s*"
    rf"(?:(?P<verb>{NAMING})(?![가-힣])|(?P<short>(?=[)）])))"
)
AFTER_ALIAS = re.compile(r"\s*\.\s*이하\s+(?P<scope>[^()）.]{1,100}?)\s*같(?:다|음)\s*(?:[.)）]|$)")
OUTER_END = re.compile(r"(?<=[다함음됨임])\.(?:\s+|$)")
ANNOTATION = re.compile(r"<[^<>]*>|\[(?:전문개정|본조신설|제목개정|종전)[^\]]*\]")
TABLE_BORDERS = re.compile(r"[\u2500-\u257f]+")
HEADING = re.compile(r"^\s*제\s*(\d+)\s*([편장절관])(?:\s*의\s*(\d+))?")
ARTICLE_LEAD = re.compile(r"^\s*제\s*\d+\s*조(?:\s*의\s*\d+)?\s*(?:\([^()]*\))?\s*")
LABEL = re.compile(r"^\s*(?:\d+(?:의\d+)?\.|[가-힣]\.|[가-힣]\)|<\d+>|[" + "".join(CIRCLED) + r"])\s*")
DELETION = re.compile(r"^\s*삭제\s*(?:<[^>]*>)?\s*$")

SUBITEMS = "가나다라마바사아자차카타파하거너더러머버서어저처커터퍼허고노도로모보소오조초코토포호"
PATH_PATTERN = (
    r"(?:(?:제\s*(?P<article>\d+)\s*조(?:\s*의\s*(?P<branch>\d+))?)"
    r"(?:\s*\((?!제\s*\d)[^()]{1,40}\)(?=\s*제\s*\d+\s*[항호]))?\s*)?"
    r"(?:제\s*(?P<para>\d+)\s*항\s*)?"
    r"(?:제\s*(?P<item>\d+)\s*호(?:\s*의\s*(?P<item_branch>\d+))?\s*)?"
    rf"(?:(?P<subitem>[{SUBITEMS}])\s*목(?!적))?"
)
PATH_RE = re.compile(PATH_PATTERN)
CITATION = re.compile(
    r"(?:(?P<name>「[^」]{1,120}」|『[^』]{1,120}』)"
    r"(?:\s*\(\s*이하[^()]{1,100}\)(?=\s*제\s*\d+\s*조))?|"
    r"(?P<relative>같은\s*(?:법|조|항)|동법|동조|동항)|"
    r"(?P<local>(?<![\w])(?=제\s*\d+\s*[조항호])))\s*" + PATH_PATTERN
)
OLD_PREFIX = re.compile(r"(?:구|舊|종전(?:의)?|(?:개정|폐지|시행)(?:되기)?\s*전(?:의)?)\s*$")
IMPORT = re.compile(
    r"\s*(?:본문|단서|전단|후단|각\s*호\s*외의\s*부분)?\s*"
    r"(?P<op>에\s*따른|에\s*따라|에\s*따르(?:고|며|는|되|다|ㄴ다)|에\s*따른다|"
    r"에서\s*(?:정하는|규정(?:하는|한|된)|말하는|정한|사용하는)|"
    r"에\s*(?:규정(?:하는|한|된)|명시된|정한)|의\s*적용을\s*받는|의(?=\s))\s*"
)
GENERAL_IMPORT = re.compile(
    r"(?:에서\s*(?:정하는|정한|사용하는|규정하는|규정한)\s*(?:바|뜻|의미|용어의 뜻)\s*에\s*따르|"
    r"에서\s*정하는\s*(?:것|바)\s*와\s*같|(?:에서와|과|와)\s*같(?:다|은)\b|에\s*따른다)"
)
CITATION_JOIN = re.compile(r"(?:\s|,|ㆍ|·|및|또는|내지|부터|까지|와|과|이나|나)*")
TERM_PARTICLE = (
    r"(?:으로부터|에서부터|으로서|으로써|이라는|이라면|이라고|으로는|로부터|에서는|에게서|으로|"
    r"에서|에게|까지|부터|이라|이며|이고|이란|이나|이자|이|가|은|는|을|를|"
    r"에|의|과|와|나|도|만|로|란)?"
)
SUFFIX = rf"{TERM_PARTICLE}(?![가-힣A-Za-z0-9_])"
TERM_CHAR = re.compile(r"[^\W_]")
FULL_SCOPE = (10**9, 10**9, 10**9, 10**9)
LEVELS = "편장절관"
SCOPE_LOCAL = re.compile(r"(?:이|같은|해당)\s*([법편장절관조항호목])" + SCOPE_END)
SCOPE_NAMED = re.compile(r"제\s*(\d+)\s*([편장절관])(?:\s*의\s*(\d+))?")
SCOPE_RANGE = re.compile(r"부터|내지|~")
SCOPE_QUALIFIER = re.compile(
    rf"(?P<scope>(?:{SCOPE_ANCHOR})[^.!?()\"“‘]{{0,100}}?)에서"
    r"(?:\s*만|\s*사용하는\s*용어)?"
)
FIELD_NAMES = ("조문", "항", "호", "목")
TEXT_NAMES = tuple(f"{name}내용" for name in FIELD_NAMES)


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


def write_lines(path, rows):
    with path.open("w", encoding="utf-8") as stream:
        for row in rows:
            stream.write(json.dumps(row, ensure_ascii=False) + "\n")


def leaves(value, path):
    """Yield the literal text fields and their paths, including table rows."""
    if isinstance(value, str):
        yield path, value
    elif isinstance(value, list):
        for index, item in enumerate(value):
            yield from leaves(item, (*path, index))
    elif value is not None:
        raise ValueError(f"Unexpected text at {path}: {type(value).__name__}")


def records(value, path):
    for index, record in enumerate(as_list(value)):
        yield (*path, index) if isinstance(value, list) else path, record


def blank_annotations(text):
    return ANNOTATION.sub(lambda match: " " * len(match[0]), text)


def display_point(point):
    article, para, item, subitem = point
    pieces = [desig_str(article)] if article else []
    if para:
        pieces.append(f"제{para}항")
    if item:
        number, branch = divmod(item, 100)
        pieces.append(f"제{number}호" + (f"의{branch}" if branch else ""))
    if subitem:
        pieces.append(f"{chr(subitem)}목")
    return "".join(pieces)


def part_number(node, level):
    prefix = FIELD_NAMES[level]
    raw = (node.get(prefix + "번호") or "").strip()
    if not raw:
        return 0
    if level == 1:
        return CIRCLED[raw] if raw in CIRCLED else int(raw.strip("<>."))
    if level == 3:
        return ord(raw.rstrip(". )"))
    match = re.fullmatch(r"(\d+)(?:의(\d+))?\.?", raw)
    if not match:
        raise ValueError(f"Unexpected {prefix} number: {raw}")
    branch = node.get(prefix + "가지번호") or match[2]
    return desig(int(match[1]), int(branch) if branch else None)


def point_from_match(match):
    groups = match.groupdict()
    return (
        desig(int(groups["article"] or 0), int(groups["branch"] or 0)),
        int(groups["para"] or 0),
        desig(int(groups["item"] or 0), int(groups["item_branch"] or 0)),
        ord(groups["subitem"]) if groups["subitem"] else 0,
    )


def contains_point(base, point):
    return all(not expected or expected == actual for expected, actual in zip(base, point))


@dataclass
class Chunk:
    act: str
    point: tuple
    title: str
    section: str
    headings: tuple
    fragments: list
    text: str = field(init=False)
    parts: list = field(init=False)

    def __post_init__(self):
        self.parts = []
        offset = 0
        for path, raw in self.fragments:
            self.parts.append((offset, path, raw))
            offset += len(raw) + 1
        self.text = blank_annotations(" ".join(raw for _, raw in self.fragments))
        if len(self.fragments) > 1:
            self.text = TABLE_BORDERS.sub(lambda match: " " * len(match[0]), self.text)

    def evidence(self, start=0, end=None):
        end = len(self.text) if end is None else end
        out = []
        for offset, path, raw in self.parts:
            left, right = max(start - offset, 0), min(end - offset, len(raw))
            if left >= right:
                continue
            quote = raw[left:right]
            if quote.strip():
                out.append({
                    "act_id": self.act, "article": self.point[0], "para": self.point[1],
                    "item": self.point[2], "subitem": chr(self.point[3]) if self.point[3] else "",
                    "section": self.section, "path": path, "start": left, "end": right, "quote": quote,
                })
        return out


@dataclass
class Act:
    id: str
    title: str
    chunks: list = field(default_factory=list)
    articles: dict = field(default_factory=dict)
    stubs: set = field(default_factory=set)
    headings: dict = field(default_factory=lambda: defaultdict(list))

    def add(self, point, title, section, headings, value, path):
        fragments = list(leaves(value, path))
        if fragments and any(raw.strip() for _, raw in fragments):
            chunk = Chunk(self.id, point, title, section, headings, fragments)
            self.chunks.append(chunk)
            return chunk
        return None


def add_node(act, node, path, point, title, headings, article, level):
    content = TEXT_NAMES[level]
    label = part_number(node, level) if level else point[0]
    if level:
        point = (*point[:level], label, *point[level + 1:])
    chunk = act.add(point, title, "body", headings, node.get(content), (*path, content))
    if not level or label:
        article[point] = chunk
    if level == 3:
        return
    children = FIELD_NAMES[level + 1]
    for child_path, child in records(node.get(children), (*path, children)):
        add_node(act, child, child_path, point, title, headings, article, level + 1)


def load_act(path):
    law = read_json(path)["법령"]
    info = law["기본정보"]
    if info["법령ID"] != path.stem or info["시행일자"] > REF_DATE:
        raise ValueError(f"Unexpected snapshot at {path.name}")
    act = Act(path.stem, info["법령명_한글"])
    headings = ()
    for source, node in records((law.get("조문") or {}).get("조문단위"), ("법령", "조문", "조문단위")):
        text = node.get("조문내용") or ""
        if node["조문여부"] != "조문":
            match = HEADING.match(text)
            if match:
                level = LEVELS.index(match[2])
                headings = tuple(entry for entry in headings if entry[0] < level)
                headings += ((level, desig(int(match[1]), int(match[3] or 0))),)
            else:
                act.add((0, 0, 0, 0), "", "body", headings, text, (*source, "조문내용"))
            continue
        article = part_number(node, 0)
        if article in act.articles:
            raise ValueError(f"Duplicate article in {act.id}: {desig_str(article)}")
        point = (article, 0, 0, 0)
        clauses = {}
        act.articles[article] = clauses
        if not node.get("항") and re.fullmatch(r"\s*제\d+조(?:의\d+)?\s*", blank_annotations(text)):
            act.stubs.add(article)
        for end in range(1, len(headings) + 1):
            act.headings[headings[:end]].append(article)
        add_node(act, node, source, point, node.get("조문제목") or "", headings, clauses, 0)
    for group, content, identifier in (("부칙", "부칙내용", "부칙키"), ("별표", "별표내용", "별표키")):
        for source, node in records((law.get(group) or {}).get(group + "단위"),
                                    ("법령", group, group + "단위")):
            # Addenda are arrays of lines (sometimes nested, sometimes split at markup).
            # Preserve their own version/table locators and don't compare them to body scopes.
            for leaf_path, line in leaves(node.get(content), (*source, content)):
                if QUOTED_TERM.search(line) or SCOPE_QUALIFIER.search(line):
                    act.add((0, 0, 0, 0), "", f"{group}:{node[identifier]}", (), line, leaf_path)
    return act


@dataclass(frozen=True)
class Scope:
    label: str
    ranges: tuple

    def overlaps(self, other):
        return any(left <= other_right and other_left <= right
                   for left, right in self.ranges for other_left, other_right in other.ranges)


def bounds(point, depth):
    return (*point[:depth], *FULL_SCOPE[depth:])


def range_for(point, depth):
    return (*point[:depth], *((0,) * (4 - depth))), bounds(point, depth)


def scoped_points(act, chunk, phrase):
    """Resolve explicit scope locators, with the nearest structural heading first."""
    ranges = []
    for match in SCOPE_LOCAL.finditer(phrase):
        level = match[1]
        if level == "법":
            ranges.append((match.start(), (0, 0, 0, 0), FULL_SCOPE))
        elif level in "조항호목":
            start, end = range_for(chunk.point, "조항호목".index(level) + 1)
            ranges.append((match.start(), start, end))
        else:
            h = next((chunk.headings[:i + 1] for i, (rank, _) in enumerate(chunk.headings)
                      if rank == LEVELS.index(level)), ())
            if h:
                articles = act.headings[h]
                ranges.append((match.start(), (min(articles), 0, 0, 0), bounds((max(articles),), 1)))

    for match in SCOPE_NAMED.finditer(phrase):
        h = (LEVELS.index(match[2]), desig(int(match[1]), int(match[3] or 0)))
        matches = [path for path in act.headings if path[-1] == h]
        compatible = [path for path in matches if path[:-1] == chunk.headings[:len(path) - 1]]
        if len(compatible) == 1 or len(matches) == 1:
            articles = act.headings[(compatible or matches)[0]]
            ranges.append((match.start(), (min(articles), 0, 0, 0), bounds((max(articles),), 1)))

    for match in PATH_RE.finditer(phrase):
        if not match[0]:
            continue
        point = point_from_match(match)
        if not any(point):
            continue
        depth = max(index + 1 for index, value in enumerate(point) if value)
        if not point[0]:
            point = (chunk.point[0], *point[1:])
        start, end = range_for(point, depth)
        ranges.append((match.start(), start, end))
    ranges.sort()
    combined = []
    for index, (offset, start, end) in enumerate(ranges):
        if index and SCOPE_RANGE.search(phrase[ranges[index - 1][0]:offset]):
            combined[-1] = min(combined[-1][0], start), max(combined[-1][1], end)
        else:
            combined.append((start, end))
    return tuple(combined)


def make_scope(act, chunk, phrase, following=False):
    phrase = " ".join(phrase.split())
    explicit = scoped_points(act, chunk, phrase) if chunk.section == "body" else ()
    if explicit:
        ranges = tuple((max(start, chunk.point), end) for start, end in explicit
                       if end >= chunk.point) if following else explicit
    else:
        start = chunk.point if following else (0, 0, 0, 0)
        ranges = ((start, FULL_SCOPE),)
    return Scope(phrase or ("이하" if following else ""), ranges)


@dataclass
class Definition:
    term: str
    kind: str
    chunk: Chunk
    start: int
    end: int
    meaning_start: int
    meaning_end: int
    scope: Scope
    imports: list = field(default_factory=list)
    children: list = field(default_factory=list)

    @property
    def key(self):
        return norm_name(self.term)

    @property
    def meaning(self):
        return self.chunk.text[self.meaning_start:self.meaning_end].strip()

    @property
    def evidence(self):
        spans = self.chunk.evidence(self.start, self.end)
        # A split declaration can start in an earlier table row.
        return sorted(spans, key=lambda span: self.term not in span["quote"])

    def row(self):
        out = {
            "term": self.term, "form": self.kind, "meaning": self.meaning,
            "scope": {"text": self.scope.label, "ranges": self.scope.ranges},
            "source": self.evidence,
        }
        if self.children:
            out["continued_in"] = [span for chunk in self.children for span in chunk.evidence()]
        return out

    def parts_of_meaning(self):
        yield self.chunk, self.meaning_start, self.meaning_end
        for chunk in self.children:
            yield chunk, 0, len(chunk.text)


def sentences(text):
    start = 0
    for match in OUTER_END.finditer(text):
        prefix = text[start:match.start()]
        if prefix.count("(") == prefix.count(")") and prefix.count("（") == prefix.count("）"):
            yield start, match.start() + 1
            start = match.end()
    if start < len(text):
        yield start, len(text.rstrip())


def scope_qualifier(text):
    matches = list(SCOPE_QUALIFIER.finditer(text))
    return matches[-1]["scope"] if matches else ""


def term_values(quoted):
    for match in QUOTED_TERM.finditer(quoted):
        term = match[0].strip('"' + "“”‘’'").strip()
        term = re.sub(r"\(\s*이하.*\)$", "", term).strip()
        if TERM_CHAR.search(term):
            yield term


def quote_openings(text, offset=0):
    for match in QUOTED_TERM.finditer(text):
        yield offset + match.start()
        if "(" in match[0] and "이하" in match[0]:
            yield from quote_openings(match[0][1:-1], offset + match.start() + 1)


def alias_matches(text, openings):
    start = 0
    while match := ALIAS.search(text, start):
        if match.start("terms") in openings:
            yield match
            # A parenthesis after the long name may itself declare a short name.
            start = match.end("terms")
        else:
            start = match.start("terms") + 1


def syntactic_definitions(act, chunk, lead):
    text = chunk.text
    in_definition = bool(DEFINITION_TITLE.search(chunk.title) or DEFINITION_LEAD.search(lead))
    for left, right in sentences(text):
        sentence = text[left:right]
        if not sentence.strip():
            continue
        quote_starts = set(quote_openings(sentence))
        forwarded = []
        consumed = 0
        for start in sorted(quote_starts):
            if start >= consumed and (match := FORWARD.match(sentence, start)):
                forwarded.append(match)
                consumed = match.end()
        for index, match in enumerate(forwarded):
            stop = forwarded[index + 1].start() if index + 1 < len(forwarded) else len(sentence)
            meaning = sentence[match.end():stop]
            if match["marker"] in ("은", "는") and not TERM_ENDING.search(re.sub(PARENTHETICAL, "", meaning)):
                if not (in_definition and re.match(r"\s*다음\s*각\s*(?:호|목)", meaning)):
                    continue
            qualifier = scope_qualifier(sentence[:match.start()]) or scope_qualifier(lead)
            scope = make_scope(act, chunk, qualifier)
            for term in term_values(match["terms"]):
                yield Definition(term, "explicit", chunk, left + match.start(), left + stop,
                                 left + match.end(), left + stop, scope)

        prefix = ARTICLE_LEAD if chunk.point[0] and not any(chunk.point[1:]) else LABEL
        leading = prefix.match(sentence)
        content_start = leading.end() if leading else len(sentence) - len(sentence.lstrip())
        introducer = SCOPE_QUALIFIER.match(sentence, content_start)
        if introducer:
            tail = re.match(r"\s*(?:사용하는\s*)?", sentence[introducer.end():])
            content_start = introducer.end() + tail.end()
        if in_definition or introducer:
            match = (UNQUOTED.match(sentence[content_start:]) or
                     (COLON.match(sentence[content_start:]) if in_definition and not chunk.point[3] else None))
            if match:
                term = match["term"].strip()
                scope = make_scope(act, chunk, introducer["scope"] if introducer else scope_qualifier(lead))
                yield Definition(term, "explicit", chunk, left + content_start, right,
                                 left + content_start + match.end(), right, scope)

        for match in alias_matches(sentence, quote_starts):
            alias_lead = (match["lead"] or "").strip()
            if (match["verb"] is None or match["verb"].endswith("하는")) and not alias_lead.startswith("이하"):
                continue
            phrase_start = match.start()
            anchor = sentence[:phrase_start].rstrip()
            if not anchor or (not alias_lead and not anchor.endswith(("을", "를", "이", "가", "(", "（"))):
                # Also allow “이하 X” split after a definition in an adjacent raw table row.
                if not alias_lead:
                    continue
            prefix_end = len(anchor.rstrip("(（ "))
            before = sentence[:prefix_end]
            if any(before.rstrip().endswith(ending) for ending in ("은 다음과 같", "에 관한 규정 중")):
                continue
            meaning_start = content_start if content_start < prefix_end else 0
            quote_end = match.end()
            following = alias_lead.startswith("이하")
            after = AFTER_ALIAS.match(text, left + quote_end)
            if after:
                alias_lead = after["scope"]
                quote_end = after.end() - left
                following = True
            else:
                closing = re.match(r"\s*[)）]", sentence[quote_end:])
                if closing:
                    quote_end += closing.end()
            qualifier = scope_qualifier(alias_lead)
            if not qualifier and alias_lead not in ("", "이하", "이하 각각", "이하 통틀어", "이하에서는"):
                qualifier = alias_lead.removeprefix("이하").strip()
            scope = make_scope(act, chunk, qualifier, following=following or not qualifier)
            for term in term_values(match["terms"]):
                yield Definition(term, "abbreviation", chunk, left + meaning_start, left + quote_end,
                                 left + meaning_start, left + prefix_end, scope)


def deleted(chunk):
    if chunk is None:
        return False
    prefix = LABEL if any(chunk.point[1:]) else ARTICLE_LEAD
    raw = " ".join(value for _, _, value in chunk.parts)
    return bool(DELETION.fullmatch(prefix.sub("", raw, count=1)))


def inventory(acts):
    per_act = {}
    for act in acts.values():
        leads = {}
        definitions = []
        chunks_by_article = defaultdict(list)
        for chunk in act.chunks:
            if chunk.section == "body":
                article = act.articles.get(chunk.point[0], {})
                head = article.get((chunk.point[0], 0, 0, 0))
                if deleted(head) or deleted(chunk) or chunk.point[0] in act.stubs:
                    continue
                chunks_by_article[chunk.point[0]].append(chunk)
                lead = " ".join(leads.get(chunk.point[:depth], "") for depth in (1, 2)
                                if any(chunk.point[depth:]))
                if not chunk.point[2] and not chunk.point[3]:
                    depth = 2 if chunk.point[1] else 1
                    previous = leads.get(chunk.point[:depth], "")
                    leads[chunk.point[:depth]] = f"{previous} {chunk.text}"
            else:
                lead = ""
            if ('"' in chunk.text or "“" in chunk.text or "‘" in chunk.text or "'" in chunk.text
                    or DEFINITION_TITLE.search(chunk.title) or DEFINITION_LEAD.search(lead)
                    or SCOPE_QUALIFIER.search(chunk.text)):
                definitions.extend(syntactic_definitions(act, chunk, lead))
        for definition in definitions:
            chunk = definition.chunk
            if (chunk.section == "body" and definition.kind == "explicit" and
                    re.search(r"다음\s*각\s*(?:항|호|목)", definition.meaning)):
                depth = max((i + 1 for i, value in enumerate(chunk.point) if value), default=0)
                definition.children = [child for child in chunks_by_article[chunk.point[0]]
                                       if child.point[:depth] == chunk.point[:depth]
                                       and any(child.point[depth:])]
        per_act[act.id] = definitions
    return per_act


@dataclass
class Citation:
    name: str
    start: int
    end: int
    point: tuple
    historical: bool


def citations(text, citing_title, origin):
    last = None
    for match in CITATION.finditer(text):
        point = point_from_match(match)
        name = match["name"]
        relative = match["relative"]
        historical = bool(OLD_PREFIX.search(text[max(0, match.start() - 28):match.start()]))
        if name:
            name = name[1:-1]
        elif relative:
            if last is None:
                continue
            name = last.name
            relative = norm_name(relative)[-1]
            if relative in "조항":
                point = (last.point[0], point[1] or (last.point[1] if relative == "항" else 0),
                         point[2], point[3])
            historical = last.historical
        elif last and CITATION_JOIN.fullmatch(text[last.end:match.start()]):
            name = last.name
            historical = last.historical
            if not point[0]:
                point = (last.point[0], point[1] or (last.point[1] if point[2] else 0), point[2], point[3])
        else:
            if not any(point):
                continue
            name = citing_title
            if not point[0]:
                point = (origin[0], point[1] or origin[1], point[2], point[3])
        last = Citation(name, match.start(), match.end(), point, historical)
        yield last


def term_pattern(term):
    words = re.split(r"\s+", term)
    return r"\s*".join(re.escape(word) for word in words)


def starts_with_term(term, text):
    return re.match(term_pattern(term) + SUFFIX, text) is not None


def imported_term(definition, tail, known):
    tail = re.sub(r'^\s*(?:그\s+|해당\s+)?["“‘]?', "", tail)
    if definition and starts_with_term(definition.term, tail):
        return definition.term
    if known:
        # Match the longest named concept first when there are nested names.
        first = re.match(r"[가-힣A-Za-z0-9]", tail)
        if first:
            for term in known.get(first[0], ()):
                if starts_with_term(term, tail):
                    return term
    return ""


@dataclass
class Link:
    chunk: Chunk
    definition: Definition | None
    citation: Citation
    start: int
    end: int
    term: str
    direct: bool
    target_id: str | None
    signal: str
    target_evidence: list
    matched_definitions: list

    @property
    def evidence(self):
        return self.chunk.evidence(self.start, self.end)

    def target_row(self):
        point = self.citation.point
        return {"act_id": self.target_id, "act": self.citation.name,
                "article": point[0], "para": point[1], "item": point[2],
                "subitem": chr(point[3]) if point[3] else "",
                "term": self.term, "evidence": self.target_evidence}

    def row(self):
        return {"definition": self.definition.term if self.definition else None, "source": self.evidence,
                "target": self.target_row(), "signal": self.signal, "direct": self.direct}


def target_status(act, point):
    """Check exact selectors. Retain nearby text when a selector fails."""
    if not point[0]:
        return "", []
    clauses = act.articles.get(point[0])
    if clauses is None:
        return "articleMissing", []
    for depth, label in enumerate(("article", "para", "item", "subitem"), 1):
        if not point[depth - 1]:
            continue
        key = (*point[:depth], *((0,) * (4 - depth)))
        if key not in clauses:
            # Supply the same numbered item in another paragraph, if present.
            alternate = [chunk for loc, chunk in clauses.items() if chunk and
                         contains_point((point[0], 0, point[2], point[3]), loc)]
            head = clauses.get((point[0], 0, 0, 0))
            nearby = [head] if head else []
            if point[1] and (paragraph := clauses.get((point[0], point[1], 0, 0))):
                nearby.append(paragraph)
            return label + "Missing", (nearby + [chunk for chunk in alternate if chunk not in nearby])[:4]
        chunk = clauses[key]
        if deleted(chunk):
            return label + "Deleted", [chunk]
        if depth == 1 and point[0] in act.stubs:
            return "articleMoved", [chunk]
    return "", [chunk for loc, chunk in clauses.items() if chunk and contains_point(point, loc)]


def term_index(definitions):
    terms = defaultdict(list)
    for term in sorted({d.term for d in definitions}, key=lambda term: (-len(term), term)):
        if term:
            terms[term[0]].append(term)
    return terms


def compact_evidence(chunks, limit=4):
    return [span for chunk in chunks[:limit] for span in chunk.evidence()]


def classify_link(chunk, definition, citation, op, tail, direct, acts, names, current_names,
                  definitions, vocabularies, start, end):
    key = norm_name(citation.name)
    target_id = names.get(key)
    target_act = acts.get(target_id)
    vocab = vocabularies.get(target_id)
    term = imported_term(definition, tail, vocab)
    point = citation.point
    matched = []
    target_evidence = []
    if citation.historical or chunk.section != "body":
        signal = "differentVersionContext"
    elif target_act is None:
        if key in current_names:
            signal = "outsideCorpus"
        elif citation.name.endswith(("법", "법률", "헌법")):
            signal = "actMissing"
        else:
            signal = "unresolvedTitle"
    else:
        signal, nearby = target_status(target_act, point)
        if signal:
            target_evidence = compact_evidence(nearby)
        elif term:
            target_rows = definitions[target_id]
            key_term = norm_name(term)
            matched = [row for row in target_rows if row.chunk.section == "body" and row.key == key_term
                       and contains_point(point, row.chunk.point)]
            # A term can be anchored by an operative provision rather than a quoted
            # definition. Use strong named mismatches to queue a reading.
            if not matched and direct and point[0] and op != "에 따라":
                named_here = [row for row in target_rows if row.chunk.section == "body"
                              and row.kind == "explicit" and contains_point(point, row.chunk.point)]
                term_elsewhere = [row for row in target_rows if row.chunk.section == "body"
                                  and row.kind == "explicit" and row.key == key_term]
                main_term = definition is not None and key_term == definition.key
                literal = any(re.search(r"(?<![가-힣A-Za-z0-9_])" + term_pattern(term) + SUFFIX, row.text)
                              for row in nearby)
                if named_here or term_elsewhere or (main_term and not literal):
                    signal = "termNotDefined"
                    target_evidence = (compact_evidence(nearby, 2) +
                                       [span for row in term_elsewhere[:2] for span in row.evidence])
    return Link(chunk, definition, citation, start, end, term, direct, target_id, signal or "resolved",
                target_evidence, matched)


def collect_links(acts, names, current_names, definitions):
    vocabularies = {lid: term_index(d for d in rows if d.chunk.section == "body")
                    for lid, rows in definitions.items()}
    links = []
    for act in acts.values():
        # Inline imports can be part of an explicit definition as well as of its alias.
        units = defaultdict(list)
        for definition in definitions[act.id]:
            for chunk, left, right in definition.parts_of_meaning():
                units[id(chunk)].append((definition, left, right))
        seen = set()
        for chunk in act.chunks:
            owns_definitions = units.get(id(chunk), ())
            if not owns_definitions and ("「" not in chunk.text and "『" not in chunk.text):
                continue
            has_general_import = GENERAL_IMPORT.search(chunk.text) and (
                DEFINITION_TITLE.search(chunk.title) or DEFINITION_LEAD.search(chunk.text))
            spans = list(owns_definitions)
            if has_general_import:
                spans.append((None, 0, len(chunk.text)))
            for definition, left, right in spans:
                text = chunk.text[left:right]
                matches = list(citations(text, act.title, chunk.point))
                for index, citation in enumerate(matches):
                    same_act = norm_name(citation.name) == norm_name(act.title)
                    if not definition and same_act:
                        continue
                    end = citation.end
                    for following in matches[index + 1:]:
                        if not CITATION_JOIN.fullmatch(text[end:following.start]):
                            break
                        end = following.end
                    operator = IMPORT.match(text, end)
                    if not operator:
                        continue
                    if not citation.point[0] and same_act:
                        continue
                    before = LABEL.sub("", text[:citation.start], count=1).strip()
                    direct = not before or bool(re.fullmatch(r"(?:다음\s*각\s*[호목]의\s*어느\s*하나에\s*해당하는\s*)?", before))
                    tail = text[operator.end():]
                    own_text = definition and definition.chunk is chunk
                    link = classify_link(chunk, definition, citation, " ".join(operator["op"].split()),
                                         tail, direct, acts, names, current_names, definitions, vocabularies,
                                         definition.start if own_text else citation.start + left,
                                         definition.end if own_text else right)
                    if definition:
                        definition.imports.append((link, left + citation.start, left + operator.end()))
                    if not same_act:
                        signature = (id(chunk), left + citation.start, citation.name, citation.point)
                        if signature not in seen:
                            seen.add(signature)
                            links.append(link)
    return links


def candidate(kind, term, sources, target, **detail):
    quote = sources[0]["quote"]
    identity = [kind, term, [[span[key] for key in
                 ("act_id", "article", "para", "item", "subitem", "section", "quote")]
                for span in sources]]
    if target:
        identity.append([target.get(key) for key in ("act", "article", "para", "item", "subitem", "term")])
    digest = hashlib.sha256(json.dumps(identity, ensure_ascii=False).encode("utf-8")).hexdigest()[:16]
    return {
        "id": f"DEF-{digest}", "kind": kind, "family": "reference" if kind == REFERENCE else "logic",
        "basis": "mechanical", "grade": "candidate", "term": term,
        "citing_id": sources[0]["act_id"], "citing_art": desig_str(sources[0]["article"])
        if sources[0]["article"] else "", "quote": quote, "source": sources,
        "target": target, **detail,
    }


def target_definition(row, acts):
    point = row.chunk.point
    return {"act_id": row.chunk.act, "act": acts[row.chunk.act].title,
            "article": point[0], "para": point[1], "item": point[2],
            "subitem": chr(point[3]) if point[3] else "", "term": row.term,
            "evidence": row.evidence}


def comparison_key(row):
    meaning = row.meaning
    if row.kind == "abbreviation":
        # Leave the antecedent intact for the reader. Trim only its enclosing
        # definition introducer when that introducer is itself explicit.
        match = FORWARD.match(meaning)
        if match:
            meaning = meaning[match.end():]
    return norm_name(meaning.strip(" .()"))


def conflicts(acts, definitions):
    for rows in definitions.values():
        by_term = defaultdict(list)
        for row in rows:
            if row.chunk.section == "body":
                by_term[row.key].append(row)
        for terms in by_term.values():
            for left, right in combinations(terms, 2):
                if left.chunk is right.chunk and left.start == right.start:
                    continue
                if not left.scope.overlaps(right.scope) or comparison_key(left) == comparison_key(right):
                    continue
                yield candidate(CONFLICT, left.term, left.evidence, target_definition(right, acts),
                                definitions=[left.row(), right.row()])


def term_mention_pattern(rows):
    terms = sorted({row.term for row in rows}, key=lambda term: (-len(term), term))
    alternatives = "|".join(map(term_pattern, terms))
    return re.compile(r"(?<![가-힣A-Za-z0-9_])(" + alternatives + ")" + SUFFIX)


def add_dependency(graph, source, target, ids, evidence):
    graph[ids[id(source)]].setdefault(ids[id(target)], evidence)


def dependency_graph(definitions):
    all_rows = [row for rows in definitions.values() for row in rows if row.chunk.section == "body"]
    ids = {id(row): index for index, row in enumerate(all_rows)}
    graph = defaultdict(dict)
    for rows in definitions.values():
        local = [row for row in rows if row.chunk.section == "body"]
        if not local:
            continue
        by_term = defaultdict(list)
        for row in local:
            by_term[row.key].append(row)
        mentions = term_mention_pattern(local)
        for source in local:
            imports_by_chunk = defaultdict(list)
            for link, left, right in source.imports:
                for target in link.matched_definitions:
                    add_dependency(graph, source, target, ids, link.evidence)
                end = right
                if link.term and (match := re.match(r'\s*["“‘]?' + term_pattern(link.term) + SUFFIX,
                                                   link.chunk.text[right:])):
                    end += match.end()
                imports_by_chunk[id(link.chunk)].append((left, end))
            for chunk, left, right in source.parts_of_meaning():
                text = chunk.text[left:right]
                # Names inside citations and labels inside another abbreviation
                # declaration are not uses of a term defined by this act.
                masks = [*imports_by_chunk[id(chunk)],
                         *((left + m.start(), left + m.end()) for m in re.finditer(r"「[^」]+」|『[^』]+』", text)),
                         *((left + m.start("terms"), left + m.end("terms")) for m in ALIAS.finditer(text)
                           if m["lead"] and m["lead"].lstrip().startswith("이하"))]
                if source.kind == "abbreviation":
                    marker = FORWARD.match(text)
                    if marker:
                        text = " " * marker.end() + text[marker.end():]
                for match in mentions.finditer(text):
                    start, end = left + match.start(), left + match.end()
                    if any(begin <= start < stop for begin, stop in masks):
                        continue
                    for target in by_term[norm_name(match[1])]:
                        if not any(lo <= chunk.point <= hi for lo, hi in target.scope.ranges):
                            continue
                        if target.kind == "abbreviation" and chunk is target.chunk and start < target.end:
                            continue
                        add_dependency(graph, source, target, ids, chunk.evidence(start, end))
    return all_rows, graph


def components(graph):
    """Return strongly connected components without a recursion limit."""
    reverse = defaultdict(set)
    for node, edges in graph.items():
        for neighbor in edges:
            reverse[neighbor].add(node)
    finished = []
    seen = set()
    for node in graph:
        if node in seen:
            continue
        stack = [(node, iter(graph.get(node, ())))]
        seen.add(node)
        while stack:
            current, edges = stack[-1]
            neighbor = next(edges, None)
            if neighbor is None:
                finished.append(current)
                stack.pop()
            elif neighbor not in seen:
                seen.add(neighbor)
                stack.append((neighbor, iter(graph.get(neighbor, ()))))
    seen.clear()
    for node in reversed(finished):
        if node in seen:
            continue
        group = [node]
        seen.add(node)
        for current in group:
            for predecessor in sorted(reverse[current]):
                if predecessor not in seen:
                    seen.add(predecessor)
                    group.append(predecessor)
        yield sorted(group)


def cycles(acts, definitions):
    rows, graph = dependency_graph(definitions)
    # A component is a reading unit. Keep all the in-component edges, so an
    # overlapping self-cycle or a longer cycle has the same source dossier.
    for indices in components(graph):
        if len(indices) == 1 and indices[0] not in graph[indices[0]]:
            continue
        selected = [rows[index] for index in indices]
        first, last = selected[0], selected[-1]
        edges = [{"from": i, "to": j, "source": graph[left][right]}
                 for i, left in enumerate(indices) for j, right in enumerate(indices) if right in graph[left]]
        yield candidate(CYCLE, first.term, first.evidence, target_definition(last, acts),
                        definitions=[row.row() for row in selected], dependency_evidence=edges)


def reference_candidates(links):
    for link in links:
        if link.signal not in ("resolved", "differentVersionContext", "outsideCorpus", "unresolvedTitle"):
            yield candidate(REFERENCE, link.definition.term if link.definition else link.term,
                            link.evidence, link.target_row(), signal=link.signal,
                            definition_source=link.definition.evidence if link.definition else [])


def corpus():
    index = read_json(API / "index.json")
    expected = {row["법령ID"] for row in index if row["현행연혁코드"] == "현행"
                and row["법령구분명"] in ("법률", "헌법")}
    paths = {path.stem: path for path in API.glob("*.json") if re.fullmatch(r"\d{6}", path.stem)}
    if paths.keys() != expected:
        raise ValueError(f"Snapshot IDs differ from index: missing={sorted(expected - paths.keys())}, "
                         f"extra={sorted(paths.keys() - expected)}")
    acts = {lid: load_act(paths[lid]) for lid in sorted(expected)}
    names = {norm_name(act.title): act.id for act in acts.values()}
    if len(names) != len(acts):
        raise ValueError("Ambiguous act titles in the snapshot")
    if "대한민국헌법" in names:
        names["헌법"] = names["대한민국헌법"]
    current_names = {norm_name(row["법령명한글"]) for row in index if row["현행연혁코드"] == "현행"}
    return acts, names, current_names


def compute():
    acts, names, current_names = corpus()
    definitions = inventory(acts)
    links = collect_links(acts, names, current_names, definitions)
    raw = [*conflicts(acts, definitions), *cycles(acts, definitions), *reference_candidates(links)]
    candidates = {}
    for row in raw:
        row["citing_title"] = acts[row["citing_id"]].title
        candidates.setdefault(row["id"], row)
    ordered = sorted(candidates.values(), key=lambda row: (
        row["kind"], row["citing_id"], row["source"][0]["article"], row["source"][0]["para"],
        row["source"][0]["item"], row["id"],
    ))
    return acts, definitions, links, ordered


def summarize(acts, definitions, links, candidates):
    return {
        "ref_date": REF_DATE, "acts": len(acts), "articles": sum(len(act.articles) for act in acts.values()),
        "definitions": sum(map(len, definitions.values())),
        "forms": dict(Counter(row.kind for rows in definitions.values() for row in rows)),
        "by_section": dict(Counter(row.chunk.section.split(":")[0] for rows in definitions.values() for row in rows)),
        "borrowed_references": len(links), "reference_signals": dict(Counter(link.signal for link in links)),
        "candidates": dict(Counter(row["kind"] for row in candidates)),
    }


def walk_evidence(value):
    if isinstance(value, dict):
        if {"act_id", "path", "start", "end", "quote"} <= value.keys():
            yield value
        else:
            for child in value.values():
                yield from walk_evidence(child)
    elif isinstance(value, (list, tuple)):
        for child in value:
            yield from walk_evidence(child)


def verify(acts, definitions, links, candidates):
    expected = json.loads(json.dumps(candidates, ensure_ascii=False))
    if read_json(CANDIDATES) != expected:
        raise ValueError("Candidate list differs from the snapshot. Regenerate it and review changes.")
    readings = read_json(READING)
    if readings["ref_date"] != REF_DATE or readings["reading_pass"] != 1:
        raise ValueError("Reading snapshot date or pass does not match")
    by_id = {row["id"]: row for row in expected}
    seen = set()
    quotes = defaultdict(set)

    def check_evidence(value):
        for span in walk_evidence(value):
            if not span["quote"].strip() or span["act_id"] not in acts:
                raise ValueError(f"Invalid evidence: {span}")
            quotes[span["act_id"]].add((tuple(span["path"]), span["start"], span["end"], span["quote"]))

    expected_summary = summarize(acts, definitions, links, candidates)
    if read_json(OUTPUT / "summary.json") != expected_summary:
        raise ValueError("Definition summary differs from the snapshot")
    inventories = {
        "definitions.jsonl": (row.row() for rows in definitions.values() for row in rows),
        "borrowed.jsonl": (link.row() for link in links),
    }
    for filename, expected_rows in inventories.items():
        with (OUTPUT / filename).open(encoding="utf-8") as stream:
            for number, (line, row) in enumerate(zip_longest(stream, expected_rows), 1):
                if line is None or row is None or line != json.dumps(row, ensure_ascii=False) + "\n":
                    raise ValueError(f"Inventory differs at {filename}:{number}")
                check_evidence(row)
    for link in links:
        check_evidence(link.row())
    for row in candidates:
        check_evidence(row)

    kept = Counter()
    metadata = ("family", "kind", "term", "quote", "citing_id", "citing_title", "citing_art", "source", "target")
    for row in readings["verdicts"]:
        cid = row["id"]
        if cid in seen or cid not in by_id:
            raise ValueError(f"Duplicate or unknown reading ID {cid}")
        seen.add(cid)
        source = by_id[cid]
        if row["grade"] not in {"probable", "excluded"} or row["basis"] != "reading":
            raise ValueError(f"Invalid first-reading grade or basis: {cid}")
        if any(row[key] != source[key] for key in metadata):
            raise ValueError(f"Reading does not match candidate {cid}")
        if not re.search(r"[가-힣]", row["note"]):
            raise ValueError(f"Missing Korean reading note: {cid}")
        check_evidence(row)
        kept[row["kind"]] += row["grade"] == "probable"
    if seen != by_id.keys():
        raise ValueError(f"Unread candidates: {sorted(by_id.keys() - seen)}")
    for lid, spans in quotes.items():
        root = read_json(API / f"{lid}.json")
        for path, start, end, excerpt in spans:
            raw = root
            for key in path:
                raw = raw[key]
            if raw[start:end] != excerpt:
                raise ValueError(f"Non-verbatim quote at {lid} {path}")
    print(json.dumps({"read": len(seen), "kept": dict(kept),
                      "verified_quote_spans": sum(map(len, quotes.values()))}, ensure_ascii=False))


def show(ids):
    rows = {row["id"]: row for row in read_json(CANDIDATES)}
    for cid in ids:
        row = rows[cid]
        print(json.dumps(row, ensure_ascii=False, indent=1))
        locations = {}
        for span in walk_evidence(row):
            lid = span["act_id"]
            if span["section"] == "body":
                locations.setdefault(lid, set()).add(span["article"])
        target = row.get("target") or {}
        if target.get("act_id") and target.get("article"):
            locations.setdefault(target["act_id"], set()).add(target["article"])
        for lid, articles in locations.items():
            act = load_act(API / f"{lid}.json")
            for article in sorted(articles):
                chunks = [chunk for chunk in act.chunks if chunk.point[0] == article and chunk.section == "body"]
                print(f"\n{act.title} {desig_str(article)}")
                for chunk in chunks:
                    for _, _, text in chunk.parts:
                        print(text)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--verify", action="store_true", help="verify the saved candidates and first readings")
    mode.add_argument("--show", nargs="+", metavar="ID", help="show a candidate and its source and target articles")
    args = parser.parse_args()
    if args.show:
        show(args.show)
        return
    acts, definitions, links, candidates = compute()
    if args.verify:
        verify(acts, definitions, links, candidates)
        return
    OUTPUT.mkdir(parents=True, exist_ok=True)
    summary = summarize(acts, definitions, links, candidates)
    write_lines(OUTPUT / "definitions.jsonl", (row.row() for rows in definitions.values() for row in rows))
    write_lines(OUTPUT / "borrowed.jsonl", (link.row() for link in links))
    write_json(OUTPUT / "summary.json", summary)
    write_json(CANDIDATES, candidates)
    print(json.dumps(summary, ensure_ascii=False))


if __name__ == "__main__":
    main()
