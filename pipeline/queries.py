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

def to_wide(df: pd.DataFrame) -> pd.DataFrame:
    """One row per college + branch + year. Expects one value per fact (use trusted_metrics first)."""
    cols = ["college", "branch", "academic_year"] + MEASURES + ["highest_to_avg"]
    if df.empty:
        return pd.DataFrame(columns=cols)
    w = df.pivot(index=["college", "branch", "academic_year"],
                 columns="metric", values="value").reset_index()
    w.columns.name = None
    for c in MEASURES:
        if c not in w.columns:
            w[c] = float("nan")
    w["highest_to_avg"] = (w["highest_ctc_lpa"] / w["avg_ctc_lpa"]).round(1)
    return w[cols].sort_values(["branch", "academic_year"]).reset_index(drop=True)


def audit_table(audit: pd.DataFrame) -> pd.DataFrame:
    """Unpack the JSON stored in audit_log.new_value into readable columns."""
    cols = ["time", "user", "action", "college", "source", "loaded", "rejected", "dq_run_id"]
    rows = []
    for r in audit.itertuples():
        try:
            info = json.loads(r.new_value) if r.new_value else {}
        except (TypeError, ValueError):
            info = {}
        rejected = info.get("rejected")
        rows.append({
            "time": r.timestamp, "user": r.user, "action": r.action,
            "college": info.get("college"), "source": info.get("source"),
            "loaded": info.get("loaded"),
            "rejected": sum(rejected.values()) if isinstance(rejected, dict) else None,
            "dq_run_id": info.get("dq_run_id"),
        })
    return pd.DataFrame(rows, columns=cols)


def dq_summary(dq: pd.DataFrame, audit_tbl: pd.DataFrame) -> pd.DataFrame:
    """One row per validation run, labelled with the source it belonged to."""
    cols = ["run", "source", "checks", "failed", "pass_rate_pct"]
    if dq.empty:
        return pd.DataFrame(columns=cols)

    sources = {r.dq_run_id: r.source for r in audit_tbl.dropna(subset=["dq_run_id"]).itertuples()}
    d = dq.copy()
    d["checks"] = d["passed"] + d["failed"]
    g = d.groupby("run_id").agg(checks=("checks", "sum"), failed=("failed", "sum"),
                                run_time=("run_time", "max")).reset_index()
    g["source"] = g["run_id"].map(sources).fillna("(validation only, not loaded)")
    g["run"] = g["run_id"]
    g["pass_rate_pct"] = ((g["checks"] - g["failed"]) / g["checks"] * 100).round(1)
    return g.sort_values("run_time", ascending=False)[cols].reset_index(drop=True)

def load_quality(audit_tbl: pd.DataFrame) -> pd.DataFrame:
    """Rows accepted vs rejected for each loaded report."""
    cols = ["source", "college", "loaded", "rejected", "total", "accepted_pct"]
    d = audit_tbl.dropna(subset=["loaded"]).copy()
    d["rejected"] = d["rejected"].fillna(0)
    d["total"] = d["loaded"] + d["rejected"]
    d = d[d["total"] > 0]
    d["accepted_pct"] = (d["loaded"] / d["total"] * 100).round(1)
    return d[cols].sort_values("accepted_pct").reset_index(drop=True)