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


