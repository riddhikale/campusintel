import io

import pandas as pd
import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

from pipeline.models import AuditLog, Base, QuarantinedRow, Source
from pipeline.reconcile import load_metrics
from pipeline.workflow import (MAX_UPLOAD_BYTES, approve_report, pending_overview,
                               read_upload, reject_report, submit_report)

RAW = pd.DataFrame({
    "Branch": ["Comp Engg", "Information Technology"],
    "Year": ["2024-25", "2024-25"],
    "Students Placed": [120, 95],
    "Avg CTC (LPA)": [8.4, 7.9],
    "Highest CTC (LPA)": [32, 28],
})


@pytest.fixture
def session():
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    with Session(engine) as s:
        yield s


