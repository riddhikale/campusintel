import pandas as pd
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

from pipeline.models import Base, DQResult
from pipeline.validate import (check_avg_not_above_highest,
                               check_no_conflicting_duplicates,
                               check_no_exact_duplicates, check_non_negative,
                               check_required_values, run_all, save_results)


def make(rows):
    return pd.DataFrame(rows, columns=["branch", "academic_year", "metric",
                                       "value", "source_line"])


