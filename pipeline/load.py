import json

import pandas as pd
from sqlalchemy import select
from sqlalchemy.orm import Session

from pipeline.models import AuditLog, Branch, College, PlacementMetric, Source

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