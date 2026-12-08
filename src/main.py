import csv
import json
import os
import re
import sqlite3
from collections.abc import Generator
from contextlib import contextmanager
from pathlib import Path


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
    for csv_file in csv_folder_path.glob("*.csv"):
        table_name = csv_file.stem
        file_content = read_file(csv_file)
        # header = file_content[0]
        # print(header)

        column_name = ""
        codes = []
        for rows in file_content[1:]:
            column_name = rows[0]
            value_description = rows[4]

            codes = extract_quoted_codes(value_description)

            if len(codes) > 0:
                print(
                    f"Table name: {table_name}, column: {column_name}, codes: {json.dumps(codes)}"
                )


if __name__ == "__main__":
    main()
