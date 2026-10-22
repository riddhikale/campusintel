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

def test_to_lpa():
    assert to_lpa(820000, "INR") == 8.2
    assert to_lpa(8.2, "LPA") == 8.2
    assert to_lpa(float("nan"), "INR") is None


def test_normalize_table_keeps_missing_and_reports_bad_rows():
    df = pd.DataFrame({
        "Department": ["CSE", "Unknown Dept", "E&TC"],
        "Academic Year": ["2024-2025", "2024-2025", "2024-2025"],
        "Placed": [140, 10, 52],
        "Average Package (INR)": [820000, 500000, None],
        "Max Package (INR)": [3100000, 900000, 1100000],
    })
    long_df, issues = normalize_table(df, load_alias_map())

    assert len(issues) == 1 and "Unknown branch" in issues[0]["problem"]
    cse_avg = long_df[(long_df.branch == "Computer Science and Engineering")
                      & (long_df.metric == "avg_ctc_lpa")].iloc[0]
    assert cse_avg.value == 8.2 and cse_avg.unit == "LPA"
    etc_avg = long_df[(long_df.branch == "Electronics and Telecommunication")
                      & (long_df.metric == "avg_ctc_lpa")].iloc[0]
    assert pd.isna(etc_avg.value)