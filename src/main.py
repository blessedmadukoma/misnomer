import csv
import sqlite3
from collections.abc import Generator
from contextlib import contextmanager
from pathlib import Path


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


def example() -> tuple[str, str, list[str], list[str], str]:
    orders_file_path = Path("./examples/descriptions/" + TABLE_NAME + ".csv")
    reader = read_file(orders_file_path)
    column_name = ""
    value_description = ""
    for csv_row in reader[1:]:
        column_name = csv_row[0]
        value_description = csv_row[4]

    orders_db_path = Path("./examples/shop.sqlite")
    query = "SELECT status, COUNT(*) FROM orders GROUP BY status"
    with dbconn(orders_db_path) as conn:
        rows = conn.execute(query).fetchall()

    data_codes = set()
    for db_row in rows:
        data_codes.add(db_row["status"])

    description_codes = set()
    description_codes_split = value_description.split(",")
    for split_code in description_codes_split:
        desc_code = split_code.split("=")[0]
        description_codes.add(desc_code.strip())

    missing_from_description = data_codes - description_codes

    return (
        column_name,
        value_description,
        sorted(missing_from_description),
        sorted(data_codes),
        query,
    )


def main() -> None:
    column_name, value_description, missing_from_description, data_codes, query = (
        example()
    )
    print(f"{TABLE_NAME}.{column_name}")
    print(f"  description says:         {value_description}")
    print(
        f"  data shows:               {len(data_codes)} distinct values: {', '.join(data_codes)}"
    )
    if missing_from_description:
        print(f"  missing from description: {', '.join(missing_from_description)}")
    print(f"  query:                    {query}")


if __name__ == "__main__":
    main()
