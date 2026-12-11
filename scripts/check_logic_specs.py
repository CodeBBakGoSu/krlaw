"""Check the ROADMAP 1-b spec files against the published IDs and API text.

Run without arguments to check part1, part2 and part3 together, or pass paths
explicitly. It also checks results/verify/logic_adjudication.json when present,
including each decree_quote against data/decree/<decree_id>.json.
Together the parts must cover every published logic fault of the Norm reading
(results/errors.json, grade certain or probable, source not a-*) exactly once, each part in ID order;
a spec may also name a fault since retracted (results/retracted.json) or moved to another family.
Use citations such as 「법령명」 제12조의2제3항제1호가목, with the six-digit
act ID accepted in place of the name, or an object {act_id, art, para} with the
article encoded as n*100+m and para 0 for the whole article. Addenda use
부칙(법률 제12345호).
Each quote must occur in a single decoded text field at the cited location.
Put quotations in the notes between “…” and cite the same text in a rule.
Conditions use feature names, true/false, not/and/or, and numeric comparisons.
Outcome strings describe the actor and action, quantity, limit, or statutory effect.
"""

import argparse
import ast
import json
import re
from collections import Counter
from functools import cache
from pathlib import Path

from fault_kinds import KINDS
from krlaw import CIRCLED, norm_name
from law_api import API, ROOT, as_list, texts


SPEC_DIR = ROOT / "results/verify/logic_specs"
SHAPES = {
    "contradiction", "gap", "deadRule", "unmeetableDuty", "circular",
    "conflictingDefinition", "inverted", "not_logic", "not_a_fault",
}
OTHER_FAMILIES = {"reference", "numbering", "wording", "outdated"}
CONFIDENCE = {"high", "medium", "low"}
CITATION = re.compile(
    r"(?:「(?P<title>[^」]+)」|(?P<name>.+?))\s*"
    r"(?:부칙\s*\(법률\s*제(?P<promulgation>[0-9]+)호\)\s*)?"
    r"제(?P<article>[0-9]+)조(?:의(?P<branch>[0-9]+))?"
    r"(?:\s*제(?P<para>[0-9]+)항)?"
    r"(?:\s*제(?P<item>[0-9]+)호(?:의(?P<item_branch>[0-9]+))?)?"
    r"(?:\s*(?P<point>[가-힣]+)목)?"
)
FEATURE_NAME = re.compile(r"[a-zA-Z_][a-zA-Z_0-9]*")
NOTE_QUOTE = re.compile(r"“([^”]+)”")


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


@cache
def act_titles():
    return {norm_name(row["법령명한글"]): row["법령ID"] for row in read_json(API / "index.json")}


@cache
def act(act_id):
    path = API / f"{act_id}.json"
    if not path.is_file():
        path = API / "names" / path.name
    return read_json(path)["법령"]


def para_number(symbol):
    symbol = symbol.strip()
    return str(CIRCLED.get(symbol, symbol.strip("<>")))


def addendum_fields(law, promulgation, article, branch):
    wanted = (int(article), int(branch or 0))
    heading = re.compile(r"\s*제([0-9]+)조(?:의([0-9]+))?\s*\(")
    for unit in as_list(law.get("부칙", {}).get("부칙단위")):
        if int(unit["부칙공포번호"]) != int(promulgation):
            continue
        in_article = False
        for line in texts(unit.get("부칙내용")):
            match = heading.match(line)
            if match:
                in_article = (int(match[1]), int(match[2] or 0)) == wanted
            if in_article:
                yield line


@cache
def object_fields(act_id, art, para, item, point):
    """Text fields of an object citation; para 0 is the whole article with its 항, 호 and 목.

    art 0 cites the whole addendum whose promulgation number is para.
    """
    law = act(act_id)
    if art == 0:
        return tuple(line for unit in as_list(law.get("부칙", {}).get("부칙단위"))
                     if int(unit["부칙공포번호"]) == para for line in texts(unit.get("부칙내용")))
    number, branch = divmod(art, 100)
    nodes = [unit for unit in as_list(law.get("조문", {}).get("조문단위"))
             if unit.get("조문여부") == "조문" and int(unit["조문번호"]) == number
             and int(unit.get("조문가지번호") or 0) == branch]
    paras = [p for node in nodes for p in as_list(node.get("항"))]
    if para:
        nodes = [p for p in paras if para_number(p.get("항번호") or "") == str(para)]
    elif not item:
        return tuple(texts(nodes) + texts(paras))
    else:
        nodes = nodes + [p for p in paras if not p.get("항번호")]
    if item:
        nodes = [i for node in nodes for i in as_list(node.get("호"))
                 if i.get("호번호", "").strip().rstrip(".") == str(item)]
    if point:
        nodes = [m for node in nodes for m in as_list(node.get("목"))
                 if m.get("목번호", "").strip().rstrip(".") == point]
    return tuple(texts(nodes))


