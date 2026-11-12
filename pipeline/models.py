from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import (CheckConstraint, DateTime, Float, ForeignKey, Integer,
                        String, Text, UniqueConstraint)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

from datetime import datetime, timezone
from sqlalchemy import (Boolean, CheckConstraint, DateTime, Float, ForeignKey, Integer,
                        String, Text, UniqueConstraint)

def _now() -> datetime:
    return datetime.now(timezone.utc)

class Base(DeclarativeBase):
    pass


class College(Base):
    __tablename__ = "colleges"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(200), unique=True)
    city: Mapped[Optional[str]] = mapped_column(String(100))
    state: Mapped[Optional[str]] = mapped_column(String(100))


class Source(Base):
    """Where a number came from, plus its review status."""
    __tablename__ = "sources"
    __table_args__ = (
        CheckConstraint("source_type IN ('official', 'aggregator', 'survey')",
                        name="ck_source_type"),
        CheckConstraint("status IN ('pending', 'approved', 'rejected')",
                        name="ck_source_status"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    college_id: Mapped[int] = mapped_column(ForeignKey("colleges.id"))
    name: Mapped[str] = mapped_column(String(200))
    source_type: Mapped[str] = mapped_column(String(20))
    url: Mapped[Optional[str]] = mapped_column(Text)
    year_claimed: Mapped[Optional[str]] = mapped_column(String(10))   # e.g. "2025-26"
    date_checked: Mapped[Optional[datetime]] = mapped_column(DateTime)

    status: Mapped[str] = mapped_column(String(20), default="approved")
    uploaded_by: Mapped[Optional[str]] = mapped_column(String(100))
    reviewed_by: Mapped[Optional[str]] = mapped_column(String(100))
    reviewed_at: Mapped[Optional[datetime]] = mapped_column(DateTime)
    review_note: Mapped[Optional[str]] = mapped_column(Text)

    college: Mapped["College"] = relationship()


class Branch(Base):
    """Standard branch names, e.g. 'Computer Engineering'."""
    __tablename__ = "branches"

    id: Mapped[int] = mapped_column(primary_key=True)
    standard_name: Mapped[str] = mapped_column(String(100), unique=True)


class BranchAlias(Base):
    """Messy names that map to a standard branch, e.g. 'Comp Engg' -> Computer Engineering."""
    __tablename__ = "branch_aliases"

    id: Mapped[int] = mapped_column(primary_key=True)
    alias: Mapped[str] = mapped_column(String(100), unique=True)
    branch_id: Mapped[int] = mapped_column(ForeignKey("branches.id"))

    branch: Mapped["Branch"] = relationship()


class PlacementMetric(Base):
    """One number: college + branch + year + metric = value, from one source."""
    __tablename__ = "placement_metrics"
    __table_args__ = (
        UniqueConstraint("source_id", "branch_id", "academic_year", "metric",
                         name="uq_metric_per_source"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    source_id: Mapped[int] = mapped_column(ForeignKey("sources.id"))
    college_id: Mapped[int] = mapped_column(ForeignKey("colleges.id"))
    branch_id: Mapped[Optional[int]] = mapped_column(ForeignKey("branches.id"))  # NULL = whole college
    academic_year: Mapped[str] = mapped_column(String(10))    # "2025-26"
    metric: Mapped[str] = mapped_column(String(50))           # "avg_ctc_lpa"
    value: Mapped[float] = mapped_column(Float)
    unit: Mapped[Optional[str]] = mapped_column(String(20))   # "LPA", "count", "percent"

    source: Mapped["Source"] = relationship()
    college: Mapped["College"] = relationship()
    branch: Mapped[Optional["Branch"]] = relationship()

class QuarantinedRow(Base):
    """A row that was NOT loaded, with the reason, so reviewers can see what was rejected."""
    __tablename__ = "quarantined_rows"

    id: Mapped[int] = mapped_column(primary_key=True)
    source_id: Mapped[int] = mapped_column(ForeignKey("sources.id"))
    source_line: Mapped[Optional[int]] = mapped_column(Integer)   # line in the uploaded file
    branch: Mapped[Optional[str]] = mapped_column(String(100))
    academic_year: Mapped[Optional[str]] = mapped_column(String(10))
    metric: Mapped[Optional[str]] = mapped_column(String(50))
    value: Mapped[Optional[float]] = mapped_column(Float)
    reason: Mapped[str] = mapped_column(Text)


class DQResult(Base):
    """Result of one validation rule in one pipeline run."""
    __tablename__ = "dq_results"

    id: Mapped[int] = mapped_column(primary_key=True)
    run_id: Mapped[str] = mapped_column(String(50))
    rule_name: Mapped[str] = mapped_column(String(100))
    passed: Mapped[int] = mapped_column(Integer, default=0)
    failed: Mapped[int] = mapped_column(Integer, default=0)
    run_time: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class AuditLog(Base):
    """Who did what, when, and what changed."""
    __tablename__ = "audit_log"

    id: Mapped[int] = mapped_column(primary_key=True)
    user: Mapped[str] = mapped_column(String(100))
    action: Mapped[str] = mapped_column(String(50))           # "upload", "approve", "edit"
    table_name: Mapped[Optional[str]] = mapped_column(String(50))
    old_value: Mapped[Optional[str]] = mapped_column(Text)
    new_value: Mapped[Optional[str]] = mapped_column(Text)
    timestamp: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class User(Base):
    __tablename__ = "users"
    __table_args__ = (
        CheckConstraint("role IN ('viewer', 'analyst', 'admin')", name="ck_user_role"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    username: Mapped[str] = mapped_column(String(50), unique=True)
    password_hash: Mapped[str] = mapped_column(String(255))     # never the password itself
    role: Mapped[str] = mapped_column(String(20))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=lambda: datetime.now(timezone.utc))