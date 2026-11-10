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


def submit(session, name="r.csv", user="maya", role="analyst", raw=None):
    data = RAW.copy() if raw is None else raw
    return submit_report(session, data, username=user, role=role, college_name="Test College",
                         source_name=name, source_type="official")


def test_submission_is_pending_and_invisible_until_approved(session):
    summary = submit(session)
    src = session.get(Source, summary["source_id"])
    assert src.status == "pending" and src.uploaded_by == "maya"
    assert summary["loaded"] == 6
    assert load_metrics(session).empty                 # the dashboard query sees nothing
    assert len(pending_overview(session)) == 1
    log = session.scalars(select(AuditLog).where(AuditLog.action == "submit")).one()
    assert log.user == "maya"


def test_viewer_cannot_submit(session):
    with pytest.raises(PermissionError):
        submit(session, role="viewer")


def test_maker_cannot_approve_own_report_and_analyst_cannot_approve(session):
    sid = submit(session, user="boss", role="admin")["source_id"]
    with pytest.raises(PermissionError, match="you uploaded"):
        approve_report(session, sid, reviewer="boss", role="admin")
    with pytest.raises(PermissionError):
        approve_report(session, sid, reviewer="maya", role="analyst")
    assert session.get(Source, sid).status == "pending"


def test_second_person_approves_and_data_goes_live(session):
    sid = submit(session)["source_id"]
    approve_report(session, sid, reviewer="admin2", role="admin", note="Checked against PDF")
    src = session.get(Source, sid)
    assert src.status == "approved" and src.reviewed_by == "admin2"
    assert len(load_metrics(session)) == 6
    entry = session.scalars(select(AuditLog).where(AuditLog.action == "approve")).one()
    assert entry.user == "admin2"
    with pytest.raises(ValueError, match="already approved"):
        approve_report(session, sid, reviewer="admin3", role="admin")


def test_reject_needs_reason_hides_data_and_allows_resubmission(session):
    sid = submit(session)["source_id"]
    with pytest.raises(ValueError, match="reason"):
        reject_report(session, sid, reviewer="admin2", role="admin", note="  ")
    reject_report(session, sid, reviewer="admin2", role="admin", note="Wrong year")
    assert session.get(Source, sid).status == "rejected"
    assert load_metrics(session).empty
    again = submit(session)                         
    assert again["source_id"] != sid


def test_same_report_cannot_be_submitted_twice(session):
    submit(session)
    with pytest.raises(ValueError, match="already loaded"):
        submit(session)


def test_bad_rows_are_stored_in_quarantine(session):
    raw = pd.DataFrame({
        "Branch": ["Comp Engg", "Basket Weaving", "Information Technology"],
        "Year": ["2024-25", "2024-25", "2024-25"],
        "Students Placed": [120, 10, 95],
        "Avg CTC (LPA)": ["8.4", "5", "lots"],
        "Highest CTC (LPA)": [32, 9, 28],
    })
    summary = submit(session, raw=raw)
    assert summary["loaded"] == 5
    reasons = [q.reason for q in session.scalars(select(QuarantinedRow))]
    assert len(reasons) == 2
    assert any("Unknown branch" in r for r in reasons)
    assert any("Not a number" in r for r in reasons)


def test_read_upload_accepts_csv_and_xlsx_and_rejects_others():
    assert len(read_upload("a.CSV", RAW.to_csv(index=False).encode())) == 2
    buf = io.BytesIO()
    RAW.to_excel(buf, index=False)
    assert len(read_upload("a.xlsx", buf.getvalue())) == 2
    with pytest.raises(ValueError, match="Only .csv"):
        read_upload("a.pdf", b"x")
    with pytest.raises(ValueError, match="larger"):
        read_upload("a.csv", b"x" * (MAX_UPLOAD_BYTES + 1))
    with pytest.raises(ValueError):
        read_upload("a.csv", b"")


def test_report_without_known_columns_is_refused(session):
    with pytest.raises(ValueError):
        submit(session, raw=pd.DataFrame({"Foo": [1], "Bar": [2]}))


def test_report_with_no_usable_rows_is_refused(session):
    raw = pd.DataFrame({"Branch": ["Basket Weaving"], "Year": ["2024-25"],
                        "Students Placed": [5]})
    with pytest.raises(ValueError, match="No usable rows"):
        submit(session, raw=raw)