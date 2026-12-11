"""Check the structured 조·항·호 of every current data/api/<법령ID>.json.

Run with no arguments to refresh results/candidates/numbering.json. Record
each first reading in results/verify/numbering_reading.json, then run --prove
to regenerate KrLaw/Gen/Numbering.lean or --verify to check both artifacts.

부칙 blocks restart their numbering and include abridged amendment excerpts.
별표 are separate tables and forms. Neither enters the body sibling lists.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
from collections import Counter, defaultdict
from dataclasses import dataclass

from krlaw import (
    ANNOT,
    ANOTHER_ACT,
    CIRCLED,
    CONTINUES,
    DELETED,
    LIST_GAP,
    OLD_LAW_PREFIX,
    OTHER_MARK,
    QUOTED,
    RESULTS,
    ROOT,
    SELF_MARK,
    _blank,
    _sentences,
    _strip_parens,
    desig,
    desig_str,
    norm_name,
)
from law_api import API

CANDIDATES = RESULTS / "candidates/numbering.json"
READINGS = RESULTS / "verify/numbering_reading.json"
LEAN = ROOT / "KrLaw/Gen/Numbering.lean"
KINDS = ("duplicateDesignation", "designationGap", "selfReference")
ARTICLE = r"제\s*([0-9]+)\s*조(?:\s*의\s*([0-9]+))?"
ARTICLE_HEAD = re.compile(r"^\s*" + ARTICLE)
PARAGRAPH_HEAD = re.compile(r"^\s*([" + "".join(CIRCLED) + r"]|<[0-9]+>)")
ITEM_HEAD = re.compile(r"^\s*([0-9]+)(?:\s*의\s*([0-9]+))?\s*\.")
MOK_HEAD = re.compile(r"^\s*([가-힣])\s*\.")
LAW_TITLE = re.compile(r"「([^」]+)」")
LAW_PREFIX = re.compile(r"「([^」]+)」\s*\(?\s*$")
SAME_UNIT = re.compile(r"같은\s*(법률|법|조|항|호)\s*$")
ANNEX_PREFIX = re.compile(r"(?:별\s*표|별지|서식|부\s*칙)(?:\s*[0-9]+(?:의[0-9]+)?)?\s*$")
SOURCE_NOTE = re.compile(
    r"\[시행일\s*:[^\]]*\](?:\s*" + ARTICLE + r"\s*$)?"
    r"|\[(?:종전\s+)?제[0-9]+[조항호](?:의[0-9]+)?는\s*"
    r"제[0-9]+[조항호](?:의[0-9]+)?로\s*이동[^\]]*\]"
)
REFERENCE = re.compile(
    r"(?=제\s*[0-9]+\s*[조항호])"
    rf"(?:{ARTICLE}(?:\s*\((?:(?!제\s*[0-9])[^()]){{1,40}}\)"
    r"(?=\s*제\s*[0-9]+\s*[항호]))?)?"
    r"(?:\s*제\s*([0-9]+)\s*항)?"
    r"(?:\s*제\s*([0-9]+)\s*호(?:\s*의\s*([0-9]+))?"
    r"(?:\s*([가나다라마바사아자차카타파하거너더러머버서어저처커터퍼허])목)?)?"
)
JsonPath = tuple[str | int, ...]


@dataclass(frozen=True)
class Text:
    path: JsonPath
    raw: str

    def evidence(self, start: int = 0, end: int | None = None) -> dict:
        return {"path": list(self.path), "offset": start, "quote": self.raw[start:end]}


@dataclass(frozen=True)
class Entry:
    number: int
    text: Text


@dataclass(frozen=True)
class Address:
    article: int = 0
    para: int = 0
    item: int = 0
    mok: str = ""

    def label(self) -> str:
        label = desig_str(self.article) if self.article else ""
        if self.para:
            label += f"제{self.para}항"
        if self.item:
            label += desig_str(self.item).replace("조", "호")
        return label + (f"{self.mok}목" if self.mok else "")

    def contains(self, other: Address) -> bool:
        """Is other the same provision, or a provision nested inside it?"""
        return (
            self.article == other.article
            and (not self.para or self.para == other.para)
            and (not self.item or (self.para == other.para and self.item == other.item))
            and (not self.mok or self.mok == other.mok)
        )


def nodes(parent: dict, path: JsonPath, key: str):
    """The API represents a single node as an object, multiple as an array."""
    value = parent.get(key)
    path = (*path, key)
    if isinstance(value, list):
        for index, child in enumerate(value):
            yield (*path, index), child
    elif value is not None:
        yield path, value


def text_fields(value, path: JsonPath):
    if isinstance(value, str):
        yield Text(path, value)
    elif isinstance(value, list):
        for index, child in enumerate(value):
            yield from text_fields(child, (*path, index))
    elif value is not None:
        raise ValueError(f"Expected text at {path}")


def designation(match: re.Match) -> int:
    return desig(int(match[1]), int(match[2] or 0))


def candidate(kind: str, citing: dict, address: Address, evidence: list[dict], **details) -> dict:
    quote = evidence[-1]["quote"]
    key = [kind, citing["citing_id"], address.label(), quote, details.get("target", "")]
    # Identical passages at separate locations can still be separate findings.
    key.extend((e["path"], e["offset"]) for e in evidence)
    ident = hashlib.sha256(json.dumps(key, ensure_ascii=False).encode()).hexdigest()[:14]
    return {
        "id": f"M{ident}",
        "family": "numbering",
        "kind": kind,
        "basis": "mechanical",
        "grade": "candidate",
        **citing,
        "citing_art": address.label(),
        "quote": quote,
        "evidence": evidence,
        **details,
    }


def sibling_findings(entries: list[Entry], level: str, citing: dict, parent: Address):
    by_number = defaultdict(list)
    for entry in entries:
        by_number[entry.number].append(entry.text)
    if not by_number:
        return

    def address(number: int) -> Address:
        if level == "article":
            return Address(number)
        if level == "paragraph":
            return Address(parent.article, number)
        return Address(parent.article, parent.para, number)

    def excerpt(text: Text) -> dict:
        start = len(text.raw) - len(text.raw.lstrip())
        return text.evidence(start, start + 180)

    siblings = [entry.number for entry in entries]
    for number, sources in by_number.items():
        if len(sources) > 1:
            where = address(number)
            yield candidate(
                "duplicateDesignation", citing, where, [excerpt(t) for t in sources],
                target=where.label(), level=level, number=number, siblings=siblings,
            )

    # Deleted entries and moved-away placeholders occupy their displayed slot.
    # Insertions have their own sequence, beginning with 의2. In the base
    # sequence, an insertion still occupies its base ordinal.
    series = defaultdict(dict)
    for number in sorted(by_number):
        base, branch = (number, 0) if level == "paragraph" else divmod(number, 100)
        series[0].setdefault(base, number)
        if branch:
            series[base][branch] = number
    for root, positions in series.items():
        lower = 1 if root else 0
        for upper, number in positions.items():
            if upper > lower + 1:
                evidence = [excerpt(by_number[positions[lower]][0])] if lower in positions else []
                evidence.append(excerpt(by_number[number][0]))
                first_missing = lower + 1
                if level != "paragraph":
                    first_missing = desig(root, first_missing) if root else desig(first_missing, 0)
                yield candidate(
                    "designationGap", citing, address(number), evidence,
                    target=address(first_missing).label(), level=level, siblings=siblings,
                    series_root=root, lower=lower, upper=upper,
                )
            lower = upper


def references(text: Text, start: int, source: Address, names: set[str]):
    """Locate explicit numbered references and resolve local list shorthand.

    This is a syntactic search. A reader determines whether a match is a fault.
    The masks preserve character offsets into the unmodified API string.
    """
    body = text.raw[start:]
    if "제" not in body or DELETED.fullmatch(body.strip()):
        return
    body = QUOTED.sub(_blank, ANNOT.sub(_blank, SOURCE_NOTE.sub(_blank, body)))
    masked = LAW_TITLE.sub(lambda m: "「" + " " * len(m[1]) + "」", body)
    offset = 0
    external = False
    for sentence in _sentences(masked):
        s = masked.index(sentence, offset)
        offset = s + len(sentence)
        last: dict[int, tuple[int, Address, bool]] = {}
        last_article = None
        external = external and bool(CONTINUES.match(sentence))
        reset = 0
        matches = []
        for ref in REFERENCE.finditer(sentence):
            article, article_branch, para, item, item_branch, mok = ref.groups()
            if int(article_branch or 0) >= 100 or int(item_branch or 0) >= 100:
                continue  # Cannot name an encoded provision in this corpus.
            position = ref.start()
            prefix = sentence[:position]
            depth = prefix.count("(") - prefix.count(")")
            before = _strip_parens(prefix)[-160:]
            qualifier = SAME_UNIT.search(before)
            previous = last.get(depth)
            listed = previous and LIST_GAP.fullmatch(_strip_parens(sentence[previous[0]:position]))
            parent = last.get(depth - 1)
            parenthesized = False
            if not article and not listed and parent:
                between = _strip_parens(sentence[parent[0]:position])
                lead, opening, tail = between.partition("(")
                if opening and LIST_GAP.fullmatch(lead + tail):
                    previous, listed, parenthesized = parent, True, True

            raw_prefix = body[s:s + position]
            title = LAW_PREFIX.search(raw_prefix)
            if ANOTHER_ACT.search(sentence, reset, position):
                external = True
            if title:
                local = (
                    norm_name(title[1]) in names
                    and not OLD_LAW_PREFIX.search(raw_prefix[:title.start()])
                )
                external, reset = not local, position
            elif SELF_MARK.search(before):
                local, external, reset = True, False, position
            elif qualifier:
                if qualifier[1] == "조" and last_article is not None:
                    previous = last_article
                elif previous is None and last:
                    previous = max(last.values(), key=lambda context: context[0])
                local = bool(previous and previous[2])
                listed = qualifier[1] in ("조", "항", "호") and previous is not None
            elif OTHER_MARK.search(before) or ANNEX_PREFIX.search(before):
                local = False
                external = True
            elif listed:
                local = previous[2]
                # 제8조 및 제1항 has two addresses. 제8조제2항 및 제1항
                # abbreviates the second address in the same article.
                if para and not previous[1].para and not parenthesized:
                    listed = False
            else:
                local = not external

            inherited = previous[1] if listed else source
            target_article = (
                desig(int(article), int(article_branch or 0)) if article else inherited.article
            )
            target_para = int(para or 0)
            if item and not para and not article:
                if qualifier and qualifier[1] == "조":
                    target_para = 0
                else:
                    target_para = inherited.para
            target = Address(
                target_article, target_para, desig(int(item), int(item_branch or 0)) if item else 0,
                mok or "",
            )
            last[depth] = (ref.end(), target, local)
            if article:
                last_article = last[depth]
            if local and target.contains(source):
                raw_start = start + s + position
                raw_end = start + s + ref.end()
                matches.append((target, text.raw[raw_start:raw_end]))

        if matches:
            quote_start = start + s
            quote_end = quote_start + len(sentence)
            for target in dict.fromkeys(target for target, _ in matches):
                yield target, text.evidence(quote_start, quote_end), [
                    token for address, token in matches if address == target
                ]


def scan_act(law: dict, citing: dict, stats: Counter):
    info = law["기본정보"]
    names = {norm_name(info[key]) for key in ("법령명_한글", "법령명약칭") if info.get(key)}
    if info["법령명_한글"] == "대한민국헌법":
        names.add("헌법")
    articles = []
    findings = []

    def scan_text(text: Text, start: int, address: Address):
        for target, evidence, tokens in references(text, start, address, names):
            findings.append(candidate(
                "selfReference", citing, address, [evidence], target=target.label(), references=tokens,
            ))

    for article_path, raw_article in nodes(law.get("조문", {}), ("조문",), "조문단위"):
        if raw_article.get("조문여부") != "조문":
            continue  # 편·장·절 header nodes may reuse a following article number.
        head = Text((*article_path, "조문내용"), raw_article["조문내용"])
        match = ARTICLE_HEAD.match(head.raw)
        if not match:
            raise ValueError(f"Missing article designation in {citing['citing_id']} at {head.path}")
        article = designation(match)
        articles.append(Entry(article, head))
        start = match.end()
        title = raw_article.get("조문제목")
        if title and head.raw[start:].lstrip().startswith(f"({title})"):
            start = head.raw.index(f"({title})", start) + len(title) + 2
        scan_text(head, start, Address(article))
        paragraphs = []

        for para_path, raw_para in nodes(raw_article, article_path, "항"):
            para_texts = list(text_fields(raw_para.get("항내용"), (*para_path, "항내용")))
            marker = PARAGRAPH_HEAD.match(para_texts[0].raw) if para_texts else None
            symbol = marker[1] if marker else (raw_para.get("항번호") or "").strip()
            para = CIRCLED.get(symbol, 0)
            if symbol and not para:
                if not re.fullmatch(r"<[0-9]+>", symbol):
                    raise ValueError(f"Unknown paragraph number {symbol!r} in {citing['citing_id']}")
                para = int(symbol[1:-1])
            if para:
                if not para_texts:
                    raise ValueError(f"Missing paragraph text in {citing['citing_id']} at {para_path}")
                paragraphs.append(Entry(para, para_texts[0]))
            for index, text in enumerate(para_texts):
                start = marker.end() if index == 0 and marker else 0
                scan_text(text, start, Address(article, para))
            items = []

            for item_path, raw_item in nodes(raw_para, para_path, "호"):
                item_texts = list(text_fields(raw_item["호내용"], (*item_path, "호내용")))
                match = ITEM_HEAD.match(item_texts[0].raw) if item_texts else None
                if not match:
                    raise ValueError(f"Missing item designation in {citing['citing_id']} at {item_path}")
                # 호번호 can omit the suffix (e.g. 2. for the printed 2의2.).
                item = designation(match)
                items.append(Entry(item, item_texts[0]))
                for index, text in enumerate(item_texts):
                    scan_text(text, match.end() if index == 0 else 0, Address(article, para, item))
                for mok_path, raw_mok in nodes(raw_item, item_path, "목"):
                    for text in text_fields(raw_mok["목내용"], (*mok_path, "목내용")):
                        marker = MOK_HEAD.match(text.raw)
                        mok = (raw_mok.get("목번호") or "").strip().rstrip(".")
                        scan_text(
                            text, marker.end() if marker else 0, Address(article, para, item, mok),
                        )

            stats["items"] += len(items)
            findings.extend(sibling_findings(items, "item", citing, Address(article, para)))
        stats["paragraphs"] += len(paragraphs)
        findings.extend(sibling_findings(paragraphs, "paragraph", citing, Address(article)))
    stats["articles"] += len(articles)
    findings.extend(sibling_findings(articles, "article", citing, Address()))
    return findings


def field_at(law: dict, path: list[str | int]) -> str:
    value = law
    for component in path:
        value = value[component]
    return value


def scan_corpus() -> tuple[list[dict], Counter]:
    findings = []
    stats = Counter()
    for path in sorted(API.glob("*.json")):
        if not re.fullmatch(r"[0-9]+", path.stem):
            continue  # index and version-specific inputs are not canonical acts.
        law = json.loads(path.read_text(encoding="utf-8"))["법령"]
        info = law["기본정보"]
        if info["법령ID"] != path.stem:
            raise ValueError(f"Filename and law ID differ in {path.name}")
        citing = {"citing_id": path.stem, "citing": info["법령명_한글"]}
        stats["acts"] += 1
        stats["constitution"] += citing["citing"] == "대한민국헌법"
        for row in scan_act(law, citing, stats):
            for evidence in row["evidence"]:
                raw = field_at(law, evidence["path"])
                quote, start = evidence["quote"], evidence["offset"]
                if not quote.strip() or raw[start:start + len(quote)] != quote:
                    raise ValueError(f"{row['id']}: evidence differs from its API field")
            findings.append(row)
    if not stats["acts"]:
        raise ValueError("No canonical acts found")
    if len({row["id"] for row in findings}) != len(findings):
        raise ValueError("Duplicate candidate IDs")
    return findings, stats


def theorem_name(row: dict) -> str:
    return f"KrLaw.Gen.Numbering.f_{row['id']}"


def read_verdicts(findings: list[dict]) -> dict[str, dict]:
    readings = json.loads(READINGS.read_text(encoding="utf-8"))
    by_id = {row["id"]: row for row in readings}
    if len(readings) != len(by_id) or set(by_id) != {row["id"] for row in findings}:
        raise ValueError("First readings must cover the candidate IDs exactly once")
    for row in findings:
        reading = by_id[row["id"]]
        kept = reading["grade"] == "probable"
        proved = kept and row["kind"] != "selfReference"
        basis = "proved" if proved else ("reading" if kept else "mechanical")
        if reading["grade"] not in ("probable", "excluded") or not re.search("[가-힣]", reading["note"]):
            raise ValueError(f"{row['id']}: expected a first-reading grade and Korean note")
        for field in ("family", "kind", "citing_id", "citing", "citing_art", "target", "quote"):
            if reading[field] != row[field]:
                raise ValueError(f"{row['id']}: reviewed {field} differs from the candidate")
        if reading["basis"] != basis or reading.get("theorem") != (theorem_name(row) if proved else None):
            raise ValueError(f"{row['id']}: basis or theorem does not match the first reading")
    return by_id


def lean_source(findings: list[dict], readings: dict[str, dict]) -> str:
    lines = [
        "import KrLaw.Model",
        "",
        "-- Generated by scripts/check_numbering.py --prove.",
        "-- The sibling lists include explicit deletions and moved-away slots.",
        "namespace KrLaw.Gen.Numbering",
        "",
        "/-- Project encoded siblings onto the sequence where a gap is checked. -/",
        "def series (siblings : List Desig) (branched : Bool) (root : Nat) : List Nat :=",
        "  if !branched then siblings",
        "  else if root == 0 then siblings.map (· / 100)",
        "  else siblings.filterMap fun n =>",
        "    if n / 100 == root && n % 100 != 0 then some (n % 100) else none",
        "",
        "/-- Check a missing interval between existing bounds or at the start of a sequence. -/",
        "def designationGap (siblings : List Desig) (branched : Bool) (root lower upper : Nat) : Bool :=",
        "  let positions := series siblings branched root",
        "  let initial := if root == 0 then 0 else 1",
        "  lower + 1 < upper && (lower == initial || positions.contains lower) &&",
        "    positions.contains upper && !(positions.any fun n => lower < n && n < upper)",
        "",
    ]
    for row in findings:
        if "theorem" not in readings[row["id"]]:
            continue
        ident = row["id"]
        siblings = json.dumps(row["siblings"])
        lines.extend([
            f"-- {row['citing_id']} {row['citing']} {row['citing_art']}",
            f"def siblings_{ident} : List Desig := {siblings}",
            "",
        ])
        if row["kind"] == "duplicateDesignation":
            proposition = f"(duplicates siblings_{ident}).contains {row['number']} = true"
        else:
            branched = "false" if row["level"] == "paragraph" else "true"
            proposition = (
                f"designationGap siblings_{ident} {branched} {row['series_root']} "
                f"{row['lower']} {row['upper']} = true"
            )
        lines.extend([f"theorem f_{ident} :", f"    {proposition} := by decide +kernel", ""])
    return "\n".join([*lines, "end KrLaw.Gen.Numbering", ""])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--prove", action="store_true", help="generate Lean from complete first readings")
    mode.add_argument("--verify", action="store_true", help="check all results against a fresh API scan")
    args = parser.parse_args()
    findings, stats = scan_corpus()
    generated = json.dumps(findings, ensure_ascii=False, indent=1) + "\n"
    print(dict(stats))
    counts = Counter(row["kind"] for row in findings)
    if args.prove or args.verify:
        if CANDIDATES.read_text(encoding="utf-8") != generated:
            raise SystemExit("Candidate file differs from a fresh scan")
        readings = read_verdicts(findings)
        lean = lean_source(findings, readings)
        if args.prove:
            LEAN.write_text(lean, encoding="utf-8")
        elif LEAN.read_text(encoding="utf-8") != lean:
            raise SystemExit("Lean file differs from the first readings")
        kept = Counter(row["kind"] for row in readings.values() if row["grade"] == "probable")
        for kind in KINDS:
            print(f"{kind}: {counts[kind]} candidates, {kept[kind]} probable")
    else:
        CANDIDATES.parent.mkdir(parents=True, exist_ok=True)
        CANDIDATES.write_text(generated, encoding="utf-8")
        for kind in KINDS:
            print(f"{kind}: {counts[kind]} candidates")


if __name__ == "__main__":
    main()
