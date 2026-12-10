import csv
import sqlite3
from pathlib import Path

import pytest

from misnomer.main import extract_quoted_codes, main

HEADER = [
    "original_column_name",
    "column_name",
    "column_description",
    "data_format",
    "value_description",
]


def make_case(
    tmp_path: Path, values: list[object], codes_text: str, table: str = "t"
) -> tuple[Path, Path]:
    """Build a one-column table `t.c` and a description file for `table`."""
    db = tmp_path / "case.sqlite"
    conn = sqlite3.connect(db)
    conn.execute("CREATE TABLE t (c)")
    conn.executemany("INSERT INTO t VALUES (?)", [(v,) for v in values])
    conn.commit()
    conn.close()

    descriptions = tmp_path / "descriptions"
    descriptions.mkdir()
    with open(descriptions / f"{table}.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(HEADER)
        writer.writerow(["c", "c", "", "text", codes_text])
    return db, descriptions


def run(db: Path, descriptions: Path, capsys: pytest.CaptureFixture[str]) -> str:
    main(["--db", str(db), "--descriptions", str(descriptions)])
    return capsys.readouterr().out


def test_extract_quoted_codes() -> None:
    words = """
    "PRIJEM" stands for credit
    "PREVOD Z UCTU" :collection from another bank
    'A' stands for contract finished, no problems;
    Unit："USD"
    each bank has unique two-letter code
    """
    response = extract_quoted_codes(words)
    assert response == ["PRIJEM", "PREVOD Z UCTU", "A"]


def test_extracted_quotes_2() -> None:
    words = """
    "OWNER" : "USER" : "DISPONENT"
    commonsense evidence:
    the account can only have the right to issue permanent orders or apply for loans
    """
    response = extract_quoted_codes(words)
    assert response == ["OWNER", "USER", "DISPONENT"]


def test_demo_flags_r(capsys: pytest.CaptureFixture[str]) -> None:
    out = run(Path("examples/shop.sqlite"), Path("examples/descriptions"), capsys)
    assert "Flags: [('R', 1)]" in out
    assert "Notes: []" in out


def test_nulls_spaces_and_unused_codes(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    db, descriptions = make_case(tmp_path, ["A", None, " "], '"A": a\n"B": b')
    out = run(db, descriptions, capsys)
    assert "Flags: [(' ', 1)]" in out
    assert "Notes: ['B']" in out
    assert "Nulls: 1" in out


def test_number_values_match_text_codes(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    db, descriptions = make_case(tmp_path, [1, 2, 2], '"1": one\n"2": two')
    out = run(db, descriptions, capsys)
    assert "Flags: []" in out
    assert "Notes: []" in out


def test_cp1252_file_is_read_and_named(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    db, descriptions = make_case(tmp_path, ["A", "B"], '"A": • a')
    csv_file = descriptions / "t.csv"
    csv_file.write_bytes(csv_file.read_text(encoding="utf-8").encode("cp1252"))
    out = run(db, descriptions, capsys)
    assert "not UTF-8, read as cp1252: t.csv" in out
    assert "Flags: [('B', 1)]" in out


def test_short_rows_are_skipped(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    db, descriptions = make_case(tmp_path, ["A", "B"], '"A": a')
    with open(descriptions / "t.csv", "a", encoding="utf-8") as f:
        f.write("\nc,c\n")
    out = run(db, descriptions, capsys)
    assert "Flags: [('B', 1)]" in out


def test_missing_table_is_reported(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    db, descriptions = make_case(tmp_path, ["A"], '"A": a', table="missing")
    out = run(db, descriptions, capsys)
    assert "cannot query: no such table: missing" in out


def test_arguments_override_env(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.setenv("MISNOMER_DB", str(tmp_path / "nope.sqlite"))
    monkeypatch.setenv("MISNOMER_DESCRIPTIONS", str(tmp_path / "nope"))
    out = run(Path("examples/shop.sqlite"), Path("examples/descriptions"), capsys)
    assert "Flags: [('R', 1)]" in out
