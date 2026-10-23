import uuid

import pandas as pd
from sqlalchemy.orm import Session

from pipeline.models import DQResult

KEY = ["branch", "academic_year", "metric"]
SHOW = KEY + ["value", "source_line"]


def _result(rule: str, checked: int, bad: list) -> dict:
    failed = len(bad)
    return {"rule": rule, "checked": checked, "passed": checked - failed,
            "failed": failed, "details": bad}


def check_required_values(df: pd.DataFrame) -> dict:
    """Every metric must have a value."""
    bad = df[df["value"].isna()][SHOW].to_dict("records")
    return _result("required_values_present", len(df), bad)


def check_non_negative(df: pd.DataFrame) -> dict:
    """Counts and packages can never be negative."""
    d = df.dropna(subset=["value"])
    bad = d[d["value"] < 0][SHOW].to_dict("records")
    return _result("values_non_negative", len(d), bad)


def check_no_exact_duplicates(df: pd.DataFrame) -> dict:
    """Same branch + year + metric + value appearing twice: a harmless repeat."""
    d = df.dropna(subset=["value"])
    dup = d.duplicated(subset=KEY + ["value"], keep="first")
    return _result("no_exact_duplicates", len(d), d[dup][SHOW].to_dict("records"))


def check_no_conflicting_duplicates(df: pd.DataFrame) -> dict:
    """Same branch + year + metric but different values: needs a human decision."""
    d = df.dropna(subset=["value"])
    g = (d.groupby(KEY)
          .agg(values=("value", lambda s: sorted(set(s))),
               lines=("source_line", list))
          .reset_index())
    bad = g[g["values"].apply(len) > 1].to_dict("records")
    return _result("no_conflicting_duplicates", len(g), bad)


def check_avg_not_above_highest(df: pd.DataFrame) -> dict:
    """The average package can never exceed the highest package."""
    d = df.dropna(subset=["value"]).drop_duplicates(KEY)   # keeps the first of any duplicates
    wide = d.pivot(index=["branch", "academic_year"], columns="metric", values="value")
    needed = {"avg_ctc_lpa", "highest_ctc_lpa"}
    if not needed <= set(wide.columns):
        return _result("avg_not_above_highest", 0, [])
    both = wide.dropna(subset=list(needed)).reset_index()
    bad = both[both["avg_ctc_lpa"] > both["highest_ctc_lpa"]]
    bad = bad[["branch", "academic_year", "avg_ctc_lpa", "highest_ctc_lpa"]]
    return _result("avg_not_above_highest", len(both), bad.to_dict("records"))


RULES = [
    check_required_values,
    check_non_negative,
    check_no_exact_duplicates,
    check_no_conflicting_duplicates,
    check_avg_not_above_highest,
]


def run_all(df: pd.DataFrame) -> list:
    if df.empty:
        return []
    return [rule(df) for rule in RULES]


def scorecard(results: list) -> pd.DataFrame:
    return pd.DataFrame([{k: r[k] for k in ("rule", "checked", "passed", "failed")}
                         for r in results])


def save_results(session: Session, results: list, run_id: str = None) -> str:
    """Store one row per rule in dq_results, all sharing a run_id."""
    run_id = run_id or uuid.uuid4().hex[:8]
    for r in results:
        session.add(DQResult(run_id=run_id, rule_name=r["rule"],
                             passed=r["passed"], failed=r["failed"]))
    session.commit()
    return run_id