def rule_fields(cite):
    """Text fields at a string or object citation."""
    if not isinstance(cite, dict):
        return cited_fields(cite.strip())
    act_id, art, para = cite.get("act_id"), cite.get("art"), cite.get("para", 0)
    if (not isinstance(act_id, str) or not re.fullmatch(r"[0-9]{6}", act_id)
            or type(art) is not int or art < 0 or type(para) is not int or para < 0
            or (art == 0 and para == 0)):
        raise ValueError("object cite needs a six-digit act_id, art and para")
    return object_fields(act_id, art, para, str(cite.get("item") or ""), str(cite.get("point") or ""))


@cache
def cited_fields(cite):
    match = CITATION.fullmatch(cite.strip())
    if not match:
        raise ValueError("expected an act and provision in cite")
    loc = match.groupdict()
    name = loc["title"] or loc["name"]
    act_id = name if re.fullmatch(r"[0-9]{6}", name) else act_titles().get(norm_name(name))
    if not act_id:
        raise ValueError(f"unknown act {name!r}")
    law = act(act_id)
    if loc["promulgation"]:
        if any(loc[part] for part in ("para", "item", "point")):
            raise ValueError("cite an addendum article as a whole")
        return tuple(addendum_fields(law, loc["promulgation"], loc["article"], loc["branch"]))

    nodes = [
        unit for unit in as_list(law.get("조문", {}).get("조문단위"))
        if unit.get("조문여부") == "조문"
        and int(unit["조문번호"]) == int(loc["article"])
        and int(unit.get("조문가지번호") or 0) == int(loc["branch"] or 0)
    ]
    if loc["para"]:
        nodes = [p for node in nodes for p in as_list(node.get("항"))
                 if para_number(p.get("항번호") or "") == loc["para"]]
    elif loc["item"]:
        nodes = nodes + [p for node in nodes for p in as_list(node.get("항")) if not p.get("항번호")]
    if loc["item"]:
        nodes = [item for node in nodes for item in as_list(node.get("호"))
                 if item.get("호번호", "").strip().rstrip(".") == loc["item"]
                 and int(item.get("호가지번호") or 0) == int(loc["item_branch"] or 0)]
    if loc["point"]:
        nodes = [point for node in nodes for point in as_list(node.get("목"))
                 if point.get("목번호", "").strip().rstrip(".") == loc["point"]]
    return tuple(texts(nodes))


def nonblank(value):
    return isinstance(value, str) and bool(value.strip())


def condition_type(expr, features):
    if isinstance(expr, ast.Name):
        return "bool" if expr.id in ("true", "false") else features.get(expr.id)
    if isinstance(expr, ast.Constant):
        if type(expr.value) is bool:
            return "bool"
        if type(expr.value) is int and expr.value >= 0:
            return "nat"
    if isinstance(expr, ast.BoolOp) and all(condition_type(v, features) == "bool" for v in expr.values):
        return "bool"
    if isinstance(expr, ast.UnaryOp) and isinstance(expr.op, ast.Not):
        if condition_type(expr.operand, features) == "bool":
            return "bool"
    if isinstance(expr, ast.BinOp) and isinstance(expr.op, (ast.Add, ast.Sub, ast.Mult)):
        if condition_type(expr.left, features) == condition_type(expr.right, features) == "nat":
            return "nat"
    if isinstance(expr, ast.Compare):
        types = [condition_type(v, features) for v in [expr.left, *expr.comparators]]
        for op, left, right in zip(expr.ops, types, types[1:]):
            if isinstance(op, (ast.Eq, ast.NotEq)) and left == right and left in {"bool", "nat"}:
                continue
            if isinstance(op, (ast.Lt, ast.LtE, ast.Gt, ast.GtE)) and left == right == "nat":
                continue
            return None
        return "bool"
    return None


def valid_condition(condition, features):
    if not nonblank(condition):
        return False
    try:
        return condition_type(ast.parse(condition.strip(), mode="eval").body, features) == "bool"
    except SyntaxError:
        return False


