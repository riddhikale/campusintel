import pandas as pd

from pipeline.extract_llm import ALLOWED_METRICS
from pipeline.normalize import normalize_branch, normalize_year

COLUMNS = ["branch", "academic_year", "metric", "value", "unit", "source_line"]
UNITS = {"students_placed": "count", "companies_visited": "count",
         "placement_rate_pct": "percent"}  


def rows_to_long(rows: list[dict], alias_map: dict):
    """Extracted rows -> (long_df, issues), the same shape normalize_table returns."""
    records, issues = [], []
    for i, r in enumerate(rows, start=1):
        metric = str(r.get("metric", "")).strip()
        if metric not in ALLOWED_METRICS:
            issues.append({"line": i, "problem": f"Unknown metric: {metric!r}"})
            continue
        try:
            year = normalize_year(r.get("academic_year"))
        except ValueError as err:
            issues.append({"line": i, "problem": str(err)})
            continue
        branch = normalize_branch(r.get("branch", ""), alias_map)
        if branch is None:
            issues.append({"line": i, "problem": f"Unknown branch: {r.get('branch')!r}"})
            continue
        try:
            value = float(r.get("value"))
        except (TypeError, ValueError):
            issues.append({"line": i, "problem": f"Not a number: {r.get('value')!r}"})
            continue
        if pd.isna(value):
            issues.append({"line": i, "problem": "Missing value"})
            continue
        records.append({"branch": branch, "academic_year": year, "metric": metric,
                        "value": value, "unit": UNITS.get(metric, "LPA"), "source_line": i})
    return pd.DataFrame(records, columns=COLUMNS), issues