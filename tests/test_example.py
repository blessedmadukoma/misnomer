from src.example import example


def test_example_reports_r() -> None:
    _, _, missing, _, _ = example()
    assert "R" in missing
    assert "P" not in missing
    assert "S" not in missing