def check_spec(spec):
    errors = []
    if not isinstance(spec, dict):
        return ["expected an object"]
    shape = spec.get("shape")
    if not isinstance(shape, str) or shape not in SHAPES:
        errors.append("invalid shape")
    if shape == "not_logic":
        family = spec.get("family")
        if not isinstance(family, str) or family not in OTHER_FAMILIES or not nonblank(spec.get("kind")):
            errors.append("not_logic requires a non-logic family and kind")

    features = {}
    raw_features = spec.get("case_features")
    if not isinstance(raw_features, list):
        errors.append("case_features must be an array")
    else:
        for i, feature in enumerate(raw_features, 1):
            if not isinstance(feature, dict):
                errors.append(f"feature {i}: expected an object")
                continue
            name, kind = feature.get("name"), feature.get("type")
            if (not nonblank(name) or not FEATURE_NAME.fullmatch(name)
                    or name in features or name in {"true", "false", "True", "False", "and", "or", "not"}):
                errors.append(f"feature {i}: invalid or duplicate name")
            elif kind not in ("bool", "nat"):
                errors.append(f"feature {name}: type must be bool or nat")
            else:
                features[name] = kind
            if not all(nonblank(feature.get(key)) for key in ("unit", "meaning")):
                errors.append(f"feature {i}: unit and meaning are required")

    witness = spec.get("witness")
    if "witness" not in spec:
        errors.append("missing witness")
    elif witness is not None:
        if not isinstance(witness, dict) or set(witness) != set(features):
            errors.append("witness must assign every feature exactly once")
        else:
            for name, value in witness.items():
                if features[name] == "bool" and type(value) is not bool:
                    errors.append(f"witness {name}: expected a Boolean")
                if features[name] == "nat" and (type(value) is not int or value < 0):
                    errors.append(f"witness {name}: expected a natural number")

    verified_quotes = []
    rules = spec.get("rules")
    if not isinstance(rules, list) or not rules:
        errors.append("rules must be a nonempty array")
    else:
        for i, rule in enumerate(rules, 1):
            cite = rule.get("cite") if isinstance(rule, dict) else None
            if not (nonblank(cite) or isinstance(cite, dict)) or not all(
                    nonblank(rule.get(key)) for key in ("quote", "outcome")):
                errors.append(f"rule {i}: cite, quote and outcome are required")
                continue
            if not valid_condition(rule.get("condition"), features):
                errors.append(f"rule {i}: invalid Boolean condition or feature reference")
            try:
                if any(rule["quote"] in field for field in rule_fields(cite)):
                    verified_quotes.append(rule["quote"])
                else:
                    errors.append(f"rule {i}: quote is not verbatim at {cite}")
            except (FileNotFoundError, ValueError) as err:
                errors.append(f"rule {i}: {err}")

    for key in ("resolution_note", "note"):
        value = spec.get(key)
        if not nonblank(value):
            errors.append(f"missing {key}")
        else:
            for quote in NOTE_QUOTE.findall(value):
                if not any(quote in verified for verified in verified_quotes):
                    errors.append(f"{key}: quotation is missing from verified rules: {quote!r}")
    confidence = spec.get("confidence")
    if not isinstance(confidence, str) or confidence not in CONFIDENCE:
        errors.append("confidence must be high, medium or low")
    return errors


ADJUDICATION = ROOT / "results/verify/logic_adjudication.json"
FINALS = {"logic", "other_family", "not_a_fault"}


@cache
def act_text_fields(act_id):
    law = act(act_id)
    units = as_list(law.get("조문", {}).get("조문단위"))
    fields = [t for unit in units for t in texts(unit) + texts(as_list(unit.get("항")))]
    return tuple(fields + [t for unit in as_list(law.get("부칙", {}).get("부칙단위"))
                           for t in texts(unit.get("부칙내용"))])


DECREES = ROOT / "data/decree"


def strings(node):
    if isinstance(node, str):
        yield node
    elif isinstance(node, dict):
        for value in node.values():
            yield from strings(value)
    elif isinstance(node, list):
        for value in node:
            yield from strings(value)


@cache
def decree_fields(decree_id):
    return tuple(strings(read_json(DECREES / f"{decree_id}.json")))


