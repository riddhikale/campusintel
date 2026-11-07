import json

import pandas as pd
from sqlalchemy import text

from pipeline.reconcile import QUERY, TRUST

KEYS = ["college", "branch", "academic_year", "metric"]
MEASURES = ["students_placed", "avg_ctc_lpa", "highest_ctc_lpa"]

def fetch_metrics(conn) -> pd.DataFrame:
    return pd.read_sql(QUERY, conn)


def fetch_dq(conn) -> pd.DataFrame:
    return pd.read_sql(
        text("SELECT run_id, rule_name, passed, failed, run_time FROM dq_results"), conn)


def fetch_audit(conn) -> pd.DataFrame:
    return pd.read_sql(
        text('SELECT "user", action, table_name, new_value, timestamp '
             "FROM audit_log ORDER BY id DESC"), conn)


def trusted_metrics(df: pd.DataFrame) -> pd.DataFrame:
    """One value per fact: when several sources report it, keep the most trusted."""
    if df.empty:
        return df
    d = df.copy()
    d["trust"] = d["source_type"].map(TRUST).fillna(99)
    d = d.sort_values(["trust", "source_name"])
    return d.drop_duplicates(KEYS, keep="first").drop(columns="trust")
