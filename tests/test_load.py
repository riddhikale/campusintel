import pandas as pd
import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

from pipeline.load import load_report, split_rows
from pipeline.models import AuditLog, Base, PlacementMetric
from pipeline.normalize import ROOT
from pipeline.seed import seed_branches

COLS = ["branch", "academic_year", "metric", "value", "unit", "source_line"]


def make_df():
    rows = [
        ("Information Technology", "2024-25", "students_placed", 88.0, "count", 3),
        ("Information Technology", "2024-25", "students_placed", 88.0, "count", 4),   
        ("Computer Engineering", "2024-25", "students_placed", 100.0, "count", 5),
        ("Computer Engineering", "2024-25", "students_placed", 120.0, "count", 6),    
        ("Civil Engineering", "2024-25", "avg_ctc_lpa", 4.8, "LPA", 7),
        ("Civil Engineering", "2024-25", "highest_ctc_lpa", 3.5, "LPA", 7),           
        ("Electronics and Telecommunication", "2024-25", "avg_ctc_lpa", None, "LPA", 8),  
        ("Mechanical Engineering", "2024-25", "avg_ctc_lpa", 5.0, "LPA", 9),
    ]
    return pd.DataFrame(rows, columns=COLS)


@pytest.fixture
def session():
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    with Session(engine) as s:
        seed_branches(s, ROOT / "config" / "branch_aliases.yaml")
        yield s