def check_adjudication(rows, published):
    """Check the third reading's verdicts against the assignment and the cited acts."""
    assign = read_json(SPEC_DIR / "assign/adj.json")
    wanted = sorted(assign["disagreements"] + assign["missing_specs"])
    queue = {item["id"]: item.get("act_id") for item in read_json(ROOT / "results/verify/second_queue.json")["items"]}
    errors = []
    if not isinstance(rows, list):
        return ["expected an array"]
    ids = [row.get("id") if isinstance(row, dict) else None for row in rows]
    if ids != wanted:
        missing, unexpected = sorted(set(wanted) - set(ids)), sorted(set(ids) - set(wanted))
        errors.append(f"expected {len(wanted)} IDs in order, missing={missing}, unexpected={unexpected}")
    for row in rows:
        if not isinstance(row, dict):
            errors.append("expected an object")
            continue
        fault_id, final, family, kind, grade = (row.get(k) for k in ("id", "final", "family", "kind", "grade"))
        where = f"{fault_id}"
        if final not in FINALS:
            errors.append(f"{where}: invalid final")
        elif final == "not_a_fault":
            if kind != "-" or grade != "excluded":
                errors.append(f"{where}: not_a_fault takes kind '-' and grade excluded")
        else:
            info = KINDS.get(kind)
            if info is None or info.family != family:
                errors.append(f"{where}: kind must be in the closed list and match family")
            elif (final == "logic") != (family == "logic"):
                errors.append(f"{where}: final and family disagree")
            if grade not in {"certain", "probable", "excluded"}:
                errors.append(f"{where}: invalid grade")
        if not nonblank(row.get("note")):
            errors.append(f"{where}: missing note")
        quote = row.get("quote")
        pub = published.get(fault_id, {})
        acts = {act_titles().get(norm_name(pub.get(k) or "")) for k in ("citing", "target")} | {queue.get(fault_id)}
        acts.discard(None)
        if not nonblank(quote) or not any(quote in f for a in acts for f in act_text_fields(a)):
            errors.append(f"{where}: quote is not verbatim in the cited acts")
        if "decree_quote" in row or "decree_id" in row:
            decree_id, decree_quote = row.get("decree_id"), row.get("decree_quote")
            if not (isinstance(decree_id, str) and re.fullmatch(r"[0-9]{6}", decree_id)) or not nonblank(decree_quote):
                errors.append(f"{where}: decree_quote needs a six-digit decree_id")
            elif not (DECREES / f"{decree_id}.json").is_file():
                errors.append(f"{where}: decree {decree_id} is not cached under data/decree")
            elif not any(decree_quote in f for f in decree_fields(decree_id)):
                errors.append(f"{where}: decree_quote is not verbatim in decree {decree_id}")
    return errors


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("files", nargs="*", type=Path)
    args = parser.parse_args()
    files = args.files or [SPEC_DIR / f"part{n}.json" for n in (1, 2, 3)]
    all_rows = read_json(ROOT / "results/errors.json")
    retracted_path = ROOT / "results/retracted.json"
    retracted = read_json(retracted_path) if retracted_path.is_file() else []
    # Specs cover the logic faults of the Norm reading (L/R rows). A-stage rows (source a-*) were read separately.
    published = sorted(row["id"] for row in all_rows
                       if row["family"] == "logic" and row["grade"] in {"certain", "probable"}
                       and not row["source"].startswith("a-"))
    published_set = set(published)
    # A spec stays as the reading record of a fault later retracted or moved to another family.
    specifiable = published_set | {row["id"] for row in all_rows} | {row["id"] for row in retracted}
    failed = False
    owner = {}
    for path in files:
        try:
            specs = read_json(path)
        except (OSError, ValueError) as err:
            print(f"{path}: {err}")
            failed = True
            continue
        if not isinstance(specs, list):
            print(f"{path}: expected an array of specs")
            failed = True
            continue

        seen, errors = [], []
        for i, spec in enumerate(specs, 1):
            fault_id = spec.get("id") if isinstance(spec, dict) else None
            if not isinstance(fault_id, str) or fault_id not in specifiable:
                errors.append(f"row {i}: expected a published logic ID")
            else:
                seen.append(fault_id)
                if fault_id in owner:
                    errors.append(f"row {i} ({fault_id}): already specified in {owner[fault_id]}")
                owner.setdefault(fault_id, path.name)
            errors.extend(f"row {i} ({fault_id}): {message}" for message in check_spec(spec))
        duplicates = sorted(fault_id for fault_id, count in Counter(seen).items() if count > 1)
        if duplicates:
            errors.append(f"duplicate IDs: {', '.join(duplicates)}")
        if seen != sorted(seen):
            errors.append("IDs are not in order")
        if errors:
            failed = True
            for error in errors:
                print(f"{path}: {error}")
        else:
            print(f"{path}: {len(specs)} specs and all quotations verified")
    if not args.files:
        missing = sorted(published_set - set(owner))
        if missing:
            failed = True
            print(f"{len(missing)} published logic IDs have no spec: {', '.join(missing)}")
        else:
            print(f"all {len(published)} published logic IDs specified once")
        if ADJUDICATION.is_file():
            rows = {row["id"]: row for row in retracted} | {row["id"]: row for row in all_rows}
            errors = check_adjudication(read_json(ADJUDICATION), rows)
            failed |= bool(errors)
            for error in errors:
                print(f"{ADJUDICATION.name}: {error}")
            if not errors:
                print(f"{ADJUDICATION.name}: all verdicts and quotations verified")
    return int(failed)


if __name__ == "__main__":
    raise SystemExit(main())
