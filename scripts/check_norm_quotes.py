"""Check exact quotes and require a norm for every unit, including deletions.

Usage: python3 scripts/check_norm_quotes.py [법령ID]
"""

import argparse
import json
from collections import Counter

from law_api import API, as_list, texts
from norm_units import DELETED, units
from norm_validate import NORM, validate


def raw_passages(act_id: str):
    """Yield the unnormalized API text fields in shared reading-unit order."""
    law = json.loads((API / f"{act_id}.json").read_text(encoding="utf-8"))["법령"]
    for article in as_list((law.get("조문") or {}).get("조문단위")):
        if article.get("조문여부") != "조문":
            continue
        head = article["조문내용"]
        paras = as_list(article.get("항"))
        numbered = [p for p in paras if (p.get("항번호") or "").strip()]
        if numbered and not DELETED.match(head):
            yield from (texts(p) for p in numbered)
        else:
            yield [head, *texts(paras)]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("act_id", nargs="?", default="011357")
    args = parser.parse_args()
    act_id = args.act_id
    if not (act_id.isascii() and act_id.isdigit()):
        parser.error("expected a numeric law ID")
    annotations = NORM / f"{act_id}.json"
    contents = annotations.read_text(encoding="utf-8")
    doc = json.loads(contents)
    reading_units = units(act_id)
    key_counts = Counter(u["key"] for u in reading_units)
    duplicates = sorted(key for key, count in key_counts.items() if count > 1)
    if duplicates:
        raise SystemExit(f"{act_id}: duplicate reading-unit keys: {', '.join(duplicates)}")
    source = {u["key"]: u for u in reading_units}
    raw = dict(zip(source, raw_passages(act_id), strict=True))
    errors = validate(act_id)
    if annotations.read_text(encoding="utf-8") != contents:
        raise SystemExit(f"{act_id}: annotations changed during validation")
    seen = set()
    counts = Counter()

    for i, norm in enumerate(doc["norms"]):
        key = norm["key"]
        if key not in source:
            continue  # The shared validator reports unknown keys.
        unit = source[key]
        if (norm["art"], norm["para"]) != (unit["art"], unit["para"]):
            errors.append(f"norm[{i}] {key}: article or paragraph does not match key")
        quote = norm["quote"]
        if len(quote) < 15 or not any(quote in text for text in raw[key]):
            errors.append(f"norm[{i}] {key}: expected an exact quote of at least 15 characters")
        seen.add(key)
        counts[norm["kind"]] += 1

    for key in source.keys() - seen:
        if source[key]["deleted"]:
            errors.append(f"deleted unit {key} has no norm")
    if errors:
        raise SystemExit("\n".join(errors))

    print(f"{act_id}: {len(doc['norms'])} quotes verified across {len(source)} units "
          f"({sum(u['deleted'] for u in source.values())} deleted)")
    print(", ".join(f"{kind}={count}" for kind, count in sorted(counts.items())))


if __name__ == "__main__":
    main()
