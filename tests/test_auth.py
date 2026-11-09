import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

from pipeline.auth import (authenticate, can, create_user, hash_password,
                           validate_password, verify_password)
from pipeline.models import AuditLog, Base, User

GOOD = "correct-horse-battery9"


@pytest.fixture
def session():
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    with Session(engine) as s:
        yield s


def test_hash_is_salted_and_verifies():
    h1, h2 = hash_password(GOOD), hash_password(GOOD)
    assert h1 != h2                                  # different salts
    assert verify_password(GOOD, h1) and verify_password(GOOD, h2)
    assert GOOD not in h1


def test_verify_rejects_wrong_and_malformed():
    h = hash_password(GOOD)
    assert not verify_password("wrong-password1", h)
    assert not verify_password(GOOD, "not-a-hash")
    assert not verify_password(GOOD, "")
    assert not verify_password(GOOD, None)


def test_password_policy():
    validate_password(GOOD)
    for bad in ["short1", "onlyletterslongenough", "12345678901234"]:
        with pytest.raises(ValueError):
            validate_password(bad)


def test_create_user_stores_hash_not_password(session):
    user = create_user(session, "  Priya.S ", GOOD, "analyst", actor="admin1")
    row = session.scalars(select(User)).one()
    assert row.username == "priya.s" and row.role == "analyst" and row.is_active
    assert GOOD not in row.password_hash
    log = session.scalars(select(AuditLog).where(AuditLog.action == "create_user")).one()
    assert log.user == "admin1" and GOOD not in (log.new_value or "")


def test_duplicate_username_refused(session):
    create_user(session, "asha", GOOD, "viewer")
    with pytest.raises(ValueError, match="already exists"):
        create_user(session, "ASHA", GOOD, "viewer")


def test_invalid_role_and_username_refused(session):
    with pytest.raises(ValueError):
        create_user(session, "asha", GOOD, "superuser")
    with pytest.raises(ValueError):
        create_user(session, "a b", GOOD, "viewer")


def test_authenticate_success_and_audit(session):
    create_user(session, "asha", GOOD, "viewer")
    user = authenticate(session, "Asha", GOOD)
    assert user is not None and user.role == "viewer"
    actions = [a.action for a in session.scalars(select(AuditLog))]
    assert "login_success" in actions


def test_authenticate_failures_are_logged_and_generic(session):
    create_user(session, "asha", GOOD, "viewer")
    assert authenticate(session, "asha", "wrong-password1") is None     # wrong password
    assert authenticate(session, "nobody", GOOD) is None                # unknown user
    assert authenticate(session, "", "") is None                        # blank
    failed = session.scalars(select(AuditLog).where(AuditLog.action == "login_failed")).all()
    assert len(failed) == 3
    assert all(GOOD not in (a.new_value or "") for a in failed)


def test_inactive_user_cannot_log_in(session):
    user = create_user(session, "asha", GOOD, "viewer")
    user.is_active = False
    session.commit()
    assert authenticate(session, "asha", GOOD) is None


def test_permissions():
    assert can("viewer", "view") and not can("viewer", "upload")
    assert can("analyst", "upload") and not can("analyst", "approve")
    assert can("admin", "approve") and can("admin", "manage_users")
    assert not can("unknown-role", "view")