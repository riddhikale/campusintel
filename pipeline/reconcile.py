import pandas as pd
from sqlalchemy import text

TRUST = {"official": 1, "survey": 2, "aggregator": 3}   # lower = more trusted
TOLERANCE = {"count": 0.0, "LPA": 0.02, "percent": 0.02}  # allowed relative difference

QUERY = text("""
SELECT c.name AS college,
       COALESCE(b.standard_name, '(whole college)') AS branch,
       m.academic_year, m.metric, m.unit, m.value,
       s.id AS source_id, s.name AS source_name, s.source_type
FROM placement_metrics m
JOIN colleges c ON c.id = m.college_id
JOIN sources  s ON s.id = m.source_id
LEFT JOIN branches b ON b.id = m.branch_id
""")

OUT_COLS = ["college", "branch", "academic_year", "metric", "trusted_source",
            "trusted_value", "other_source", "other_value", "diff_pct", "status", "hint"]