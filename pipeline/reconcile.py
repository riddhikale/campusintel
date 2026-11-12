import pandas as pd
from sqlalchemy import text

TRUST = {"official": 1, "survey": 2, "aggregator": 3}   # lower = more trusted
TOLERANCE = {"count": 0.0, "LPA": 0.02, "percent": 0.02}  # allowed relative difference

_SELECT = """
SELECT c.name AS college,
       COALESCE(b.standard_name, '(whole college)') AS branch,
       m.academic_year, m.metric, m.unit, m.value,
       s.id AS source_id, s.name AS source_name, s.source_type
FROM placement_metrics m
JOIN colleges c ON c.id = m.college_id
JOIN sources  s ON s.id = m.source_id
LEFT JOIN branches b ON b.id = m.branch_id
"""
# Only approved reports are visible to the dashboard.
QUERY = text(_SELECT + "WHERE s.status = 'approved'")
# For a reviewer: everything approved, plus the one pending report being reviewed.
REVIEW_QUERY = text(_SELECT + "WHERE s.status = 'approved' OR s.id = :sid")

OUT_COLS = ["college", "branch", "academic_year", "metric", "trusted_source",
            "trusted_value", "other_source", "other_value", "diff_pct", "status", "hint"]


def load_metrics(session) -> pd.DataFrame:
    return pd.read_sql(QUERY, session.connection())


def load_metrics_for_review(session, source_id: int) -> pd.DataFrame:
    return pd.read_sql(REVIEW_QUERY, session.connection(), params={"sid": source_id})


def likely_reason(metric: str, diff_pct: float) -> str:
    if abs(diff_pct) > 30:
        return "Very large gap: check for a wrong year label or a unit mix-up"
    if metric == "students_placed":
        return "Different counting rule (students vs offers) or a different cut-off date"
    if metric in ("avg_ctc_lpa", "median_ctc_lpa"):
        return "Different population (e.g. zero-package or higher-study students) or a different year label"
    if metric == "highest_ctc_lpa":
        return "Different treatment of internship stipends or one-off offers"
    return "Check the source's definition of this metric"


def reconcile(df: pd.DataFrame, tolerance: dict = TOLERANCE) -> pd.DataFrame:
    """Compare every source against the most trusted one for the same fact."""
    if df.empty:
        return pd.DataFrame(columns=OUT_COLS)

    df = df.copy()
    df["trust"] = df["source_type"].map(TRUST).fillna(99)
    keys = ["college", "branch", "academic_year", "metric"]

    rows = []
    for key, g in df.groupby(keys):
        if g["source_id"].nunique() < 2:
            continue                                   # one source: nothing to compare
        g = g.sort_values(["trust", "source_name"])    # ties broken by name, so results are stable
        ref = g.iloc[0]
        tol = tolerance.get(ref["unit"], 0.0)

        for _, other in g.iloc[1:].iterrows():
            diff = other["value"] - ref["value"]
            if ref["value"] != 0:
                rel = diff / abs(ref["value"])
            else:
                rel = 0.0 if diff == 0 else float("inf")
            conflict = abs(rel) > tol
            rows.append({
                **dict(zip(keys, key)),
                "trusted_source": ref["source_name"], "trusted_value": ref["value"],
                "other_source": other["source_name"], "other_value": other["value"],
                "diff_pct": round(rel * 100, 1),
                "status": "conflict" if conflict else "agree",
                "hint": likely_reason(key[3], rel * 100) if conflict else "",
            })

    return pd.DataFrame(rows, columns=OUT_COLS)


def summary(result: pd.DataFrame) -> dict:
    return {"comparisons": len(result),
            "agree": int((result["status"] == "agree").sum()),
            "conflict": int((result["status"] == "conflict").sum())}