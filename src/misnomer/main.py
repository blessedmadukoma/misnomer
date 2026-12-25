import argparse
import csv
import difflib
import os
import sqlite3
from collections.abc import Generator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

from misnomer.extract import extract_codes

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
    suggestions: list[tuple[str, list[tuple[str, int]]]] | None = None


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
    conn = sqlite3.connect(f"{db_path.resolve().as_uri()}?mode=ro", uri=True)
    conn.setconfig(sqlite3.SQLITE_DBCONFIG_DQS_DML, False)
    conn.row_factory = sqlite3.Row

    try:
        yield conn
    finally:
        conn.close()


def quote_ident(name: str) -> str:
    """Quote a SQLite identifier safely."""
    return '"' + name.replace('"', '""') + '"'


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
        valid_codes = set(codes)

        for db_row in db_rows:
            val, count = db_row[0], int(db_row[1])
            if val is None:
                null_count += count
            elif isinstance(val, str) and val.strip(BLANK_CHARS) == "":
                blank_count += count
            elif val not in valid_codes:
                split_codes = dict.fromkeys(
                    code.strip() for code in str(val).split(",")
                )
                for code in split_codes:
                    db_counts[code] = db_counts.get(code, 0) + count
            else:
                text = str(val)
                db_counts[text] = db_counts.get(text, 0) + count

        flags = [
            (val, count) for val, count in db_counts.items() if val not in valid_codes
        ]
        notes = [code for code in codes if code not in db_counts]

        suggestions: list[tuple[str, list[tuple[str, int]]]] = []

        for note in notes:
            case_matches = [
                flag for flag in flags if note.lower() == str(flag[0]).lower()
            ]
            if case_matches:
                suggestions.append((note, case_matches))
            else:
                flags_strings = [flag[0] for flag in flags]
                suggested_codes = difflib.get_close_matches(
                    note, flags_strings, n=2, cutoff=0.75
                )
                if suggested_codes:
                    close_matches = [
                        (code, db_counts[code]) for code in suggested_codes
                    ]
                    suggestions.append((note, close_matches))

        return ColumnReport(
            table=table_name,
            column=column_name,
            query=query,
            nulls=null_count,
            blanks=blank_count,
            flags=flags,
            notes=notes,
            suggestions=suggestions,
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
    if report.suggestions:
        lines.append("Suggestions:")
        for note, pairs in report.suggestions:
            for flagged_code, row_count in pairs:
                lines.append(f"  - {note} → {flagged_code} ({row_count} rows)")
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
