import csv
import sqlite3
from pathlib import Path

import pytest

from misnomer.main import (
    extract_bullet_codes,
    extract_codes,
    extract_colon_codes,
    extract_list_codes,
    extract_quoted_codes,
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
    assert "Flags: [('R', 1)]" in out


def test_extract_bullet_codes() -> None:
    words = (
        "commonsense reasoning: \n"
        "• high: implies that the player is going to be in all of your attack moves\n"
        "• medium: implies that the player will select the attack actions he will join in\n"
        "• low: remain in his position while the team attacks "
    )
    assert extract_bullet_codes(words) == ["high", "medium", "low"]


def test_extract_bullet_codes_with_ranges() -> None:
    words = "commonsense reasoning: \n• Slow: 1-33\n• Balanced: 34-66\n• Fast: 66-100"
    assert extract_bullet_codes(words) == ["Slow", "Balanced", "Fast"]


def test_extract_bullet_codes_skips_lines_without_bullet() -> None:
    words = (
        "Closed / Open/ Planning \n"
        "commonsense evidence: \n"
        "• Closed: It means that the event is closed. The spent and the remaining"
        " won't change anymore.\n"
        "• Open: It means that the event is already opened. The spent and the"
        " remaining will change with new expenses.\n"
        "• Planning: The event is not started yet but is planning. The spent and the"
        " remaining won't change at this stage. "
    )
    assert extract_bullet_codes(words) == ["Closed", "Open", "Planning"]


def test_extract_bullet_codes_ignores_quoted_lines() -> None:
    assert extract_bullet_codes('"A": a\n"B": b') == []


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


def test_extract_codes_lists_each_code_once() -> None:
    codes = extract_codes('"A": a\n• A: b\n• B: c\n• B: d')
    assert sorted(codes) == ["A", "B"]


def test_duplicate_code_is_noted_once(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    db, descriptions = make_case(tmp_path, ["B"], '"A": a\n• A: b\n• B: c')
    out = run(db, descriptions, capsys)
    assert "Notes: ['A']" in out


def test_extract_colon_codes() -> None:
    assert extract_colon_codes("1: active\n0: not active") == ["1", "0"]


def test_extract_colon_codes_with_semicolon() -> None:
    assert extract_colon_codes("0: N;\n1: Y") == ["0", "1"]


def test_extract_colon_codes_after_lead_in_lines() -> None:
    words = (
        "commonsense evidence:\n"
        "Alignment refers to a character's moral and ethical stance and can be used"
        " to describe the overall attitude or behavior of a superhero. Some common"
        " alignments for superheroes include:\n"
        "Good: These superheroes are typically kind, selfless, and dedicated to"
        " protecting others and upholding justice. Examples of good alignments"
        " include Superman, Wonder Woman, and Spider-Man.\n"
        "Neutral: These superheroes may not always prioritize the greater good, but"
        " they are not necessarily evil either. They may act in their own"
        " self-interest or make decisions based on their own moral code. Examples of"
        " neutral alignments include the Hulk and Deadpool."
    )
    assert extract_colon_codes(words) == ["Good", "Neutral"]


def test_extract_colon_codes_skips_ranges_and_arrows() -> None:
    assert extract_colon_codes("0-100 which is calculated by FIFA") == []
    assert extract_colon_codes("higher -> expensive") == []


def test_extract_codes_reads_bullet_and_quoted_lines_once() -> None:
    assert extract_codes("• high: a") == ["high"]
    assert extract_codes('"A": b') == ["A"]


def test_code_lines_are_checked(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    db, descriptions = make_case(tmp_path, [1, 0, 5], "1: active\n0: not active")
    out = run(db, descriptions, capsys)
    assert "Flags: [('5', 1)]" in out
    assert "Notes: []" in out


def test_extract_list_codes() -> None:
    assert extract_list_codes("right/ left") == ["right", "left"]
    assert extract_list_codes("Open/ Closed/ Planning") == [
        "Open",
        "Closed",
        "Planning",
    ]


def test_extract_list_codes_with_spaces() -> None:
    assert extract_list_codes("Organised / Free Form") == ["Organised", "Free Form"]
    assert extract_list_codes("Cover/ Offside Trap") == ["Cover", "Offside Trap"]


def test_extract_list_codes_skips_prose() -> None:
    words = (
        "The abbreviated street address of the school, district, or administrative"
        " authority’s physical location. Note: Some records (primarily records of"
        " closed or retired schools) may not have data in this field."
    )
    assert extract_list_codes(words) == []
    assert (
        extract_list_codes(
            "The website address of the school, district, or administrative authority."
        )
        == []
    )


def test_extract_codes_reads_list_and_bullets_once() -> None:
    words = (
        "Closed / Open/ Planning \n"
        "commonsense evidence: \n"
        "• Closed: It means that the event is closed. The spent and the remaining"
        " won't change anymore.\n"
        "• Open: It means that the event is already opened. The spent and the"
        " remaining will change with new expenses.\n"
        "• Planning: The event is not started yet but is planning. The spent and the"
        " remaining won't change at this stage. "
    )
    assert sorted(extract_codes(words)) == ["Closed", "Open", "Planning"]


def test_list_codes_are_checked(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    db, descriptions = make_case(tmp_path, ["left", "right", "x"], "right/ left")
    out = run(db, descriptions, capsys)
    assert "Flags: [('x', 1)]" in out
    assert "Notes: []" in out


def test_extract_list_codes_skips_formulas() -> None:
    assert extract_list_codes("eligible FRPM rate = FRPM / Enrollment") == []
    assert extract_list_codes("price / day = rental_rate / retal_duration") == []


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


@pytest.mark.parametrize("codes_text", ['"A": a', ""])
def test_nbsp_counts_as_blank_in_coded_and_uncoded_columns(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], codes_text: str
) -> None:
    db, descriptions = make_case(tmp_path, ["A", "\xa0"], codes_text)
    out = run(db, descriptions, capsys)
    if codes_text:
        assert "Flags: []" in out
    assert "Blanks: 1" in out
