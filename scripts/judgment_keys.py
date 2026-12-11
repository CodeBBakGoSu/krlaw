"""Snapshot candidate identities and carry forward verdicts for review after a re-fetch.

The key describes the citing passage. Candidate context keeps different checks
or reference targets from inheriting each other's verdict. Output is JSON on
stdout. Neither command edits the candidates or the original verdict files.
"""

import argparse
import hashlib
import json
import re
import unicodedata
from collections import defaultdict
from dataclasses import asdict, dataclass
from functools import cache
from pathlib import Path

from krlaw import CIRCLED, RESULTS, desig, desig_str, norm_name
from norm_units import units


VERIFY = RESULTS / "verify"
NORM = RESULTS.parent / "data" / "norm"
VERSION = 1
DESIGNATION = re.compile(r"제([0-9]+)조(?:의([0-9]+))?(?:제([0-9]+)항)?")


@dataclass(frozen=True)
class JudgmentKey:
    act_id: str
    art: int
    para: int
    quote_sha256: str

    def __post_init__(self):
        if not isinstance(self.act_id, str) or not re.fullmatch(r"[0-9]+", self.act_id):
            raise ValueError("act_id must be a string of digits with its leading zeros")
        if type(self.art) is not int or type(self.para) is not int or self.art < 100 or self.para < 0:
            raise ValueError("expected an encoded article (n*100+m) and a nonnegative paragraph")
        if not isinstance(self.quote_sha256, str) or not re.fullmatch(r"[0-9a-f]{64}", self.quote_sha256):
            raise ValueError("expected a lowercase SHA-256 quote hash")


@dataclass(frozen=True)
class Item:
    id: str
    key: JudgmentKey
    context: tuple[str | int, ...] = ()

    def __post_init__(self):
        if not isinstance(self.id, str) or not self.id.strip():
            raise ValueError("candidate ID must be a nonempty string")
        if any(type(value) not in (str, int) for value in self.context):
            raise ValueError(f"{self.id}: context must contain only strings or integers")


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def judgment_key(act_id: str, art: int, para: int, quote: str) -> JudgmentKey:
    """Hash NFC text with runs of whitespace collapsed to one space."""
    if not isinstance(quote, str):
        raise ValueError("quote must be text")
    normalized = " ".join(unicodedata.normalize("NFC", quote).split())
    if not normalized:
        raise ValueError("quote must contain text")
    return JudgmentKey(act_id, art, para, hashlib.sha256(normalized.encode("utf-8")).hexdigest())


def designation(text):
    match = DESIGNATION.fullmatch("".join(text.split()))
    if not match:
        raise ValueError(f"invalid source designation {text!r}")
    article, branch, paragraph = (int(value or 0) for value in match.groups())
    return desig(article, branch), paragraph


def without_paragraph_label(quote, para):
    if not para:
        return quote
    text = quote.lstrip()
    if CIRCLED.get(text[:1]) == para:
        return text[1:].lstrip()
    return text.removeprefix(f"<{para}>").lstrip()


def reference_item(id_, row):
    art, para = designation(row["citing_art"])
    target = row.get("target_id") or norm_name(row["target_name"])
    target_art = row["art"]
    if id_.startswith("I") and target_art == art:
        target_art = "same article"
    context = (id_[0], target, target_art, row["para"], row["verdict"])
    return Item(id_, judgment_key(row["citing_id"], art, para, row["snippet"]), context)


def observation_item(id_, act_id, location, quote):
    art, para = map(int, location.split(":"))
    return Item(id_, judgment_key(act_id, art, para, without_paragraph_label(quote, para)), ("R",))


def logic_items(rows):
    @cache
    def source_units(act_id):
        grouped = defaultdict(list)
        for unit in units(act_id):
            grouped[unit["key"]].append(unit)
        return grouped

    for row in rows:
        act_id, source = row["act_id"], row["source"]
        passages = source_units(act_id).get(source, [])
        if len(passages) != 1:
            raise ValueError(f"{row['id']}: expected one source unit for {act_id} {source}")
        unit = passages[0]
        art, para = unit["art"], unit["para"]
        quote = without_paragraph_label(unit["text"], para)
        if not para:
            quote = quote.removeprefix(desig_str(art))
        context = ("L", row["check"], row["target"])
        yield Item(row["id"], judgment_key(act_id, art, para, quote), context)


def repository_items(reviewed):
    for row in read_json(RESULTS / "api_findings.json"):
        yield reference_item(row["id"], row)
    for i, row in enumerate(read_json(RESULTS / "api_unresolved.json"), 1):
        yield reference_item(f"N{i:05d}", row)

    if reviewed:
        logic = []
        for row in read_json(VERIFY / "second_queue.json")["items"]:
            if row["id"].startswith("R"):
                yield observation_item(row["id"], row["act_id"], row["key"], row["quote"])
            elif row["id"].startswith("L"):
                logic.append(dict(row, source=row["source_key"], target=row["target_key"], check=row["class"]))
        yield from logic_items(logic)
    else:
        i = 0
        for path in sorted(NORM.glob("*.json")):
            doc = read_json(path)
            for row in doc.get("observations", []):
                i += 1
                yield observation_item(f"R{i:05d}", doc["act_id"], row["key"], row["quote"])
        yield from logic_items(read_json(RESULTS / "logic_candidates.json"))


