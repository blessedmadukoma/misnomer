import csv
import json
import re
import sqlite3
from collections.abc import Generator
from contextlib import contextmanager
from pathlib import Path

"""
TODO:
    The changes for step 7 are already in your to-do:

    Add the --db and --descriptions arguments.
    Loop over every CSV in the folder, and use the file name as the table name.
    Check every row that has a value_description with quoted codes.
    Parse the code at the start of each line, in single or double quotes.
    Put the table and column names in double quotes in the SQL. The order table needs this, because order is a SQL keyword.
    Report NULLs and whitespace values separately, and show ' ' with its quotes so that you can see it.

"""


def read_file(fpath: Path) -> list[list[str]]:
    with open(fpath, newline="", encoding="utf-8") as file:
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
    pattern = r'^\s*(["\'])(.*?)\1'
    return [
        match.group(2)
        for match in re.finditer(pattern, description.strip(), flags=re.MULTILINE)
    ]


# def example() -> tuple[str, str, list[str], list[str], str]:
#     orders_file_path = Path("./examples/descriptions/" + TABLE_NAME + ".csv")
#     reader = read_file(orders_file_path)
#     column_name = ""
#     value_description = ""
#     for csv_row in reader[1:]:
#         column_name = csv_row[0]
#         value_description = csv_row[4]

#     orders_db_path = Path("./examples/shop.sqlite")
#     query = "SELECT status, COUNT(*) FROM orders GROUP BY status"
#     with dbconn(orders_db_path) as conn:
#         rows = conn.execute(query).fetchall()

#     data_codes = set()
#     for db_row in rows:
#         data_codes.add(db_row["status"])

#     description_codes = set()
#     description_codes_split = value_description.split(",")
#     for split_code in description_codes_split:
#         desc_code = split_code.split("=")[0]
#         description_codes.add(desc_code.strip())

#     missing_from_description = data_codes - description_codes

#     return (
#         column_name,
#         value_description,
#         sorted(missing_from_description),
#         sorted(data_codes),
#         query,
#     )


def main() -> None:
    words = """
    "PRIJEM" stands for credit
    "PREVOD Z UCTU" :collection from another bank
    'A' stands for contract finished, no problems;
    Unit："USD"
    each bank has unique two-letter code
    """

    codes = extract_quoted_codes(words)
    print(json.dumps(codes))


if __name__ == "__main__":
    main()
