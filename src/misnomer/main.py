import argparse
import csv
import os
import re
import sqlite3
from collections.abc import Generator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

BLANK_CHARS = " \t\n\x0b\x0c\r\xa0"
SQL_BLANK_CHARS = f"char({', '.join(str(ord(c)) for c in BLANK_CHARS)})"


@dataclass(frozen=True)
class ColumnReport:
    table: str
    column: str
    query: str
    nulls: int
    blanks: int
    flags: list[tuple[str, int]] | None = None
    notes: list[str] | None = None


@dataclass(frozen=True)
class ColumnError:
    table: str
    column: str
    message: str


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
    conn.setconfig(sqlite3.SQLITE_DBCONFIG_DQS_DML, False)
    conn.row_factory = sqlite3.Row

    try:
        yield conn
    finally:
        conn.close()


def quote_ident(name: str) -> str:
    """Quote a SQLite identifier safely."""
    return '"' + name.replace('"', '""') + '"'


def extract_quoted_codes(description: str) -> list[str]:
    quote_pattern = re.compile(r'(["\'])(.*?)\1')
    results: list[str] = []

    for line in description.splitlines():
        if line.lstrip().startswith(('"', "'")):
            results.extend(match.group(2) for match in quote_pattern.finditer(line))

    return results


def extract_bullet_codes(description: str) -> list[str]:
    """Extract candidate codes from bullet lines using structural separators."""
    sep = r"(?::[^\S\n]+\S|(?<![<>!=])=(?!=)[^\S\n]*\S|[^\S\n][\u2013-][^\S\n]+\S)"
    bullet_pattern = re.compile(
        rf"^[^\S\n]*[\u2022\u00b7][^\S\n]*"
        rf"(\S(?:(?!{sep})[^\n])*?\S|\S)"
        rf"(?:[^\S\n]*{sep}.*|[^\S\n]*)$",
        re.MULTILINE,
    )
    return [
        code
        for code in bullet_pattern.findall(description)
        if not code.endswith(":") and not re.match(r"if\s", code, re.IGNORECASE)
    ]


def extract_colon_codes(description: str) -> list[str]:
    """Extract single-token codes from unbulleted 'code: meaning' lines."""
    pattern = re.compile(
        r'^[^\S\n]*([^\s\u2022\u00b7\u0095"\':]+):[^\S\n]+\S',
        re.MULTILINE,
    )
    codes = pattern.findall(description)
    return codes if len(codes) >= 2 else []


def extract_list_codes(description: str) -> list[str]:
    """Extract codes from standalone slash-separated list lines."""
    codes: list[str] = []
    for raw_line in description.splitlines():
        line = raw_line.strip()
        if not line or "/" not in line or "//" in line:
            continue
        if line[0] in "•·\"'" or re.search(r"[.,:;?!()=]", line):
            continue
        parts = [part.strip() for part in line.split("/")]
        if len(parts) >= 2 and all(parts):
            codes.extend(parts)
    return codes


def extract_codes(description: str) -> list[str]:
    combined = (
        extract_quoted_codes(description)
        + extract_bullet_codes(description)
        + extract_colon_codes(description)
        + extract_list_codes(description)
    )
    return list(dict.fromkeys(combined))


def check_column(
    conn: sqlite3.Connection,
    table_name: str,
    column_name: str,
    codes: list[str],
) -> ColumnReport | ColumnError | None:
    """Query a column and return its mismatches, NULLs, and blank counts."""
    q_table = quote_ident(table_name)
    q_col = quote_ident(column_name)

    if codes:
        query = f"SELECT {q_col}, COUNT(*) FROM {q_table} GROUP BY {q_col}"
        try:
            db_rows = conn.execute(query).fetchall()
        except sqlite3.OperationalError as err:
            return ColumnError(
                table=table_name,
                column=column_name,
                message=str(err),
            )

        db_counts: dict[str, int] = {}
        null_count = 0
        blank_count = 0
        for db_row in db_rows:
            val, count = db_row[0], int(db_row[1])
            if val is None:
                null_count += count
            elif isinstance(val, str) and val.strip(BLANK_CHARS) == "":
                blank_count += count
            else:
                text = str(val)
                db_counts[text] = db_counts.get(text, 0) + count

        valid_codes = set(codes)
        flags = [
            (val, count) for val, count in db_counts.items() if val not in valid_codes
        ]
        notes = [code for code in codes if code not in db_counts]

        return ColumnReport(
            table=table_name,
            column=column_name,
            query=query,
            nulls=null_count,
            blanks=blank_count,
            flags=flags,
            notes=notes,
        )

    query = (
        "SELECT "
        f"COUNT(CASE WHEN {q_col} IS NULL THEN 1 END), "
        f"COUNT(CASE WHEN typeof({q_col}) = 'text' "
        f"AND trim({q_col}, {SQL_BLANK_CHARS}) = '' THEN 1 END) "
        f"FROM {q_table}"
    )
    try:
        row = conn.execute(query).fetchone()
    except sqlite3.OperationalError as err:
        return ColumnError(
            table=table_name,
            column=column_name,
            message=str(err),
        )

    null_count = int(row[0])
    blank_count = int(row[1])
    if null_count == 0 and blank_count == 0:
        return None

    return ColumnReport(
        table=table_name,
        column=column_name,
        query=query,
        nulls=null_count,
        blanks=blank_count,
    )


def format_report(report: ColumnReport | ColumnError) -> str:
    """Format a column check result for CLI output."""
    if isinstance(report, ColumnError):
        return f"{report.table}.{report.column}: cannot query: {report.message}"

    lines = [
        f"====== Table: {report.table} ======",
        f"------ Column: {report.column} ---",
        f"Query: {report.query}",
    ]
    if report.flags is not None and report.notes is not None:
        lines.append(f"Flags: {report.flags}")
        lines.append(f"Notes: {report.notes}")
    lines.append(f"Nulls: {report.nulls}")
    lines.append(f"Blanks: {report.blanks}")
    return "\n".join(lines)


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

    with dbconn(db_path) as conn:
        for csv_file in csv_files:
            table_name = csv_file.stem
            file_content = read_file(csv_file)

            for csv_row in file_content[1:]:
                if len(csv_row) < 5:
                    continue
                column_name = csv_row[0].strip()
                if not column_name:
                    continue
                codes = extract_codes(csv_row[4])
                result = check_column(conn, table_name, column_name, codes)
                if result is not None:
                    print(format_report(result))


if __name__ == "__main__":
    main()
