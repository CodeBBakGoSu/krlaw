"""Check logic specs and exact quotations against the local API snapshot.

Run with no arguments to check existing part1.json and part2.json, or pass
paths to check specific files. The two part filenames require exact ID coverage
and order from results/errors.json. Other filenames can contain draft subsets.

Each cite is {"act_id": "000478", "art": 3800, "para": 4}, or "000478:3800:4".
Use para 0 for a whole article and art 0 with para set to the promulgation
number for an addendum. Quotes, including priority clauses discussed in the
resolution note, go in rules so they can be checked against the cited text.
"""

import argparse
import json
import math
import re
from collections import defaultdict
from functools import cache
from pathlib import Path

from krlaw import CIRCLED, RESULTS, desig
from law_api import API, as_list, texts

SPECS = RESULTS / "verify" / "logic_specs"
SHAPES = {
    "contradiction", "gap", "deadRule", "unmeetableDuty", "circular",
    "circularDefinition", "paradox", "conflictingDefinition", "inverted",
    "not_logic", "not_a_fault",
}
OTHER_FAMILIES = {"reference", "numbering", "wording", "outdated"}


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate JSON object key")
        result[key] = value
    return result


def nonempty_text(value):
    return isinstance(value, str) and bool(value.strip())


def natural(value):
    return type(value) is int and value >= 0


def parse_cite(value):
    if isinstance(value, str):
        match = re.fullmatch(r"([0-9]{6}):([0-9]+):([0-9]+)", value)
        if not match:
            raise ValueError("use act_id:art:para for a text citation")
        act_id, art_digits, para_digits = match.groups()
        art, para = int(art_digits), int(para_digits)
    elif isinstance(value, dict):
        act_id, art, para = (value.get(key) for key in ("act_id", "art", "para"))
    else:
        raise ValueError("expected an object or act_id:art:para")
    if not isinstance(act_id, str) or not re.fullmatch(r"[0-9]{6}", act_id):
        raise ValueError("act_id must contain six decimal digits")
    if not natural(art) or not natural(para) or 0 < art < 100 or art == para == 0:
        raise ValueError("invalid encoded article, paragraph or addendum number")
    return act_id, art, para


@cache
def passages(act_id):
    """Index the original text fields, preserving spaces and field boundaries."""
    law = json.loads((API / f"{act_id}.json").read_text(encoding="utf-8"))["법령"]
    if law["기본정보"]["법령ID"] != act_id:
        raise ValueError("source law ID differs from its filename")

    indexed = defaultdict(list)
    for article in as_list((law.get("조문") or {}).get("조문단위")):
        if article.get("조문여부") != "조문":
            continue
        art = desig(int(article["조문번호"]), int(article.get("조문가지번호") or 0))
        indexed[art, 0].extend(texts(article.get("조문내용")))
        for paragraph in as_list(article.get("항")):
            body = texts(paragraph)
            indexed[art, 0].extend(body)
            symbol = (paragraph.get("항번호") or "").strip()
            number = re.fullmatch(r"<([0-9]+)>", symbol)
            para = CIRCLED.get(symbol) or (int(number[1]) if number else 0)
            if para:
                indexed[art, para].extend(body)

    for unit in as_list((law.get("부칙") or {}).get("부칙단위")):
        number = str(unit.get("부칙공포번호", ""))
        if re.fullmatch(r"[0-9]+", number) and int(number):
            indexed[0, int(number)].extend(texts(unit.get("부칙내용")))
    return indexed


def validate_features(features, witness, errors):
    if not isinstance(features, list):
        errors.append("case_features must be an array")
        return
    types = {}
    for index, feature in enumerate(features, 1):
        prefix = f"case_features[{index}]"
        if not isinstance(feature, dict):
            errors.append(f"{prefix} must be an object")
            continue
        name, kind = feature.get("name"), feature.get("type")
        if not nonempty_text(name):
            errors.append(f"{prefix}.name must be nonempty text")
        elif name in types:
            errors.append(f"{prefix} duplicates feature {name!r}")
        else:
            types[name] = kind
        if kind not in ("bool", "nat"):
            errors.append(f"{prefix}.type must be bool or nat")
        unit = feature.get("unit")
        unitless_bool = kind == "bool" and "unit" in feature and unit is None
        if not nonempty_text(unit) and not unitless_bool:
            errors.append(f"{prefix}.unit must be set (null is allowed for bool)")
        if not nonempty_text(feature.get("meaning")):
            errors.append(f"{prefix}.meaning must be nonempty text")

    if witness is None:
        return
    if not isinstance(witness, dict):
        errors.append("witness must be an object or null")
        return
    for name, value in witness.items():
        if name not in types:
            errors.append(f"witness names undeclared feature {name!r}")
        elif types[name] == "bool" and type(value) is not bool:
            errors.append(f"witness value for {name!r} must be bool")
        elif types[name] == "nat" and not natural(value):
            errors.append(f"witness value for {name!r} must be nat")


