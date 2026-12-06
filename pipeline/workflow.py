"""Upload and review workflow: maker-checker for placement reports."""
import io
import json
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
from sqlalchemy import text
from sqlalchemy.orm import Session

from pipeline.auth import can
from pipeline.load import load_report, source_taken, split_rows
from pipeline.models import AuditLog, Source
from pipeline.normalize import ALIAS_PATH, load_alias_map, normalize_table
from pipeline.reconcile import load_metrics_for_review, reconcile
from pipeline.seed import seed_branches
from pipeline.validate import run_all, save_results, scorecard

MAX_UPLOAD_BYTES = 2 * 1024 * 1024
MAX_UPLOAD_ROWS = 5000
SOURCE_TYPES = ("official", "aggregator", "survey")



def read_upload(file_name: str, data: bytes) -> pd.DataFrame:
    """Read an uploaded CSV/XLSX safely. Raises ValueError with a friendly message."""
    if len(data) > MAX_UPLOAD_BYTES:
        raise ValueError(f"File is larger than {MAX_UPLOAD_BYTES // (1024 * 1024)} MB")
    suffix = Path(file_name).suffix.lower()
    if suffix not in (".csv", ".xlsx"):
        raise ValueError("Only .csv and .xlsx files are accepted")
    try:
        if suffix == ".csv":
            df = pd.read_csv(io.BytesIO(data))
        else:
            df = pd.read_excel(io.BytesIO(data))
    except Exception as err:
        raise ValueError(f"Could not read the file: {err}") from err

    if df.empty:
        raise ValueError("The file has no data rows")
    if len(df) > MAX_UPLOAD_ROWS:
        raise ValueError(f"Too many rows (limit {MAX_UPLOAD_ROWS})")
    return df


def _normalize_or_fail(df_raw: pd.DataFrame):
    long_df, issues = normalize_table(df_raw, load_alias_map())
    if long_df.empty:
        hint = f" First problem: {issues[0]['problem']}" if issues else ""
        raise ValueError("No usable rows found in this file." + hint)
    return long_df, issues


def preview_upload(df_raw: pd.DataFrame) -> dict:
    """Everything the uploader should see before submitting. Writes nothing."""
    long_df, issues = _normalize_or_fail(df_raw)
    clean, rejected = split_rows(long_df)
    return {"long_df": long_df, "issues": issues, "clean": clean, "rejected": rejected,
            "scorecard": scorecard(run_all(long_df))}



def submit_report(session: Session, df_raw: pd.DataFrame, *, username: str, role: str,
                  college_name: str, source_name: str, source_type: str,
                  url: str = None, year_claimed: str = None) -> dict:
    """Load a report as PENDING. It stays invisible until a different admin approves it."""
    if not can(role, "upload"):
        raise PermissionError("Your role cannot upload reports")
    college_name, source_name = college_name.strip(), source_name.strip()
    if not college_name or not source_name:
        raise ValueError("College name and report name are required")
    if source_type not in SOURCE_TYPES:
        raise ValueError(f"Source type must be one of {SOURCE_TYPES}")
    if source_taken(session, college_name, source_name):
        raise ValueError(f"Source {source_name!r} is already loaded for {college_name!r}")

    long_df, issues = _normalize_or_fail(df_raw)
    seed_branches(session, ALIAS_PATH)
    run_id = save_results(session, run_all(long_df))

    return load_report(session, long_df, college_name=college_name, source_name=source_name,
                       source_type=source_type, user=username, url=url,
                       year_claimed=year_claimed, dq_run_id=run_id, status="pending",
                       uploaded_by=username, issues=issues)



def _review(session: Session, source_id: int, reviewer: str, role: str,
            new_status: str, note: str = None) -> Source:
    if not can(role, "approve"):
        raise PermissionError("Your role cannot approve or reject reports")
    source = session.get(Source, source_id)
    if source is None:
        raise ValueError("Report not found")
    if source.status != "pending":
        raise ValueError(f"Report is already {source.status}")
    if source.uploaded_by and source.uploaded_by == reviewer:
        raise PermissionError("Maker-checker rule: you cannot review a report you uploaded")
    if new_status == "rejected" and not (note or "").strip():
        raise ValueError("A reason is required to reject a report")

    source.status = new_status
    source.reviewed_by = reviewer
    source.reviewed_at = datetime.now(timezone.utc)
    source.review_note = (note or "").strip() or None
    session.add(AuditLog(
        user=reviewer, action="approve" if new_status == "approved" else "reject",
        table_name="sources", old_value="pending",
        new_value=json.dumps({"source": source.name, "college": source.college.name,
                              "uploaded_by": source.uploaded_by, "note": source.review_note})))
    session.commit()
    return source