def explicit_items(path):
    for row in read_json(path):
        key = judgment_key(row["act_id"], row["art"], row.get("para", 0), row["quote"])
        yield Item(row["id"], key, read_context(row))


def read_context(row):
    context = row.get("context", [])
    if not isinstance(context, list):
        raise ValueError(f"{row['id']}: context must be a JSON array")
    return tuple(context)


def index_items(items):
    indexed = {}
    for item in items:
        if item.id in indexed:
            raise ValueError(f"duplicate candidate ID {item.id}")
        indexed[item.id] = item
    return indexed


def read_snapshot(path):
    doc = read_json(path)
    if doc["version"] != VERSION:
        raise ValueError(f"{path}: unsupported key version {doc['version']}")
    return index_items(Item(row["id"], JudgmentKey(**row["key"]), read_context(row)) for row in doc["items"])


def verdict_rows(doc, old):
    if isinstance(doc, dict) and "default" in doc and "overrides" in doc:
        # The first reference reading grades every K/I row, with per-row overrides.
        ids = {id_ for id_, item in old.items() if item.context[:1] in (("K",), ("I",))}
        if unknown := doc["overrides"].keys() - ids:
            raise ValueError(f"unknown first-reading IDs: {', '.join(sorted(unknown))}")
        return ((id_, doc["default"] | doc["overrides"].get(id_, {})) for id_ in sorted(ids))
    if isinstance(doc, dict):
        doc = doc.get("rows", doc.get("verdicts", doc))
    if isinstance(doc, list):
        return ((row["id"], row) for row in doc)
    if isinstance(doc, dict):
        return doc.items()
    raise ValueError("expected verdict objects in a JSON array or an ID-keyed object")


def read_verdicts(paths, old):
    verdicts = {}
    for path in paths:
        for id_, verdict in verdict_rows(read_json(path), old):
            if id_ not in old:
                raise ValueError(f"{path}: {id_} is missing from the old snapshot")
            if id_ in verdicts:
                raise ValueError(f"{path}: duplicate verdict for {id_}")
            if not isinstance(verdict, dict) or verdict.get("id", id_) != id_:
                raise ValueError(f"{path}: invalid verdict for {id_}")
            verdicts[id_] = verdict
    return verdicts


def match_groups(items):
    exact, passages = defaultdict(list), defaultdict(list)
    for item in items:
        exact[item.key, item.context].append(item.id)
        passages[item.key.act_id, item.key.quote_sha256, item.context].append(item.id)
    return exact, passages


def migrate(old, new, verdicts):
    """Match by full key first, then by a passage unique within each snapshot."""
    old_exact, old_passages = match_groups(old.values())
    new_exact, new_passages = match_groups(new.values())
    report = {"version": VERSION, "matches": [], "verdicts": {}, "unmatched": []}
    for old_id, verdict in verdicts.items():
        item = old[old_id]
        full = (item.key, item.context)
        passage = (item.key.act_id, item.key.quote_sha256, item.context)
        candidates = new_exact.get(full)
        if candidates:
            method, original = "exact", old_exact[full]
        else:
            method, original = "renumbered", old_passages[passage]
            candidates = new_passages.get(passage, [])
        if len(original) == len(candidates) == 1:
            new_id = candidates[0]
            report["matches"].append({"old_id": old_id, "new_id": new_id, "method": method})
            report["verdicts"][new_id] = dict(verdict, id=new_id) if "id" in verdict else verdict
        else:
            report["unmatched"].append({"old_id": old_id, "reason": "ambiguous" if candidates else "no_match",
                                        "candidate_ids": candidates, "verdict": verdict})
    report["new_without_verdict"] = sorted(new.keys() - report["verdicts"].keys())
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    snapshot = sub.add_parser("snapshot", help="write candidate IDs and keys")
    sources = snapshot.add_mutually_exclusive_group()
    sources.add_argument("--reviewed", action="store_true", help="use the original second-reading L/R queue")
    sources.add_argument("--items", type=Path, help="JSON array with id, act_id, art, para, quote and optional context")
    move = sub.add_parser("migrate", help="map verdicts from old IDs to new IDs for review")
    move.add_argument("old", type=Path, help="snapshot taken before the re-fetch")
    move.add_argument("new", type=Path, help="snapshot after rebuilding the candidates")
    move.add_argument("verdicts", type=Path, nargs="+", help="old verdict JSON files")
    args = parser.parse_args()
    try:
        if args.command == "snapshot":
            items = explicit_items(args.items) if args.items else repository_items(args.reviewed)
            result = {"version": VERSION, "items": [asdict(item) for item in index_items(items).values()]}
        else:
            old, new = read_snapshot(args.old), read_snapshot(args.new)
            result = migrate(old, new, read_verdicts(args.verdicts, old))
    except (OSError, TypeError, ValueError, KeyError) as exc:
        parser.exit(1, f"{exc}\n")
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
