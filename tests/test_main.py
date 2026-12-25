import csv
import sqlite3
from pathlib import Path

import pytest

from misnomer.main import (
    ColumnError,
    ColumnReport,
    check_column,
    dbconn,
    main,
)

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


def test_demo_flags_r(capsys: pytest.CaptureFixture[str]) -> None:
    out = run(Path("examples/shop.sqlite"), Path("examples/descriptions"), capsys)
    assert "('R', 1)" in out
    assert "('PENDING', 2)" in out
    assert "Notes: ['r', 'PENDNIG']" in out
    assert "Suggestions:\n  - r → R (1 rows)\n  - PENDNIG → PENDING (2 rows)" in out


def test_nulls_spaces_and_unused_codes(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    db, descriptions = make_case(tmp_path, ["A", None, " "], '"A": a\n"B": b')
    out = run(db, descriptions, capsys)
    assert "Flags: []" in out
    assert "Notes: ['B']" in out
    assert "Nulls: 1" in out
    assert "Blanks: 1" in out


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
    assert "('R', 1)" in out


def test_bullet_codes_are_checked(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    codes_text = (
        "commonsense reasoning: \n• Slow: 1-33\n• Balanced: 34-66\n• Fast: 66-100"
    )
    db, descriptions = make_case(tmp_path, ["Slow", "Balanced", "x"], codes_text)
    out = run(db, descriptions, capsys)
    assert "Flags: [('x', 1)]" in out
    assert "Notes: ['Fast']" in out


def test_duplicate_code_is_noted_once(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    db, descriptions = make_case(tmp_path, ["B"], '"A": a\n• A: b\n• B: c')
    out = run(db, descriptions, capsys)
    assert "Notes: ['A']" in out


def test_code_lines_are_checked(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    db, descriptions = make_case(tmp_path, [1, 0, 5], "1: active\n0: not active")
    out = run(db, descriptions, capsys)
    assert "Flags: [('5', 1)]" in out
    assert "Notes: []" in out


def test_list_codes_are_checked(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    db, descriptions = make_case(tmp_path, ["left", "right", "x"], "right/ left")
    out = run(db, descriptions, capsys)
    assert "Flags: [('x', 1)]" in out
    assert "Notes: []" in out


def test_blanks_in_column_without_codes(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    db, descriptions = make_case(tmp_path, ["a", "", " ", None], "")
    out = run(db, descriptions, capsys)
    assert "------ Column: c ---" in out
    assert "Blanks: 2" in out
    assert "Nulls: 1" in out
    assert "Flags:" not in out
    assert "Notes:" not in out


def test_nulls_only_column_prints_zero_blanks(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    db, descriptions = make_case(tmp_path, ["a", None], "")
    out = run(db, descriptions, capsys)
    assert "Nulls: 1" in out
    assert "Blanks: 0" in out


def test_column_without_codes_or_blanks_is_skipped(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    db, descriptions = make_case(tmp_path, ["a", 0, "None"], "")
    out = run(db, descriptions, capsys)
    assert "Column: c" not in out


def test_blanks_in_column_with_codes(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    db, descriptions = make_case(tmp_path, ["A", ""], '"A": a\n"B": b')
    out = run(db, descriptions, capsys)
    assert "Blanks: 1" in out
    assert "Notes: ['B']" in out


def test_missing_column_is_reported(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    db, descriptions = make_case(tmp_path, ["A"], "")
    with open(descriptions / "t.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(HEADER)
        writer.writerow(["nope", "nope", "", "text", ""])
    out = run(db, descriptions, capsys)
    assert "t.nope: cannot query:" in out
    assert "no such column" in out


def test_padded_csv_column_name_is_stripped(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    db, descriptions = make_case(tmp_path, [None], "")
    with open(descriptions / "t.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(HEADER)
        writer.writerow([" c ", "c", "", "text", ""])
    out = run(db, descriptions, capsys)
    assert "Column: c" in out
    assert "Nulls: 1" in out


@pytest.mark.parametrize("codes_text", ['"A": a', ""])
def test_nbsp_counts_as_blank_in_coded_and_uncoded_columns(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], codes_text: str
) -> None:
    db, descriptions = make_case(tmp_path, ["A", "\xa0"], codes_text)
    out = run(db, descriptions, capsys)
    if codes_text:
        assert "Flags: []" in out
    assert "Blanks: 1" in out


def test_check_column_returns_structured_report(tmp_path: Path) -> None:
    db, _ = make_case(tmp_path, ["A", None, "\xa0", "X"], '"A": a\n"B": b')
    with dbconn(db) as conn:
        report = check_column(conn, "t", "c", ["A", "B"])
        assert report == ColumnReport(
            table="t",
            column="c",
            query='SELECT "c", COUNT(*) FROM "t" GROUP BY "c"',
            nulls=1,
            blanks=1,
            flags=[("X", 1)],
            notes=["B"],
            suggestions=[],
        )

        clean = check_column(conn, "t", "c", [])
        assert isinstance(clean, ColumnReport)
        assert clean.nulls == 1
        assert clean.blanks == 1
        assert clean.flags is None
        assert clean.suggestions is None

        missing = check_column(conn, "t", "nope", [])
        assert isinstance(missing, ColumnError)
        assert "no such column" in missing.message


def test_database_is_opened_read_only(tmp_path: Path) -> None:
    db, _ = make_case(tmp_path, ["A"], "")
    with dbconn(db) as conn, pytest.raises(sqlite3.OperationalError, match="readonly"):
        conn.execute("CREATE TABLE extra (a)")


def test_suggestions_case_mismatch(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    db, descriptions = make_case(tmp_path, ["R"], '"r": rejected')
    out = run(db, descriptions, capsys)
    assert "Suggestions:" in out
    assert "  - r → R (1 rows)" in out


def test_suggestions_typo_match(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    db, descriptions = make_case(tmp_path, ["PENDING", "PENDING"], '"PENDNIG": pending')
    out = run(db, descriptions, capsys)
    assert "Suggestions:" in out
    assert "  - PENDNIG → PENDING (2 rows)" in out


def test_multi_code_cell_is_not_flagged(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    db, descriptions = make_case(tmp_path, ["A,B", "A, B"], '"A": a\n"B": b')
    out = run(db, descriptions, capsys)
    assert "Flags: []" in out
    assert "Notes: []" in out


def test_comma_code_stays_whole(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    db, descriptions = make_case(tmp_path, ["A,B", "x"], '"A,B": both')
    out = run(db, descriptions, capsys)
    assert "Flags: [('x', 1)]" in out
    assert "Notes: []" in out


def test_repeated_code_in_one_cell_counts_row_once(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    db, descriptions = make_case(tmp_path, ["X,X", "A,X"], '"A": a')
    out = run(db, descriptions, capsys)
    assert "Flags: [('X', 2)]" in out
    assert "Notes: []" in out
