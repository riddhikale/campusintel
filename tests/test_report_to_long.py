from pipeline.report_to_long import rows_to_long

ALIAS = {"it": "Information Technology"}


def test_rows_to_long_maps_and_quarantines_bad_rows():
    rows = [
        {"branch": "IT", "academic_year": "2025-26", "metric": "students_placed", "value": 64},
        {"branch": "IT", "academic_year": "2025-26", "metric": "avg_ctc_lpa", "value": 10.4},
        {"branch": "Astrology", "academic_year": "2025-26", "metric": "avg_ctc_lpa", "value": 5},
        {"branch": "IT", "academic_year": "2025-26", "metric": "salary", "value": 5},
    ]
    long_df, issues = rows_to_long(rows, ALIAS)
    assert list(long_df["unit"]) == ["count", "LPA"]
    assert set(long_df["branch"]) == {"Information Technology"}
    assert len(issues) == 2