def validate_rule(rule):
    if not isinstance(rule, dict):
        return ["must be an object"]
    errors = []
    condition = rule.get("condition")
    structured_condition = isinstance(condition, dict) and bool(condition)
    if not (nonempty_text(condition) or isinstance(condition, bool) or structured_condition):
        errors.append("condition must be nonempty text, a boolean constant, or a nonempty object")
    outcome = rule.get("outcome")
    numeric = type(outcome) is int or (type(outcome) is float and math.isfinite(outcome))
    structured_outcome = isinstance(outcome, dict) and bool(outcome)
    if not (nonempty_text(outcome) or numeric or structured_outcome):
        errors.append("outcome must be nonempty text, a finite number, or a nonempty object")
    quote = rule.get("quote")
    if not nonempty_text(quote):
        errors.append("quote must be nonempty text")
    try:
        act_id, art, para = parse_cite(rule.get("cite"))
        source = passages(act_id).get((art, para))
    except (OSError, ValueError, KeyError, TypeError) as error:
        errors.append(f"invalid cite or unreadable source: {error}")
    else:
        if not source:
            errors.append(f"cited provision {act_id}:{art}:{para} is missing")
        elif nonempty_text(quote) and not any(quote in field for field in source):
            errors.append(f"quote is not verbatim in {act_id}:{art}:{para}")
    return errors


def validate_spec(spec):
    errors = []
    shape = spec.get("shape")
    if not isinstance(shape, str) or shape not in SHAPES:
        errors.append("unknown shape")
    if shape == "not_logic":
        family = spec.get("family")
        if not isinstance(family, str) or family not in OTHER_FAMILIES:
            errors.append("not_logic requires a non-logic family")
        if not nonempty_text(spec.get("kind")):
            errors.append("not_logic requires a kind")
    for key in ("resolution_note", "confidence", "note"):
        if not nonempty_text(spec.get(key)):
            errors.append(f"{key} must be nonempty text")
    if "witness" not in spec:
        errors.append("witness is required (null is allowed)")
    validate_features(spec.get("case_features"), spec.get("witness"), errors)

    rules = spec.get("rules")
    if not isinstance(rules, list) or not rules:
        errors.append("rules must be a nonempty array of source-backed rules")
        return errors, 0
    for index, rule in enumerate(rules, 1):
        errors.extend(f"rules[{index}]: {message}" for message in validate_rule(rule))
    return errors, len(rules)


def validate_file(path, eligible, expected):
    try:
        specs = json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique_object)
    except (OSError, ValueError) as error:
        return 0, 0, [str(error)]
    if not isinstance(specs, list) or not specs:
        return 0, 0, ["expected a nonempty JSON array"]

    errors, ids, seen = [], [], set()
    quotes = 0
    for index, spec in enumerate(specs, 1):
        if not isinstance(spec, dict):
            errors.append(f"row {index}: expected an object")
            continue
        fault_id = spec.get("id")
        label = f"row {index}"
        if not isinstance(fault_id, str) or fault_id not in eligible:
            errors.append(f"{label}: id is not an eligible published logic fault")
        else:
            label = fault_id
            if fault_id in seen:
                errors.append(f"{label}: duplicate id")
            ids.append(fault_id)
            seen.add(fault_id)
        spec_errors, count = validate_spec(spec)
        quotes += count
        errors.extend(f"{label}: {message}" for message in spec_errors)

    if expected is not None and ids != expected:
        missing = sorted(set(expected) - seen)
        extra = sorted(seen - set(expected))
        if missing:
            errors.append(f"missing {len(missing)} assigned ids: {', '.join(missing)}")
        if extra:
            errors.append(f"{len(extra)} ids outside this half: {', '.join(extra)}")
        if not missing and not extra:
            errors.append("ids must appear once each in sorted order")
    return len(specs), quotes, errors


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("files", nargs="*", type=Path)
    args = parser.parse_args()
    published = json.loads((RESULTS / "errors.json").read_text(encoding="utf-8"))
    ids = sorted(
        row["id"] for row in published
        if row["family"] == "logic" and row["grade"] in ("certain", "probable")
    )
    eligible = set(ids)
    split = (len(ids) + 1) // 2
    expected = {"part1.json": ids[:split], "part2.json": ids[split:]}
    files = args.files or [SPECS / name for name in expected if (SPECS / name).is_file()]
    if not files:
        parser.error("no logic spec files found")

    failed = False
    for path in files:
        count, quotes, errors = validate_file(path, eligible, expected.get(path.name))
        print(f"{path.name}: {count} specs, {quotes} rule quotes, {len(errors)} errors")
        for error in errors:
            print(f"  {error}")
        failed |= bool(errors)
    return int(failed)


if __name__ == "__main__":
    raise SystemExit(main())
