import pandas as pd

from pipeline.queries import audit_table, dq_summary, to_wide, trusted_metrics

COLS = ["college", "branch", "academic_year", "metric", "unit", "value",
        "source_id", "source_name", "source_type"]


def test_trusted_metrics_prefers_official():
    df = pd.DataFrame([
        ("X", "IT", "2024-25", "avg_ctc_lpa", "LPA", 14.1, 2, "site.csv", "aggregator"),
        ("X", "IT", "2024-25", "avg_ctc_lpa", "LPA", 15.0, 1, "official.csv", "official"),
    ], columns=COLS)
    out = trusted_metrics(df)
    assert len(out) == 1 and out.iloc[0]["value"] == 15.0