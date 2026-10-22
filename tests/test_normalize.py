import pandas as pd
import pytest

from pipeline.normalize import (load_alias_map, normalize_branch, normalize_table,
                                normalize_year, to_lpa)


@pytest.mark.parametrize("raw, expected", [
    ("2024-25", "2024-25"),
    ("2024-2025", "2024-25"),
    ("2024/25", "2024-25"),
    ("AY 2025-26", "2025-26"),
    ("2025", "2024-25"),
    (2025, "2024-25"),
])

def test_normalize_year_valid(raw, expected):
    assert normalize_year(raw) == expected


@pytest.mark.parametrize("raw", ["2024-27", "abc", "", "24-25", "1850"])
def test_normalize_year_invalid(raw):
    with pytest.raises(ValueError):
        normalize_year(raw)


def test_normalize_branch_handles_aliases_and_messy_text():
    alias_map = load_alias_map()
    assert normalize_branch("  Info   Tech ", alias_map) == "Information Technology"
    assert normalize_branch("E&TC", alias_map) == "Electronics and Telecommunication"
    assert normalize_branch("Basket Weaving", alias_map) is None
