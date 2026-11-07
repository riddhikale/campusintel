import pandas as pd

from pipeline.reconcile import reconcile, summary

COLS = ["college", "branch", "academic_year", "metric", "unit", "value",
        "source_id", "source_name", "source_type"]


def make(rows):
    return pd.DataFrame(rows, columns=COLS)

def test_single_source_is_not_compared():
    df = make([("X", "IT", "2024-25", "avg_ctc_lpa", "LPA", 8.0, 1, "official.csv", "official")])
    assert reconcile(df).empty


def test_official_is_the_reference_and_difference_is_flagged():
    df = make([
        ("X", "IT", "2024-25", "avg_ctc_lpa", "LPA", 14.1, 2, "site.csv", "aggregator"),
        ("X", "IT", "2024-25", "avg_ctc_lpa", "LPA", 15.0, 1, "official.csv", "official"),
    ])
    r = reconcile(df).iloc[0]
    assert r["trusted_source"] == "official.csv"
    assert r["status"] == "conflict"
    assert r["diff_pct"] == -6.0
    assert r["hint"] != ""


def test_small_package_difference_is_within_tolerance():
    df = make([
        ("X", "IT", "2024-25", "avg_ctc_lpa", "LPA", 14.62, 1, "official.csv", "official"),
        ("X", "IT", "2024-25", "avg_ctc_lpa", "LPA", 14.6, 2, "site.csv", "aggregator"),
    ])
    assert reconcile(df).iloc[0]["status"] == "agree"


def test_counts_must_match_exactly():
    df = make([
        ("X", "IT", "2024-25", "students_placed", "count", 74, 1, "official.csv", "official"),
        ("X", "IT", "2024-25", "students_placed", "count", 73, 2, "site.csv", "aggregator"),
    ])
    assert reconcile(df).iloc[0]["status"] == "conflict"


def test_summary_counts():
    df = make([
        ("X", "IT", "2024-25", "students_placed", "count", 74, 1, "o.csv", "official"),
        ("X", "IT", "2024-25", "students_placed", "count", 70, 2, "s.csv", "aggregator"),
        ("X", "IT", "2024-25", "highest_ctc_lpa", "LPA", 41.0, 1, "o.csv", "official"),
        ("X", "IT", "2024-25", "highest_ctc_lpa", "LPA", 41.0, 2, "s.csv", "aggregator"),
    ])
    assert summary(reconcile(df)) == {"comparisons": 2, "agree": 1, "conflict": 1}