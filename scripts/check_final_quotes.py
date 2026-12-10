"""Check adjudication quotes against the cited law and promulgation number."""

import json
import re
from functools import cache
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
API = ROOT / "data" / "api"
FINAL = ROOT / "results" / "verify" / "final.json"


def strings(value):
    if isinstance(value, str):
        yield value
    elif isinstance(value, list):
        for item in value:
            yield from strings(item)
    elif isinstance(value, dict):
        for item in value.values():
            yield from strings(item)


def without_whitespace(value):
    return re.sub(r"\s+", "", value)


@cache
def source_texts(source, include_amendment):
    match = re.fullmatch(r"([0-9]{6}) 제([0-9]+)호", source)
    if not match:
        return ()
    act_id, promulgation = match.groups()
    promulgation = promulgation.lstrip("0")
    paths = [API / f"{act_id}.json", *sorted(API.glob(f"{act_id}_????????.json"))]
    texts = set()
    for path in paths:
        if not path.is_file():
            continue
        act = json.loads(path.read_text(encoding="utf-8"))["법령"]
        info = act["기본정보"]
        if info["법령ID"] != act_id:
            continue
        addenda = (act.get("부칙") or {}).get("부칙단위") or []
        if isinstance(addenda, dict):
            addenda = [addenda]
        for unit in addenda:
            if str(unit.get("부칙공포번호", "")).lstrip("0") == promulgation:
                texts.update(strings(unit.get("부칙내용")))
        if include_amendment and str(info["공포번호"]).lstrip("0") == promulgation:
            texts.update(strings((act.get("개정문") or {}).get("개정문내용")))
    return tuple(without_whitespace(value) for value in texts if value.strip())


def main():
    rows = json.loads(FINAL.read_text(encoding="utf-8"))["rows"]
    checked = errors = 0
    for finding_id, row in rows.items():
        for prefix, required_class in (
            ("deeming", "stale_saved"),
            ("amending", "data_issue"),
        ):
            quote = row[f"{prefix}_quote"]
            source = row.get(f"{prefix}_source", "")
            if not quote.strip():
                if row["class"] == required_class or source:
                    print(f"{finding_id} {prefix}_quote: missing quote")
                    errors += 1
                continue
            texts = source_texts(source, include_amendment=prefix == "amending")
            if not texts:
                print(f"{finding_id} {prefix}_quote: source not found ({source})")
                errors += 1
                continue
            for line_number, line in enumerate(quote.splitlines(), 1):
                needle = without_whitespace(line)
                if not needle:
                    continue
                checked += 1
                if not any(needle in value for value in texts):
                    print(f"{finding_id} {prefix}_quote line {line_number} not found in {source}")
                    errors += 1

    print(f"{len(rows)} rows, {checked} quote lines checked, {errors} errors")
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
