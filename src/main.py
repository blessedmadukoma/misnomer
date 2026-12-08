import csv
import os
import re
import sqlite3
from collections.abc import Generator
from contextlib import contextmanager
from pathlib import Path

from dotenv import load_dotenv


def read_file(fpath: Path) -> list[list[str]]:
    with open(fpath, newline="", encoding="utf-8-sig") as file:
        return list(csv.reader(file))


@contextmanager
def dbconn(db_path: Path) -> Generator[sqlite3.Connection]:
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row

    try:
        yield conn
    finally:
        conn.close()


TABLE_NAME = "orders"


def extract_quoted_codes(description: str) -> list[str]:
    quote_pattern = re.compile(r'(["\'])(.*?)\1')
    results: list[str] = []

    for line in description.splitlines():
        if line.lstrip().startswith(('"', "'")):
            results.extend(match.group(2) for match in quote_pattern.finditer(line))

    return results


def main() -> None:
    csv_folder_path = Path(
        os.environ.get("MISNOMER_DESCRIPTIONS", "examples/descriptions")
    )
    bird_dev_db_path = Path(os.environ.get("MISNOMER_DB", "examples/shop.sqlite"))

    for csv_file in csv_folder_path.glob("*.csv"):
        table_name = csv_file.stem
        file_content = read_file(csv_file)
        # header = file_content[0]
        # print(header)

        column_name = ""
        codes = []
        for csv_rows in file_content[1:]:
            column_name = csv_rows[0]
            value_description = csv_rows[4]

            codes = extract_quoted_codes(value_description)

            if len(codes) > 0:
                # for each column with codes
                query = f'SELECT "{column_name}", COUNT(*) FROM "{table_name}" GROUP BY "{column_name}"'
                with dbconn(bird_dev_db_path) as conn:
                    rows = conn.execute(query).fetchall()

                db_counts: dict[str, int] = {}
                null_count: int | None = None

                for val, count in rows:
                    if val is None:
                        null_count = int(count)
                    else:
                        db_counts[str(val)] = int(count)

                valid_codes = set(codes)

                # Flags: values in the DB data that are NOT in valid_codes (with row count)
                flags = [
                    (val, count)
                    for val, count in db_counts.items()
                    if val not in valid_codes
                ]

                # Notes: valid codes that do NOT appear in the DB data
                notes = [code for code in codes if code not in db_counts]

                print(f"====== Table: {table_name} ======")
                print(f"------ Column: {column_name} ---")
                print("Query:", query)
                print("Flags:", flags)
                print("Notes:", notes)
                if null_count is not None:
                    print(f"Nulls: {null_count}")


if __name__ == "__main__":
    load_dotenv()
    main()
