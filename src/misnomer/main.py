import argparse
import csv
import os
import re
import sqlite3
from collections.abc import Generator
from contextlib import contextmanager
from pathlib import Path

from dotenv import load_dotenv


def read_file(fpath: Path) -> list[list[str]]:
    try:
        with open(fpath, newline="", encoding="utf-8-sig") as file:
            return list(csv.reader(file))
    except UnicodeDecodeError:
        print(f"not UTF-8, read as cp1252: {fpath.name}")
        with open(fpath, newline="", encoding="cp1252") as file:
            return list(csv.reader(file))


@contextmanager
def dbconn(db_path: Path) -> Generator[sqlite3.Connection]:
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row

    try:
        yield conn
    finally:
        conn.close()


def extract_quoted_codes(description: str) -> list[str]:
    quote_pattern = re.compile(r'(["\'])(.*?)\1')
    results: list[str] = []

    for line in description.splitlines():
        if line.lstrip().startswith(('"', "'")):
            results.extend(match.group(2) for match in quote_pattern.finditer(line))

    return results


def main(argv: list[str] | None = None) -> None:
    load_dotenv()

    parser = argparse.ArgumentParser(
        prog="misnomer",
        description="Checks the definitions of a database against its data.",
    )
    parser.add_argument(
        "--db",
        default=Path(os.environ.get("MISNOMER_DB", "examples/shop.sqlite")),
        type=Path,
        help="Path to the SQLite database file",
    )
    parser.add_argument(
        "--descriptions",
        default=Path(os.environ.get("MISNOMER_DESCRIPTIONS", "examples/descriptions")),
        type=Path,
        help="Path to the folder containing table description CSVs",
    )
    args = parser.parse_args(argv)

    db_path: Path = args.db
    descriptions_path: Path = args.descriptions

    if not db_path.is_file():
        parser.error(f"Database file not found: {db_path}")

    if not descriptions_path.is_dir():
        parser.error(f"Descriptions directory not found: {descriptions_path}")

    csv_files = sorted(descriptions_path.glob("*.csv"))
    if not csv_files:
        parser.error(f"No .csv files found in directory: {descriptions_path}")

    for csv_file in csv_files:
        table_name = csv_file.stem
        file_content = read_file(csv_file)
        # header = file_content[0]
        # print(header)

        column_name = ""
        codes = []
        for csv_row in file_content[1:]:
            if len(csv_row) < 5:
                continue
            column_name = csv_row[0]
            value_description = csv_row[4]

            codes = extract_quoted_codes(value_description)

            if len(codes) > 0:
                query = f'SELECT "{column_name}", COUNT(*) FROM "{table_name}" GROUP BY "{column_name}"'
                try:
                    with dbconn(db_path) as conn:
                        db_rows = conn.execute(query).fetchall()
                except sqlite3.OperationalError as err:
                    print(f"cannot query: {err}")
                    continue

                db_counts: dict[str, int] = {}
                null_count: int | None = None

                for db_row in db_rows:
                    val, count = db_row[0], int(db_row[1])
                    if val is None:
                        null_count = count
                    else:
                        db_counts[str(val)] = count

                valid_codes = set(codes)

                flags = [
                    (val, count)
                    for val, count in db_counts.items()
                    if val not in valid_codes
                ]
                notes = [code for code in codes if code not in db_counts]

                print(f"====== Table: {table_name} ======")
                print(f"------ Column: {column_name} ---")
                print("Query:", query)
                print("Flags:", flags)
                print("Notes:", notes)
                if null_count is not None:
                    print(f"Nulls: {null_count}")


if __name__ == "__main__":
    main()
