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


