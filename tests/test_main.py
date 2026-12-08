from misnomer.main import extract_quoted_codes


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
