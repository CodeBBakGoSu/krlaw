"""Parse numbered 호/목 and references in the current DRF 조문 text.

Generate with `python3 scripts/homok.py`.
Verify after the first reading with `python3 scripts/homok.py --verify`.

data/homok/<law_id>.json contains units and citation occurrences for one act.
An address is (art, para, ho, mok). Article and item designations use n*100+m,
where m is the branch number. Zero and "" mean an absent level. Each unit
holds its original strings in parts. The instance field distinguishes repeated
addresses. A citation's span is a half-open Python character offset in the
indicated source part. Occurrences in the main 조문 text name an item or subitem.
Each named endpoint of a range is an occurrence. Annexes, addenda, amendment
text and quoted replacement strings are outside the main-text corpus.

Candidates are structural misses at the item/subitem level. Article and
paragraph failures are still recorded in the occurrence data. Unresolved
occurrences carry a reason and whatever portion of the target was parsed.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
from collections import Counter
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import NamedTuple

from krlaw import ANNOT, CIRCLED, DATA, OLD_LAW_PREFIX, QUOTED, RESULTS, desig, norm_name
from law_api import API, as_list, texts

OUT = DATA / "homok"
CANDIDATES = RESULTS / "candidates" / "homok.json"
READING = RESULTS / "verify" / "homok_reading.json"
AS_OF = "2026-12-10"
SCHEMA_VERSION = 1

MOKS = "가나다라마바사아자차카타파하거너더러머버서어저처커터퍼허고노도로모보소오조초코토포호구누두루무부수우주추쿠투푸후그느드르므브스으즈츠크트프흐기니디리미비시이지치키티피히"
LEVELS = ("art", "para", "ho", "mok")
STATUS_LEVELS = ("article", "para", "ho", "mok")
NUM = r"제\s*[0-9]+\s*"
BRANCH = r"(?:\s*의\s*[0-9]+(?![0-9]|\s*(?:분의|배|명|년|개월|일\s)))?"
REL = r"(?:같은\s*|동\s*|이\s+|전\s*|그\s+)"
# Keep particles in the source text, outside the designation. Old acts also
# join some of these particles directly to the following word.
END = (
    r"(?=$|[^가-힣]|(?:까지[의에와과는를]|부터는|부터|까지|에도|에서|로서|으로|은|는|이|가|을|를|의|에|와|과|이나|나|로|만|중|외)"
    r"(?![가-힣])|외의|의규정|에의|에따른|에서정하는|중에서|제\s*[0-9]|(?:동|같은\s*)[조항호목]|["
    + MOKS + r"]\s*목)"
)
ART = rf"(?:{NUM}조{BRANCH}|{REL}조{END})"
PARA = rf"(?:{NUM}항|{REL}항{END})"
HO = rf"(?:(?:제\s*)?[0-9]+\s*(?:호(?:\s*의[0-9]+)?|의\s*[0-9]+\s*호)|{REL}호{END})"
MOK_NUMBER = rf"[{MOKS}]\s*목"
MOK = rf"(?:{REL}목|{MOK_NUMBER}){END}"
START = rf"(?:{NUM}|(?<![0-9가-힣A-Za-z])[0-9]+\s*호|(?<![가-힣A-Za-z])(?:{REL}[조항호목]|{MOK}))"
LAW = (
    r"(?:「[^」\n]+」|『[^』\n]+』|｢[^｣\n]+｣)\s*(?:시행\s*(?:령|규칙))?"
    r"|(?<![가-힣])(?:같은\s*법(?:률)?|동\s*법|이\s*법)(?:\s*(?:의\s*)?시행\s*(?:령|규칙))?"
    r"(?=$|[^가-힣]|의|제[0-9])"
    r"|(?<![가-힣])(?:같은\s*|동\s*)(?:영|규칙)(?=$|[^가-힣]|의|제[0-9])"
)
SCAN = re.compile(
    rf"(?P<law>{LAW})|(?P<open>[(\[])|(?P<close>[)\]])|"
    rf"(?={START})(?=(?:{ART}|{PARA}|{HO}|{MOK}))"
    rf"(?P<art>{ART})?(?:\s*(?P<para>{PARA}))?(?:\s*(?P<ho>{HO}))?(?:\s*(?P<mok>{MOK}))?"
)
DELETED = re.compile(r"삭제\s*(?:<[^>]*>\s*)?(?:\[[^\]]*\]\s*)*")
ART_PREFIX = re.compile(rf"^\s*{NUM}조{BRANCH}")
HO_LABEL = re.compile(r"([0-9]+)(?:의([0-9]+))?\.")
MOK_LABEL = re.compile(rf"([{MOKS}])\.")
HISTORICAL = re.compile(r"(?<![가-힣])(?:구|종전(?:의)?|舊|(?:개정|폐지|시행)\s*(?:되기\s*)?전의)\s*$")
HISTORICAL_VERSION = re.compile(r"\b제[0-9]+호로\s*(?:개정|폐지|전부개정)\s*되기\s*전")
SUPPLEMENT = re.compile(r"(?:법률\s*제\s*[0-9]+\s*호\s*)?부칙\s*$")
ANNEX = re.compile(r"(?:별(?:표|지)(?:\s*[0-9]+(?:의[0-9]+)?)?|같은\s*표)\s*$")
LAW_END = re.compile(r"(?:법(?:률)?|령|규칙|조약|협약|협정|규정|헌장|의정서)\s*(?:의\s*)?$")
LAW_WORDS = re.compile(r"[가-힣A-Za-z0-9ㆍ·・]+")
ACT_NUMBER = re.compile(r"(?:법률|헌법|법령|대통령령|총리령|부령|규칙|조약|명령|고시|훈령|예규|공고|포고)\s*$")
NON_ITEM_SUFFIX = re.compile(r"(?:선|실|차|증|기|국|함|정|갱|광구|편차)(?=$|[^가-힣]|[은는이가을를에부터])")
MOK_HOMOGRAPHS = {"거목", "고목", "도목", "모목", "비목", "수목", "이목", "조목", "지목", "토목"}
LOWER_NUMBER = re.compile(r"(?<=목)[0-9]+\)|(?<=부터 )[0-9]+\)|(?<=내지 )[0-9]+\)|(?<=에서 )[0-9]+\)")
LIST_GAP = re.compile(
    r"(?:\s|[ㆍ·・∙,/~∼～]|부터|까지|에서|내지|및|또는|혹은|와|과|이나|나|"
    r"본문|단서|전단|후단|중|의(?:\s*규정)?|각\s*[항호목](?:\s*외의\s*부분|의\s*어느\s*하나)?)*"
)
DETAIL_LIST_GAP = re.compile(
    r"\s*(?:까지\s*)?(?:각\s*[항호목]\s*[^.,ㆍ\n()]{0,55}?중|"
    r"(?:에\s*(?:따른|해당하는|규정된)|의)\s*[^.,ㆍ\n()]{1,55}?(?:[,ㆍ]|\s(?:및|또는|혹은)))\s*"
)
PARTITIVE_GAP = re.compile(
    r"\s*(?:까지\s*)?(?:에\s*(?:따라|따른)|의(?:\s*규정에\s*의한)?)\s*[^.,ㆍ\n();]{1,55}?중\s*"
)
CHILD_GAP = re.compile(
    r"\s*(?:(?:까지\s*)?(?:(?:각\s*[항호목]|의|에\s*따른)\s*)"
    r"[^.,ㆍ();\n]{0,65}?)?[(\[]\s*(?:[^.,();\n]{0,45}?의\s*경우에는\s*)?"
)
APPLICATION_GAP = re.compile(r"\s*(?:을|를)\s*준용한다\.\s*이\s*경우\s*")
EXCLUSION_GAP = re.compile(r"\s*(?:을|를)\s*제외하며\s*,\s*")
QUALIFIER_GAP = re.compile(r"\s*(?:의\s*)?(?:부칙\s*)?[(\[]?\s*")
GROUP = re.compile(r"\([^()[\]]*\)|\[[^()[\]]*\]")
NEW_LIST = re.compile(r"다음\s*각\s*[항호목]")
TABLE = re.compile(r"(?ms)^[┌┏][^\n]*\n.*?^[└┗][^\n]*")
TABLE_LABEL = re.compile(
    rf"[│┃][ \t]*(?P<label>(?P<item>[0-9]+(?:의[0-9]+)?)\.|(?P<mok>[{MOKS}])\.)"
    r"(?=[ \t가-힣「『(])"
)
TABLE_HO = re.compile(r"(?m)^[│┃][ \t]*(?P<label>(?P<item>[0-9]+(?:의[0-9]+)?))[ \t]*(?=[│┃])")
TABLE_MOK = re.compile(rf"(?m)^[│┃][ \t]*(?P<label>(?P<mok>[{MOKS}]))[ \t]*(?=[│┃])")
TABLE_HEADER = re.compile(r"[│┃][ \t]*([호목])[ \t]*별[ \t]*[│┃]")
FAULTS = {"hoMissing", "hoDeleted", "mokMissing", "mokDeleted"}


class Address(NamedTuple):
    art: int = 0
    para: int = 0
    ho: int = 0
    mok: str = ""

    def through(self, level: int) -> Address:
        return Address(*self[:level])

    @property
    def level(self) -> int:
        return 4 if self.mok else 3 if self.ho else 2 if self.para else 1

    @property
    def parent(self) -> Address:
        return self.through(self.level - 1)

    def json(self) -> dict:
        return self._asdict()


@dataclass
class Unit:
    address: Address
    parts: list[str]
    label: str
    deleted: bool
    moved: bool = False
    in_force_from: str = ""
    instance: int = 0
    table: bool = False
    table_regions: dict[int, list[tuple[int, int]]] = field(default_factory=dict)


@dataclass(frozen=True)
class Law:
    title: str
    law_id: str | None = None
    reason: str | None = None


@dataclass
class Act:
    law: Law
    aliases: tuple[str, ...]
    promulgation: str
    effective: str
    units: list[Unit] = field(default_factory=list)
    by_address: dict[Address, list[Unit]] = field(default_factory=dict)
    previous: dict[Address, Address] = field(default_factory=dict)
    numbered: set[int] = field(default_factory=set)


def add_unit(
    act: Act, address: Address, value, label: str, in_force_from: str = "", moved: bool = False,
    table: bool = False,
) -> Unit:
    parts = texts(value)
    body = parts[0].strip().removeprefix(label).strip() if parts else ""
    if table:
        if not label.endswith("."):
            body = body.lstrip("│┃").strip()
        body = re.split("[│┃\n]", body, maxsplit=1)[0].strip()
    variants = act.by_address.setdefault(address, [])
    unit = Unit(address, parts, label, bool(DELETED.fullmatch(body)), moved, in_force_from, len(variants), table)
    variants.append(unit)
    act.units.append(unit)
    return unit


def add_table_units(act: Act, unit: Unit) -> None:
    """Read enumeration labels in the DRF box-drawing tables in 조문 text."""
    for part, raw in enumerate(unit.parts):
        for table in TABLE.finditer(raw):
            key = unit.address
            rows = []
            labels = list(TABLE_LABEL.finditer(raw, table.start(), table.end()))
            header = TABLE_HEADER.search(raw, table.start(), table.end())
            if header:
                column = TABLE_HO if header[1] == "호" else TABLE_MOK
                labels.extend(column.finditer(raw, table.start(), table.end()))
                labels.sort(key=lambda label: label.start())
            for label in labels:
                groups = label.groupdict()
                if groups.get("item") and not unit.address.ho:
                    key = unit.address._replace(ho=designation(groups["item"], 3))
                    rows.append((key, label))
                elif groups.get("mok") and key.ho:
                    rows.append((key._replace(mok=groups["mok"]), label))
            if not rows:
                continue
            unit.table_regions.setdefault(part, []).append((rows[0][1].start(), table.end()))
            for i, (key, label) in enumerate(rows):
                end = rows[i + 1][1].start() if i + 1 < len(rows) else table.end()
                add_unit(act, key, raw[label.start("label"):end], label["label"], table=True)


def load_act(path: Path) -> Act:
    raw = json.loads(path.read_text(encoding="utf-8"))["법령"]
    info = raw["기본정보"]
    if info["법령ID"] != path.stem:
        raise ValueError(f"{path.name}: 법령ID does not match filename")
    law = Law(info["법령명_한글"], path.stem)
    aliases = (info.get("법령명약칭") or "",)
    if law.title == "대한민국헌법":
        aliases += ("헌법",)
    act = Act(law, aliases, info["공포번호"], info["시행일자"])
    for row in as_list((raw.get("조문") or {}).get("조문단위")):
        if row["조문여부"] != "조문":
            continue
        art = desig(int(row["조문번호"]), int(row.get("조문가지번호") or 0))
        head = row["조문내용"]
        title = row.get("조문제목", "")
        heading = ART_PREFIX.match(head)
        if not heading:
            raise ValueError(f"{path.name}: no article label for {art}")
        label = heading[0].strip()
        if title and head[heading.end():].startswith(f"({title})"):
            label += f"({title})"
        paras = as_list(row.get("항"))
        moved = not paras and head.strip() == heading[0].strip()
        article = add_unit(act, Address(art), head, label, row.get("조문시행일자", ""), moved)
        # A titled article is scanned from just after its number. Its title
        # can itself contain a citation.
        article.label = heading[0].strip()
        add_table_units(act, article)
        for paragraph in paras:
            label = (paragraph.get("항번호") or "").strip()
            para = CIRCLED.get(label, 0)
            if label and not para:
                para = int(label.removeprefix("<").removesuffix(">"))
            if para:
                act.numbered.add(art)
                unit = add_unit(act, Address(art, para), paragraph.get("항내용"), label)
                add_table_units(act, unit)
            for item in as_list(paragraph.get("호")):
                label = item["호번호"].strip()
                tag = HO_LABEL.fullmatch(label)
                branch = int(item.get("호가지번호") or tag[2] or 0)
                number = int(tag[1])
                ho = desig(number, branch)
                label = f"{number}의{branch}." if branch else label
                unit = add_unit(act, Address(art, para, ho), item.get("호내용"), label)
                add_table_units(act, unit)
                for subitem in as_list(item.get("목")):
                    label = subitem["목번호"].strip()
                    mok = MOK_LABEL.fullmatch(label)[1]
                    add_unit(act, Address(art, para, ho, mok), subitem.get("목내용"), label)
    last: dict[Address, Address] = {}
    for key in act.by_address:
        if key.parent in last:
            act.previous[key] = last[key.parent]
        last[key.parent] = key
    return act


def load_names(acts: dict[str, Act]) -> dict[str, Law]:
    names = {}
    index = API / "index.json"
    if index.exists():
        for row in json.loads(index.read_text(encoding="utf-8")):
            law_id, title = row["법령ID"], row["법령명한글"]
            law = Law(title, law_id, "actOutOfCorpus")
            for name in (title, row.get("법령약칭명") or ""):
                if name:
                    names.setdefault(norm_name(name), law)
    for act in acts.values():
        for alias in act.aliases:
            if alias:
                names[norm_name(alias)] = act.law
    names.update((norm_name(act.law.title), act.law) for act in acts.values())
    return names


@dataclass(frozen=True)
class Target:
    law: Law
    key: Address = Address()
    reason: str | None = None


@dataclass(frozen=True)
class Occurrence:
    target: Target
    part: int
    start: int
    end: int


@dataclass
class Frame:
    last: Occurrence | None = None
    by_level: dict[int, Target] = field(default_factory=dict)
    named_law: Law | None = None
    law_end: int = -1
    law_part: int = -1

    def remember(self, ref: Occurrence, expression: re.Match) -> None:
        self.last = ref
        for level, value in enumerate(ref.target.key, 1):
            if value and (expression[LEVELS[level - 1]] or level not in self.by_level):
                self.by_level[level] = ref.target


def first_law(frames: list[Frame]) -> Law | None:
    return next((frame.named_law for frame in frames if frame.named_law), None)


def law_token(token: str, preceding: str, act: Act, frames: list[Frame], names: dict[str, Law]) -> Law:
    if token[0] in "「『｢":
        stop = max(token.rfind(mark) for mark in "」』｣")
        title = token[1:stop] + token[stop + 1:]
        law = names.get(norm_name(title), Law(title, reason="actNameUnresolved"))
        if HISTORICAL.search(preceding):
            law = replace(law, reason="historicalAct")
        return law
    name = norm_name(token)
    law = act.law if name.startswith("이법") else first_law(frames)
    if name.endswith(("시행령", "시행규칙")):
        suffix = "시행령" if name.endswith("시행령") else "시행규칙"
        if law:
            title = f"{law.title} {suffix}"
            return names.get(norm_name(title), Law(title, reason="actOutOfCorpus"))
    if name in ("같은영", "동영", "같은규칙", "동규칙"):
        if law and not law.title.endswith(("령", "규칙")):
            return Law(token, reason="actOutOfCorpus")
    return law or Law(token, reason="noActAntecedent")


def unquoted_law(prefix: str, names: dict[str, Law]) -> Law | None:
    ending = LAW_END.search(prefix)
    if not ending:
        return None
    words = list(LAW_WORDS.finditer(prefix[:ending.end()]))
    name_end = words[-1].end()
    if words[-1][0] == "의":
        name_end = words[-2].end() if len(words) > 1 else name_end
    for start in words:
        name = prefix[start.start():name_end]
        if (law := names.get(norm_name(name))) is not None:
            return replace(law, reason="historicalAct") if OLD_LAW_PREFIX.search(prefix[:start.start()]) else law
    name = words[-1][0]
    if name in {"시행령", "대통령령", "시행규칙", "부령", "총리령", "명령"}:
        return Law(name, reason="actOutOfCorpus")
    if name.endswith(("법률", "조약", "협약", "협정")) or (
        len(name) > 2 and name.endswith("법") and name not in {"방법", "불법", "위법", "적법", "편법"}
    ):
        return Law(name, reason="actNameUnresolved")
    return None


def without_groups(value: str) -> str:
    while "(" in value or "[" in value:
        reduced = GROUP.sub("", value)
        if reduced == value:
            break
        value = reduced
    return value


def coordinated(
    prior: Occurrence | None, part: int, text: str, start: int, level: int, first: str
) -> Target | None:
    if prior is None or prior.part != part:
        return None
    raw_gap = without_groups(text[prior.end:start])
    if NEW_LIST.search(raw_gap):
        return None
    if CHILD_GAP.fullmatch(raw_gap):
        return prior.target
    gap = raw_gap.replace("(", "").replace("[", "")
    if LIST_GAP.fullmatch(gap):
        if not gap.strip() or prior.target.key[level - 1] or re.search(r"각\s*[항호목]|중", gap):
            return prior.target
    elif level >= 3 and (APPLICATION_GAP.fullmatch(gap) or EXCLUSION_GAP.fullmatch(gap)):
        return prior.target
    elif (level, prior.target.key.level) in {(3, 2), (4, 4)} and PARTITIVE_GAP.fullmatch(gap):
        return prior.target
    elif DETAIL_LIST_GAP.fullmatch(gap):
        if level == 1 and first.startswith("제") and prior.target.key.art == designation(first, level):
            return prior.target
        if level >= 3 and (prior.target.key[level - 1] or re.match(r"\s*각\s*[호목]", gap)):
            return prior.target
    return None


def designation(component: str, level: int) -> int | str:
    if level == 4:
        return component[0]
    digits = [int(num) for num in re.findall(r"[0-9]+", component)]
    if level == 2:
        return digits[0]
    return desig(digits[0], digits[1] if len(digits) > 1 else None)


def relative(
    component: str, level: int, act: Act, source: Address, frames: list[Frame]
) -> Target:
    if component.startswith("이"):
        key = source.through(level)
    elif component.startswith("전"):
        key = act.previous.get(source.through(level), Address())
    else:
        for frame in frames:
            if antecedent := frame.by_level.get(level):
                return replace(antecedent, key=antecedent.key.through(level))
        return Target(Law(component), reason="noProvisionAntecedent")
    reason = None if key[level - 1] else "noProvisionAntecedent"
    return Target(act.law, key, reason)


def bind(
    match: re.Match, act: Act, source: Address, part: int, masked: str, frames: list[Frame], names: dict[str, Law]
) -> tuple[Occurrence, str] | None:
    pieces = [(i, match[name]) for i, name in enumerate(LEVELS, 1) if match[name]]
    level, first = pieces[0]
    start = match.start()
    prefix = masked[max(0, start - 160):start]
    prior = next((frame.last for frame in frames if frame.last is not None), None)
    inherited = coordinated(prior, part, masked, start, level, first)

    if level == 3 and re.match(r"[0-9]", first) and inherited is None:
        return None
    if level == 3 and len(pieces) == 1 and re.match(r"(?:제\s*)?[0-9]", first):
        if ACT_NUMBER.search(prefix) or NON_ITEM_SUFFIX.match(masked[match.end():]):
            return None
    if level == 4 and first in MOK_HOMOGRAPHS and inherited is None:
        if source._replace(mok=first[0]) not in act.by_address:
            return None

    law = next(
        (frame.named_law for frame in frames if frame.law_part == part
         and 0 <= frame.law_end <= start
         and QUALIFIER_GAP.fullmatch(without_groups(masked[frame.law_end:start]))),
        None,
    )
    if law and HISTORICAL_VERSION.search(prefix):
        law = replace(law, reason="historicalAct")
    section = SUPPLEMENT.search(prefix) or ANNEX.search(prefix)
    if level == 1 and law is None and re.search(r"[0-9]", first):
        law = unquoted_law(prefix[:section.start()] if section else prefix, names)
        if law and not section:
            frames[0].named_law = law
    if section:
        law = replace(law or act.law, reason="supplementOrAnnex")

    if law is not None:
        target = Target(law)
        form = "qualified"
    elif inherited is not None:
        target = inherited
        form = "coordinated"
    else:
        target = Target(act.law, source.through(level - 1))
        form = "local"
    if level == 1 and HISTORICAL.search(prefix):
        target = replace(target, law=replace(target.law, reason="historicalAct"))
    for level, component in pieces:
        explicit = bool(re.search(r"[0-9]", component)) or (
            level == 4 and not re.fullmatch(rf"{REL}목", component) and re.fullmatch(MOK_NUMBER, component)
        )
        if explicit:
            key = target.key.through(level)._replace(**{LEVELS[level - 1]: designation(component, level)})
            target = replace(target, key=key)
        else:
            target = relative(component, level, act, source, [Frame(by_level={
                i: target for i, value in enumerate(target.key, 1) if value
            }), *frames] if level != pieces[0][0] else frames)
            form = "relative"
    return Occurrence(target, part, start, match.end()), form


def blank(match: re.Match) -> str:
    return " " * len(match[0])


def classify(target: Target, acts: dict[str, Act]) -> tuple[str, str | None, Address | None]:
    key = target.key
    if reason := target.reason or target.law.reason:
        return "unresolved", reason, None
    if not key.art:
        return "unresolved", "noArticleContext", None
    if not key.ho:
        return "unresolved", "noItemContext", None
    act = acts[target.law.law_id]
    for level, value in enumerate(key, 1):
        address = key.through(level)
        if not value:
            if level == 2 and key.art in act.numbered:
                return "unresolved", "paragraphOmitted", None
            continue
        variants = act.by_address.get(address)
        if not variants:
            return STATUS_LEVELS[level - 1] + "Missing", None, address
        if len(variants) > 1:
            return "unresolved", "duplicateTargetUnit", None
        unit = variants[0]
        if unit.deleted or unit.moved:
            return STATUS_LEVELS[level - 1] + "Deleted", None, address
    return "ok", None, None


def references(act: Act, acts: dict[str, Act], names: dict[str, Law]):
    contexts: dict[Address, Frame] = {}
    for unit in act.units:
        key = unit.address
        if unit.deleted or unit.moved:
            continue
        source_contexts = [
            contexts[parent] for level in range(key.level - 1, 0, -1)
            if (parent := key.through(level)) in contexts
        ]
        if (sibling := act.previous.get(key)) in contexts and key.level > 1:
            source_contexts.append(contexts[sibling])
        # Antecedents from other source units have no offsets in this string.
        parents = [Frame(by_level=frame.by_level, named_law=frame.named_law) for frame in source_contexts]
        root = Frame()
        contexts[key] = root
        for part, raw in enumerate(unit.parts):
            masked = LOWER_NUMBER.sub(blank, QUOTED.sub(blank, ANNOT.sub(blank, raw)))
            for start, end in unit.table_regions.get(part, ()):
                masked = masked[:start] + " " * (end - start) + masked[end:]
            if part == 0 and (prefix := re.match(r"\s*" + re.escape(unit.label), masked)):
                masked = " " * prefix.end() + masked[prefix.end():]
            stack = [root]
            for match in SCAN.finditer(masked):
                current = stack[-1]
                if match["open"]:
                    stack.append(Frame())
                    continue
                if match["close"]:
                    if len(stack) > 1:
                        stack.pop()
                        outer = stack[-1]
                        for level, target in current.by_level.items():
                            outer.by_level.setdefault(level, target)
                        if not outer.named_law:
                            outer.named_law = current.named_law
                    continue
                local = list(reversed(stack))
                frames = local + parents
                if match["law"]:
                    current.named_law = law_token(
                        match["law"].rstrip(), masked[max(0, match.start() - 36):match.start()],
                        act, frames, names,
                    )
                    current.law_end, current.law_part = match.end(), part
                    continue
                bound = bind(match, act, key, part, masked, frames, names)
                if bound is None:
                    continue
                ref, form = bound
                current.remember(ref, match)
                if not (match["ho"] or match["mok"]):
                    continue
                status, reason, failed_at = classify(ref.target, acts)
                yield {
                    "source": {"law_id": act.law.law_id, **key.json(), "instance": unit.instance, "part": part,
                               "span": [ref.start, ref.end]},
                    "target": {"law_id": ref.target.law.law_id, "title": ref.target.law.title,
                               **ref.target.key.json()},
                    "citation": raw[ref.start:ref.end],
                    "level": "mok" if match["mok"] else "ho",
                    "form": form,
                    "status": status,
                    "reason": reason,
                    "failed_at": failed_at.json() if failed_at else None,
                }


def candidate(act: Act, row: dict, signature: tuple, ordinal: int) -> dict:
    source = row["source"]
    key = Address(*(source[k] for k in LEVELS))
    raw = act.by_address[key][source["instance"]].parts[source["part"]]
    start, end = source["span"]
    digest = hashlib.sha256(
        json.dumps((*signature, ordinal), ensure_ascii=False).encode("utf-8")
    ).hexdigest()[:16]
    return {
        "id": "HM" + digest,
        "family": "reference",
        "kind": row["status"],
        "basis": "mechanical",
        "grade": "candidate",
        "citing_title": act.law.title,
        "quote": raw[max(0, start - 55):end + 75].strip(),
        **row,
    }


def dump(path: Path, value) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


def check_json(path: Path, expected) -> None:
    if json.loads(path.read_text(encoding="utf-8")) != expected:
        raise ValueError(f"{path.name}: saved output differs from the current parse")


def process(acts: dict[str, Act], write: bool) -> tuple[list[dict], dict]:
    names = load_names(acts)
    stats, statuses, unresolved, levels = Counter(), Counter(), Counter(), Counter()
    candidates = []
    for act in acts.values():
        refs = []
        repeated = Counter()
        for row in references(act, acts, names):
            source = row["source"]
            signature = (act.law.law_id, *(source[k] for k in LEVELS), row["citation"])
            repeated[signature] += 1
            statuses[row["status"]] += 1
            levels[row["level"]] += 1
            if row["reason"]:
                unresolved[row["reason"]] += 1
            if row["status"] in FAULTS:
                finding = candidate(act, row, signature, repeated[signature])
                candidates.append(finding)
                row["candidate_id"] = finding["id"]
            refs.append(row)
        counts = Counter(unit.address.level for unit in act.units)
        stats.update(articles=counts[1], paragraphs=counts[2], items=counts[3], subitems=counts[4])
        stats.update(deleted_items=sum(unit.deleted and unit.address.level == 3 for unit in act.units))
        stats.update(deleted_subitems=sum(unit.deleted and unit.address.level == 4 for unit in act.units))
        stats.update(table_items=sum(unit.table and unit.address.level == 3 for unit in act.units))
        stats.update(table_subitems=sum(unit.table and unit.address.level == 4 for unit in act.units))
        path = OUT / f"{act.law.law_id}.json"
        payload = {
            "schema_version": SCHEMA_VERSION,
            "as_of": AS_OF,
            "law_id": act.law.law_id,
            "title": act.law.title,
            "promulgation": act.promulgation,
            "effective": act.effective,
            "units": [
                {**unit.address.json(), "instance": unit.instance, "parts": unit.parts,
                 "deleted": unit.deleted, "moved": unit.moved, "table": unit.table,
                 "in_force_from": unit.in_force_from or None}
                for unit in act.units
            ],
            "citations": refs,
        }
        if write:
            dump(path, payload)
        else:
            check_json(path, payload)
    total = statuses.total()
    summary = {
        "schema_version": SCHEMA_VERSION,
        "as_of": AS_OF,
        "acts": len(acts),
        **stats,
        "citations": total,
        "item_citations": levels["ho"],
        "subitem_citations": levels["mok"],
        "resolved": total - statuses["unresolved"],
        "unresolved": statuses["unresolved"],
        "statuses": dict(sorted(statuses.items())),
        "unresolved_reasons": dict(sorted(unresolved.items())),
        "candidates": len(candidates),
    }
    return candidates, summary


def verify(acts: dict[str, Act], candidates: list[dict], summary: dict) -> None:
    check_json(CANDIDATES, candidates)
    check_json(OUT / "summary.json", summary)
    reading = json.loads(READING.read_text(encoding="utf-8"))
    rows = reading["rows"]
    expected = {row["id"] for row in candidates}
    if len(expected) != len(candidates) or expected != rows.keys() or reading["as_of"] != AS_OF:
        raise ValueError("reading IDs or snapshot do not match the candidate file")
    grades = Counter()
    for row in candidates:
        verdict = rows[row["id"]]
        source = row["source"]
        key = Address(*(source[k] for k in LEVELS))
        raw = acts[source["law_id"]].by_address[key][source["instance"]].parts[source["part"]]
        start, end = source["span"]
        if raw[start:end] != row["citation"] or row["quote"] not in raw:
            raise ValueError(f"{row['id']}: invalid citation span or candidate quote")
        if verdict["grade"] not in {"probable", "excluded"}:
            raise ValueError(f"{row['id']}: invalid first-reading grade")
        quote = verdict["quote"]
        if not quote or quote not in raw or row["citation"] not in quote or not re.search(r"[가-힣]", verdict["note"]):
            raise ValueError(f"{row['id']}: invalid first-reading quote or note")
        grades[verdict["grade"]] += 1
    print(f"Verified {len(rows)} first readings and verbatim quotes: {dict(grades)}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", action="store_true", help="reparse and verify saved candidates and first readings")
    args = parser.parse_args()
    paths = sorted(API.glob("[0-9]" * 6 + ".json"))
    if not paths:
        parser.error(f"no current act files in {API}")
    acts = {path.stem: load_act(path) for path in paths}
    candidates, summary = process(acts, write=not args.verify)
    if args.verify:
        verify(acts, candidates, summary)
    else:
        dump(CANDIDATES, candidates)
        dump(OUT / "summary.json", summary)
    print(json.dumps(summary, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
