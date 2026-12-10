"""Shared helpers: parse legalize-kr Markdown acts and extract cross-references.

legalize-kr layout: kr/<name-without-spaces>/<법률|시행령|시행규칙|대통령령|...>.md
Each file has YAML-ish frontmatter, then '##### 제N조(의M) (title)' article headings,
paragraphs as '**①** ...', and '## 부칙' where the supplementary provisions start.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
CORPUS = DATA / "legalize-kr" / "kr"
RESULTS = ROOT / "results"

CIRCLED = {chr(0x2460 + i): i + 1 for i in range(20)}  # ① .. ⑳
CIRCLED.update({chr(0x3251 + i): 21 + i for i in range(15)})  # ㉑ .. ㉟
CIRCLED.update({chr(0x32B1 + i): 36 + i for i in range(15)})  # ㊱ .. ㊿

ART_HEAD = re.compile(r"^#####\s*제(\d+)조(?:의(\d+))?(.*)$")
PARA = re.compile(r"^\*\*([" + "".join(CIRCLED) + r"])\*\*\s*(.*)$")
ANNOT = re.compile(r"<(?:개정|신설|전문개정|본조신설|제목개정|종전)[^>]*>|\[(?:전문개정|본조신설|제목개정|종전)[^\]]*\]")
DELETED = re.compile(r"^삭제\s*(?:<[^>]*>)?\s*$")

# 「법령명」 제N조(의M)(제K항)  -- 호/목 are ignored in v0.
REF = re.compile(r"「([^」]{1,120})」\s*제(\d+)조(?:의(\d+))?(?:\s*제(\d+)항)?")
# Intentional references to the old law ("구 「…」", "종전의 「…」") are not errors.
OLD_LAW_PREFIX = re.compile(r"(?:구|종전의|舊|(?:개정|폐지|시행)되기\s*전의|(?:개정|폐지)\s*전의)\s*$")
DATE_KO = re.compile(r"(\d{4})년\s*(\d{1,2})월\s*(\d{1,2})일")


def desig(n: int, m: int | None) -> int:
    m = m or 0
    if m >= 100:
        raise ValueError(f"branch number too large: {n}의{m}")
    return n * 100 + m


def desig_str(d: int) -> str:
    n, m = divmod(d, 100)
    return f"제{n}조" + (f"의{m}" if m else "")


def norm_name(s: str) -> str:
    """Normalise an act title for lookup: drop whitespace, unify middle dots."""
    s = re.sub(r"\s+", "", s)
    return s.replace("·", "ㆍ").replace("・", "ㆍ")


@dataclass
class Article:
    num: int
    title: str
    deleted: bool = False
    deleted_note: str = ""
    in_force_from: str = ""  # 조문시행일자 (API), YYYYMMDD  # e.g. '2020. 2. 4.' from '삭제 <2020. 2. 4.>'
    paras: dict[int, bool] = field(default_factory=dict)  # para no -> deleted?
    body: list[str] = field(default_factory=list)

    @property
    def has_paras(self) -> bool:
        return bool(self.paras)


@dataclass
class Act:
    path: Path
    meta: dict[str, str]
    articles: dict[int, Article]
    duplicates: list[int]
    repealed: bool = False  # e.g. a 폐지법률 whose only text is "…은 이를 폐지한다."

    @property
    def title(self) -> str:
        return self.meta.get("제목", "")

    @property
    def law_id(self) -> str:
        return self.meta.get("법령ID", "").strip("'\"")


def parse_frontmatter(lines: list[str]) -> tuple[dict[str, str], int]:
    meta: dict[str, str] = {}
    if not lines or lines[0].strip() != "---":
        return meta, 0
    for i in range(1, len(lines)):
        if lines[i].strip() == "---":
            return meta, i + 1
        m = re.match(r"^([^\s:][^:]*):\s*(.*)$", lines[i])
        if m:
            meta[m.group(1).strip()] = m.group(2).strip().strip("'\"")
    return meta, len(lines)


def parse_act(path: Path) -> Act:
    lines = path.read_text(encoding="utf-8").splitlines()
    meta, start = parse_frontmatter(lines)
    arts: dict[int, Article] = {}
    order: list[int] = []
    cur: Article | None = None
    for raw in lines[start:]:
        line = raw.rstrip()
        if re.match(r"^#{1,4}\s*부칙", line):
            break  # supplementary provisions are out of scope in v0
        h = ART_HEAD.match(line)
        if h:
            num = desig(int(h.group(1)), int(h.group(2)) if h.group(2) else None)
            rest = h.group(3).strip()
            cur = Article(num=num, title=rest.strip("() "))
            if rest.startswith("삭제"):
                cur.deleted = True
            order.append(num)
            arts.setdefault(num, cur)
            continue
        if line.startswith("#"):
            cur = None
            continue
        if cur is None or not line.strip():
            continue
        p = PARA.match(line.strip())
        if p:
            cur.paras[CIRCLED[p.group(1)]] = bool(DELETED.match(p.group(2).strip()))
        elif not cur.body and not cur.paras and DELETED.match(line.strip()):
            cur.deleted = True
        cur.body.append(line)
    dups = sorted({n for n in order if order.count(n) > 1})
    return Act(path=path, meta=meta, articles=arts, duplicates=dups)


@dataclass
class Ref:
    citing: str  # citing act path (relative to corpus)
    citing_art: int
    target_name: str
    art: int
    para: int
    snippet: str


def clean(text: str) -> str:
    return ANNOT.sub("", text)


def extract_refs(act: Act, rel: str) -> list[Ref]:
    out: list[Ref] = []
    for a in act.articles.values():
        if a.deleted:
            continue
        text = clean("\n".join(a.body))
        for m in REF.finditer(text):
            if OLD_LAW_PREFIX.search(text[max(0, m.start() - 20): m.start()]):
                continue
            s = max(0, m.start() - 30)
            out.append(Ref(
                citing=rel, citing_art=a.num, target_name=m.group(1),
                art=desig(int(m.group(2)), int(m.group(3)) if m.group(3) else None),
                para=int(m.group(4)) if m.group(4) else 0,
                snippet=text[s: m.end() + 20].replace("\n", " "),
            ))
    return out


def check(target: Act | None, art: int, para: int) -> str:
    """Python mirror of KrLaw.check (Lean is the source of truth for published findings)."""
    if target is None:
        return "unresolved"  # name not in corpus: repealed, renamed, or typo -> manual review
    if target.repealed:
        return "actRepealed"
    if art == 0:
        return "ok"
    a = target.articles.get(art)
    if a is None:
        return "articleMissing"
    if a.deleted:
        return "articleDeleted"
    if para == 0 or not a.has_paras:
        return "ok"
    if para in a.paras:
        return "paraDeleted" if a.paras[para] else "ok"
    return "paraMissing"


# Internal references: "제N조(의M)(제K항)" or a bare "제K항" (= same article, or the article listed just before).
# "제52조(정치자금범죄 조사 등)제5항": an article title in parentheses may sit between 조 and 항.
INTERNAL = re.compile(r"제(\d+)조(?:의(\d+))?(?:(?:\s*\((?:(?!제\d)[^()]){1,40}\))?\s*제(\d+)항)?|제(\d+)항")
# Right before a reference: it points into another act / provision, not this act.
OTHER_MARK = re.compile(
    r"(?:같은\s*법(?:\s*시행령|\s*시행규칙)?|같은\s*조|같은\s*영|동법|동조|동령|부칙|"
    r"대통령령|시행령|시행규칙|」|"
    r"전조|전항|다음\s*조|"
    r"[가-힣A-Za-z0-9ㆍ·]*(?:법|법률|령|규칙|협약|조약|협정|헌장|규약|의정서))\s*\(?\s*$")
ANOTHER_ACT = re.compile(r"「|같은\s*법|동법|[가-힣ㆍ·]{2,}에관한법률|[가-힣ㆍ·]{2,}(?:법률|법)에\s*규정된|(?<![이])\s[가-힣ㆍ·]{1,30}(?:법|법률)\s*(?:제\d|중)|^[가-힣ㆍ·]{1,30}(?:법|법률)\s*(?:제\d|중)")
# "제243조 중 "…"는 "…"로 본다": a reading rule applied to a provision of the act being applied mutatis mutandis.
READING_RULE = re.compile(r"\s*(?:본문|단서|전단|후단)?\s*중\s{2,}")
READING_SENT = re.compile(r"중\s{3,}")  # a sentence of reading rules ("… 중 "…"은 "…"으로 본다") is skipped
CONTINUES = re.compile(r"\s*(?:다만|이 경우)")  # inherits the previous sentence's context
SELF_MARK = re.compile(r"(?:이\s*법|이\s*영|이\s*규칙)\s*$")
# What may stand between two items of one list: "제6항부터 제8항까지", "제1항제2호 및 제3항", "제7항 본문ㆍ제12항".
LIST_GAP = re.compile(
    r"(?:[\s,ㆍ·]|까지|부터|및|또는|내지|와|과|이나|나|본문|단서|전단|후단|각\s*호\s*외의\s*부분|각\s*[호목](?:의\s*어느\s*하나)?|"
    r"제\d+호(?:의\d+)?|[가-하]목)*")
QUOTED = re.compile(r'"[^"]*"|“[^”]*”|‘[^’]*’|\'[^\']*\'')
SENTENCE = re.compile(r"(?<=[다함음])\.(?:\s+|$)")


def _sentences(text: str) -> list[str]:
    """Split at "…다. " only outside parentheses ("(… 한정한다. 이하 같다)" stays whole)."""
    out, start = [], 0
    for m in SENTENCE.finditer(text):
        if text.count("(", 0, m.start()) == text.count(")", 0, m.start()):
            out.append(text[start: m.start() + 1])
            start = m.end()
    out.append(text[start:])
    return out


def _blank(m: re.Match) -> str:
    return " " * len(m.group(0))


def _strip_parens(s: str) -> str:
    prev = None
    while prev != s:
        prev, s = s, re.sub(r"\([^()]*\)", "", s)
    return s


def extract_internal_refs(act: Act) -> list[Ref]:
    """References to this same act. Precision first: anything that may point elsewhere is dropped.

    * text in quotes is ignored ('"제2항"을 "제3항"으로 한다');
    * a reference right after another act's name (「…」, 형법, 수협법, 파리협약, 같은 법, 부칙 …) is external,
      and so is every item listed after it ("형법 제214조 내지 제217조, 제223조");
    * a bare "제K항" listed after "제N조제J항" belongs to 제N조; otherwise to the citing article.
    """
    out: list[Ref] = []
    for a in act.articles.values():
        if a.deleted:
            continue
        for seg in a.body:
            seg = QUOTED.sub(_blank, clean(seg).strip())
            carry = False
            for sent in _sentences(seg):
                if READING_SENT.search(sent):
                    carry = True
                    continue
                last: dict[int, tuple[str, int, int, int]] = {}  # paren depth -> (ctx, art, end, para)
                # once another act is named in a sentence, unmarked refs follow it
                sticky_other = carry and bool(CONTINUES.match(sent))
                reset_at = 0
                for m in INTERNAL.finditer(sent):
                    depth = sent.count("(", 0, m.start()) - sent.count(")", 0, m.start())
                    before = _strip_parens(sent[max(0, m.start() - 150): m.start()])[-40:]
                    prev = last.get(depth)
                    listed = prev is not None and LIST_GAP.fullmatch(_strip_parens(sent[prev[2]: m.start()]))
                    # "제8조 및 제1항부터 제3항까지": a bare 항 continues an article only if that article named a 항
                    if listed and m.group(4) and prev[3] == 0:
                        listed = False
                    # "제201조(제7항 및 제8항은 제외한다)": a bare 항 opening a parenthesis belongs to the article before it
                    parent = last.get(depth - 1)
                    if not listed and m.group(4) and parent is not None and \
                            re.fullmatch(r"\s*\(" + LIST_GAP.pattern, sent[parent[2]: m.start()]):
                        prev, listed = parent, True
                    if ANOTHER_ACT.search(sent, reset_at, m.start()):
                        sticky_other = True
                    if SELF_MARK.search(before):
                        ctx = "self"
                    elif OTHER_MARK.search(before):
                        ctx = "other"
                    elif listed:
                        ctx = prev[0]
                    else:
                        ctx = "other" if sticky_other else "self"
                    if READING_RULE.match(sent, m.end()):
                        ctx = "other"
                    if ctx == "self" and SELF_MARK.search(before):
                        sticky_other, reset_at = False, m.start()
                    elif ctx == "other":
                        sticky_other = True
                    if m.group(4):
                        art = prev[1] if listed else a.num
                        para = int(m.group(4))
                    else:
                        art = desig(int(m.group(1)), int(m.group(2)) if m.group(2) else None)
                        para = int(m.group(3)) if m.group(3) else 0
                    last[depth] = (ctx, art, m.end(), para)
                    if ctx != "self":
                        continue
                    s0 = max(0, m.start() - 25)
                    out.append(Ref(citing=str(act.path.name), citing_art=a.num, target_name="(이 법)",
                                   art=art, para=para, snippet=sent[s0: m.end() + 15]))
                carry = sticky_other or bool(ANOTHER_ACT.search(sent))
    return out
