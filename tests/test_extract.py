from misnomer.extract import (
    extract_bullet_codes,
    extract_codes,
    extract_colon_codes,
    extract_list_codes,
    extract_quoted_codes,
)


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


def test_extract_codes_lists_each_code_once() -> None:
    codes = extract_codes('"A": a\n• A: b\n• B: c\n• B: d')
    assert sorted(codes) == ["A", "B"]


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


def test_extract_list_codes_skips_formulas() -> None:
    assert extract_list_codes("eligible FRPM rate = FRPM / Enrollment") == []
    assert extract_list_codes("price / day = rental_rate / retal_duration") == []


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
