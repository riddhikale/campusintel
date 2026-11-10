import json

import pandas as pd
from sqlalchemy import select
from sqlalchemy.orm import Session

from pipeline.models import (AuditLog, Branch, College, PlacementMetric, QuarantinedRow,
                             Source)

KEY = ["branch", "academic_year", "metric"]


def split_rows(df: pd.DataFrame):
    """Split long-format rows into (clean, rejected). Rejected rows carry a reject_reason."""
    df = df.copy()
    df["reject_reason"] = pd.Series([None] * len(df), index=df.index, dtype="object")

    def free():                     
        return df["reject_reason"].isna()

    df.loc[df["value"].isna(), "reject_reason"] = "missing_value"
    df.loc[free() & (df["value"] < 0), "reject_reason"] = "negative_value"

   
    ok = df[free()]
    distinct = ok.groupby(KEY)["value"].transform("nunique")
    df.loc[distinct[distinct > 1].index, "reject_reason"] = "conflicting_duplicate"

   
    ok = df[free()]
    repeats = ok.duplicated(subset=KEY, keep="first")
    df.loc[repeats[repeats].index, "reject_reason"] = "exact_duplicate"

    
    ok = df[free()]
    wide = ok.pivot(index=["branch", "academic_year"], columns="metric", values="value")
    if {"avg_ctc_lpa", "highest_ctc_lpa"} <= set(wide.columns):
        bad = wide[wide["avg_ctc_lpa"] > wide["highest_ctc_lpa"]].index
        keys = pd.MultiIndex.from_frame(df[["branch", "academic_year"]])
        mask = free() & keys.isin(bad) & df["metric"].isin(["avg_ctc_lpa", "highest_ctc_lpa"])
        df.loc[mask, "reject_reason"] = "avg_above_highest"

    return df[free()].drop(columns="reject_reason"), df[~free()]


def get_or_create_college(session: Session, name: str) -> College:
    college = session.scalar(select(College).where(College.name == name))
    if college is None:
        college = College(name=name)
        session.add(college)
        session.flush()
    return college


def source_taken(session: Session, college_name: str, source_name: str) -> bool:
    """True if this report is already pending or approved. A rejected one can be re-uploaded."""
    college = session.scalar(select(College).where(College.name == college_name))
    if college is None:
        return False
    found = session.scalar(select(Source).where(
        Source.college_id == college.id, Source.name == source_name,
        Source.status.in_(("pending", "approved"))))
    return found is not None


def load_report(session: Session, long_df: pd.DataFrame, *, college_name: str,
                source_name: str, source_type: str, user: str,
                url: str = None, year_claimed: str = None, dq_run_id: str = None,
                status: str = "approved", uploaded_by: str = None,
                issues: list = None) -> dict:
    """Save one normalized report. Returns a reconciliation summary.

    status='approved' is for trusted system loads (demo scripts).
    status='pending' is for uploads that need a second person's approval.
    """
    if status not in ("approved", "pending"):
        raise ValueError("A new report can only start as 'approved' or 'pending'")
    if long_df.empty:
        raise ValueError("There are no rows to load")
    if source_taken(session, college_name, source_name):
        raise ValueError(f"Source {source_name!r} is already loaded for {college_name!r}")

    branch_ids = {b.standard_name: b.id for b in session.scalars(select(Branch))}
    missing = set(long_df["branch"]) - set(branch_ids)
    if missing:
        raise ValueError(f"Branches not in the database (run the seed first): {sorted(missing)}")

    college = get_or_create_college(session, college_name)
    clean, rejected = split_rows(long_df)

    source = Source(college_id=college.id, name=source_name, source_type=source_type,
                    url=url, year_claimed=year_claimed, status=status,
                    uploaded_by=uploaded_by or user)
    session.add(source)
    session.flush()

    for row in clean.itertuples():
        session.add(PlacementMetric(
            source_id=source.id, college_id=college.id,
            branch_id=branch_ids[row.branch], academic_year=row.academic_year,
            metric=row.metric, value=float(row.value), unit=row.unit))

    
    for row in rejected.itertuples():
        session.add(QuarantinedRow(
            source_id=source.id, source_line=int(row.source_line), branch=row.branch,
            academic_year=row.academic_year, metric=row.metric,
            value=None if pd.isna(row.value) else float(row.value),
            reason=row.reject_reason))
    for item in issues or []:
        session.add(QuarantinedRow(source_id=source.id, source_line=int(item["line"]),
                                   reason=item["problem"]))

    summary = {
        "total": len(long_df),
        "loaded": len(clean),
        "rejected": rejected["reject_reason"].value_counts().to_dict(),
        "unreadable_rows": len(issues or []),
    }
    assert summary["loaded"] + sum(summary["rejected"].values()) == summary["total"]

    session.add(AuditLog(
        user=user, action="upload" if status == "approved" else "submit",
        table_name="placement_metrics",
        new_value=json.dumps({"source": source_name, "college": college_name,
                              "status": status, "uploaded_by": uploaded_by or user,
                              "dq_run_id": dq_run_id, **summary})))
    session.commit()

    summary["source_id"] = source.id
    summary["rejected_rows"] = rejected
    return summary