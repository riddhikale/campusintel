import pandas as pd

from pipeline.reconcile import reconcile, summary

COLS = ["college", "branch", "academic_year", "metric", "unit", "value",
        "source_id", "source_name", "source_type"]


def make(rows):
    return pd.DataFrame(rows, columns=COLS)