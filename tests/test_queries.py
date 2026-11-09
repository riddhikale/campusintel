import pandas as pd

from pipeline.queries import audit_table, dq_summary, to_wide, trusted_metrics,load_quality

COLS = ["college", "branch", "academic_year", "metric", "unit", "value",
        "source_id", "source_name", "source_type"]


def test_trusted_metrics_prefers_official():
    df = pd.DataFrame([
        ("X", "IT", "2024-25", "avg_ctc_lpa", "LPA", 14.1, 2, "site.csv", "aggregator"),
        ("X", "IT", "2024-25", "avg_ctc_lpa", "LPA", 15.0, 1, "official.csv", "official"),
    ], columns=COLS)
    out = trusted_metrics(df)
    assert len(out) == 1 and out.iloc[0]["value"] == 15.0


def test_to_wide_builds_ratio():
    df = pd.DataFrame([
        ("X", "IT", "2024-25", "avg_ctc_lpa", "LPA", 10.0, 1, "o.csv", "official"),
        ("X", "IT", "2024-25", "highest_ctc_lpa", "LPA", 40.0, 1, "o.csv", "official"),
        ("X", "IT", "2024-25", "students_placed", "count", 50.0, 1, "o.csv", "official"),
    ], columns=COLS)
    w = to_wide(df)
    assert len(w) == 1 and w.iloc[0]["highest_to_avg"] == 4.0


def test_to_wide_handles_empty_input():
    assert to_wide(pd.DataFrame(columns=COLS)).empty


def test_audit_table_unpacks_json_and_dq_summary_links_sources():
    audit = pd.DataFrame([{
        "user": "demo", "action": "upload", "table_name": "placement_metrics",
        "timestamp": "2026-11-07 10:00:00",
        "new_value": '{"source": "a.csv", "college": "X", "dq_run_id": "run1", '
                     '"loaded": 6, "rejected": {"missing_value": 1, "exact_duplicate": 2}}',
    }])
    tbl = audit_table(audit)
    assert tbl.iloc[0]["loaded"] == 6 and tbl.iloc[0]["rejected"] == 3

    dq = pd.DataFrame([
        {"run_id": "run1", "rule_name": "r1", "passed": 9, "failed": 1, "run_time": "t1"},
        {"run_id": "run2", "rule_name": "r1", "passed": 5, "failed": 0, "run_time": "t2"},
    ])
    s = dq_summary(dq, tbl).set_index("run")
    assert s.loc["run1", "source"] == "a.csv" and s.loc["run1", "pass_rate_pct"] == 90.0
    assert "validation only" in s.loc["run2", "source"]

def test_load_quality_percentages():
    audit = pd.DataFrame([
        {"time": "t", "user": "demo", "action": "upload", "college": "B",
         "source": "b.csv", "loaded": 6, "rejected": 12, "dq_run_id": "r1"},
        {"time": "t", "user": "demo", "action": "upload", "college": "A",
         "source": "a.csv", "loaded": 18, "rejected": 0, "dq_run_id": "r2"},
    ])
    lq = load_quality(audit)
    assert lq.iloc[0]["source"] == "b.csv" and lq.iloc[0]["accepted_pct"] == 33.3
    assert lq.iloc[1]["accepted_pct"] == 100.0