def approve_report(session: Session, source_id: int, *, reviewer: str, role: str,
                   note: str = None) -> Source:
    return _review(session, source_id, reviewer, role, "approved", note)


def reject_report(session: Session, source_id: int, *, reviewer: str, role: str,
                  note: str) -> Source:
    return _review(session, source_id, reviewer, role, "rejected", note)



def pending_overview(session: Session) -> pd.DataFrame:
    return pd.read_sql(text("""
        SELECT s.id AS source_id, c.name AS college, s.name AS source, s.source_type,
               s.uploaded_by,
               (SELECT COUNT(*) FROM placement_metrics m WHERE m.source_id = s.id) AS rows_loaded,
               (SELECT COUNT(*) FROM quarantined_rows q WHERE q.source_id = s.id) AS rows_quarantined
        FROM sources s JOIN colleges c ON c.id = s.college_id
        WHERE s.status = 'pending' ORDER BY s.id"""), session.connection())


def report_details(session: Session, source_id: int):
    """(loaded metrics, quarantined rows) for one report."""
    metrics = pd.read_sql(text("""
        SELECT COALESCE(b.standard_name, '(whole college)') AS branch, m.academic_year,
               m.metric, m.value, m.unit
        FROM placement_metrics m LEFT JOIN branches b ON b.id = m.branch_id
        WHERE m.source_id = :sid ORDER BY branch, m.academic_year, m.metric"""),
        session.connection(), params={"sid": source_id})
    quarantine = pd.read_sql(text("""
        SELECT source_line, branch, academic_year, metric, value, reason
        FROM quarantined_rows WHERE source_id = :sid ORDER BY source_line"""),
        session.connection(), params={"sid": source_id})
    return metrics, quarantine


def review_conflicts(session: Session, source_id: int) -> pd.DataFrame:
    """How would this pending report compare with data that is already approved?"""
    source = session.get(Source, source_id)
    result = reconcile(load_metrics_for_review(session, source_id))
    if result.empty:
        return result
    mine = (result["trusted_source"] == source.name) | (result["other_source"] == source.name)
    return result[mine].reset_index(drop=True)


def preview_long(long_df: pd.DataFrame) -> dict:
    """Preview for already-long rows (extracted from a PDF or text). Writes nothing."""
    if long_df.empty:
        raise ValueError("No usable rows found.")
    clean, rejected = split_rows(long_df)
    return {"clean": clean, "rejected": rejected, "scorecard": scorecard(run_all(long_df))}


def submit_long_report(session: Session, long_df: pd.DataFrame, issues: list, *,
                       username: str, role: str, college_name: str, source_name: str,
                       source_type: str, url: str = None, method: str = "extracted") -> dict:
    """Same as submit_report, but for rows that are already in long format."""
    if not can(role, "upload"):
        raise PermissionError("Your role cannot upload reports")
    college_name, source_name = college_name.strip(), source_name.strip()
    if not college_name or not source_name:
        raise ValueError("College name and report name are required")
    if source_type not in SOURCE_TYPES:
        raise ValueError(f"Source type must be one of {SOURCE_TYPES}")
    if source_taken(session, college_name, source_name):
        raise ValueError(f"Source {source_name!r} is already loaded for {college_name!r}")
    if long_df.empty:
        raise ValueError("No usable rows to submit.")

    seed_branches(session, ALIAS_PATH)
    run_id = save_results(session, run_all(long_df))
    summary = load_report(session, long_df, college_name=college_name, source_name=source_name,
                          source_type=source_type, user=username, url=url, dq_run_id=run_id,
                          status="pending", uploaded_by=username, issues=issues)
    session.add(AuditLog(user=username, action="extract", table_name="sources",
                         new_value=json.dumps({"source": source_name, "college": college_name,
                                               "method": method, "rows": len(long_df)})))
    session.commit()
    return summary