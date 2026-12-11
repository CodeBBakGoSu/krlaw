"""Export errors.json to Parquet, XLSX, SQLite and one CSV per family."""

from __future__ import annotations

import argparse
import json
import sqlite3
import sys
from collections import Counter
from collections.abc import Iterable
from contextlib import closing
from datetime import datetime
from pathlib import Path
from tempfile import TemporaryDirectory


DEFAULT_INPUT = Path(__file__).resolve().parents[1] / "results" / "errors.json"
FAMILIES = ("reference", "numbering", "wording", "logic", "outdated")
GRADES = ("certain", "probable", "candidate", "excluded")
Fault = dict[str, str | None]


def read_faults(path: Path) -> tuple[list[str], list[Fault]]:
    faults = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(faults, list):
        raise ValueError(f"{path} must contain a JSON array")

    for index, fault in enumerate(faults, 1):
        if not isinstance(fault, dict):
            raise ValueError(f"Row {index} must contain an object")
        for column, value in fault.items():
            if value is not None and not isinstance(value, str):
                raise ValueError(f"Row {index} column {column} must be text or null")
        if fault.get("family") not in FAMILIES or fault.get("grade") not in GRADES:
            raise ValueError(f"Row {index} has an unknown or missing family or grade")

    columns = list(dict.fromkeys(column for fault in faults for column in fault))
    return columns or ["id", "family", "grade"], faults


def csv_line(values: Iterable[str | None]) -> str:
    # Quote every text cell so an empty string remains distinct from a bare null.
    cells = ("" if value is None else '"' + value.replace('"', '""') + '"' for value in values)
    return ",".join(cells) + "\r\n"


def write_csv(path: Path, columns: list[str], faults: list[Fault]) -> None:
    with path.open("w", encoding="utf-8-sig", newline="") as output:
        output.write(csv_line(columns))
        for fault in faults:
            output.write(csv_line(fault.get(column) for column in columns))


def sql_identifier(name: str) -> str:
    return '"' + name.replace('"', '""') + '"'


def write_sqlite(path: Path, columns: list[str], faults: list[Fault]) -> None:
    definitions = ", ".join(f"{sql_identifier(column)} TEXT" for column in columns)
    placeholders = ", ".join("?" for _ in columns)
    with closing(sqlite3.connect(path)) as db, db:
        db.execute(f"CREATE TABLE faults ({definitions})")
        db.executemany(
            f"INSERT INTO faults VALUES ({placeholders})",
            (tuple(fault.get(column) for column in columns) for fault in faults),
        )
        for column, values in (("family", FAMILIES), ("grade", GRADES)):
            for value in values:
                db.execute(
                    f"CREATE VIEW {column}_{value} AS "
                    f"SELECT * FROM faults WHERE {column} = '{value}'"
                )


def write_parquet(path: Path, columns: list[str], faults: list[Fault]) -> None:
    import pyarrow as pa
    import pyarrow.parquet as pq

    schema = pa.schema([(column, pa.string()) for column in columns])
    pq.write_table(pa.Table.from_pylist(faults, schema=schema), path)


def write_xlsx(path: Path, columns: list[str], by_family: dict[str, list[Fault]]) -> None:
    import xlsxwriter

    options = {"strings_to_formulas": False, "strings_to_urls": False}
    with xlsxwriter.Workbook(path, options) as workbook:
        workbook.set_properties({"created": datetime(1980, 1, 1)})
        summary = workbook.add_worksheet("summary")
        summary.write_row(0, 0, ("family", *GRADES, "total"))
        totals = Counter()
        for index, (family, faults) in enumerate(by_family.items(), 1):
            counts = Counter(fault["grade"] for fault in faults)
            totals.update(counts)
            summary.write_row(index, 0, (family, *(counts[g] for g in GRADES), len(faults)))

            sheet = workbook.add_worksheet(family)
            sheet.write_row(0, 0, columns)
            sheet.freeze_panes(1, 0)
            sheet.autofilter(0, 0, len(faults), len(columns) - 1)
            for row_index, fault in enumerate(faults, 1):
                for column_index, column in enumerate(columns):
                    value = fault.get(column)
                    if value is not None and sheet.write_string(row_index, column_index, value) != 0:
                        raise ValueError(f"XLSX cannot store {family} row {row_index} column {column}")

        summary.write_row(len(by_family) + 1, 0, ("total", *(totals[g] for g in GRADES), sum(totals.values())))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=DEFAULT_INPUT, help="fault JSON file")
    parser.add_argument("--output-dir", type=Path, help="export directory (defaults to the input directory)")
    args = parser.parse_args()
    output_dir = args.output_dir or args.input.parent

    columns, faults = read_faults(args.input)
    by_family: dict[str, list[Fault]] = {family: [] for family in FAMILIES}
    for fault in faults:
        by_family[fault["family"]].append(fault)

    output_dir.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=output_dir, prefix=".export-results-") as temporary:
        staging = Path(temporary)
        files = [Path("errors.sqlite")]
        write_sqlite(staging / files[0], columns, faults)

        (staging / "by-family").mkdir()
        for family, family_faults in by_family.items():
            path = Path("by-family") / f"{family}.csv"
            write_csv(staging / path, columns, family_faults)
            files.append(path)

        for name, package, writer, rows in (
            ("errors.parquet", "pyarrow", write_parquet, faults),
            ("errors.xlsx", "XlsxWriter", write_xlsx, by_family),
        ):
            path = Path(name)
            try:
                writer(staging / path, columns, rows)
            except ImportError as error:
                print(
                    f"Skipped {name} ({error}). Install with `python3 -m pip install {package}`.",
                    file=sys.stderr,
                )
            else:
                files.append(path)

        (output_dir / "by-family").mkdir(exist_ok=True)
        for path in files:
            (staging / path).replace(output_dir / path)

    print(f"Exported {len(faults)} faults to {len(files)} files in {output_dir}")


if __name__ == "__main__":
    main()
