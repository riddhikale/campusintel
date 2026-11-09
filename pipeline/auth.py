import hashlib
import hmac
import json
import os
import re
from datetime import datetime, timedelta, timezone

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from pipeline.models import AuditLog, User

ROLES = ("viewer", "analyst", "admin")
PERMISSIONS = {
    "viewer": {"view"},
    "analyst": {"view", "view_audit", "upload"},
    "admin": {"view", "view_audit", "upload", "approve", "manage_users"},
}
MIN_PASSWORD_LENGTH = 10
USERNAME_RE = re.compile(r"^[a-z0-9_.]{3,30}$")
MAX_FAILED_LOGINS = 5
LOCKOUT_MINUTES = 5


_N, _R, _P = 2**14, 8, 1



def hash_password(password: str) -> str:
    """Salted scrypt hash, stored as 'scrypt$n$r$p$salt$hash'."""
    salt = os.urandom(16)                      
    digest = hashlib.scrypt(password.encode(), salt=salt, n=_N, r=_R, p=_P)
    return f"scrypt${_N}${_R}${_P}${salt.hex()}${digest.hex()}"


def verify_password(password: str, stored: str) -> bool:
    try:
        scheme, n, r, p, salt_hex, digest_hex = stored.split("$")
        if scheme != "scrypt":
            return False
        expected = bytes.fromhex(digest_hex)
        actual = hashlib.scrypt(password.encode(), salt=bytes.fromhex(salt_hex),
                                n=int(n), r=int(r), p=int(p), dklen=len(expected))
    except (ValueError, AttributeError):
        return False                           # malformed hash: treat as a failed login
    return hmac.compare_digest(actual, expected)   # constant-time comparison


_DUMMY_HASH = hash_password("dummy-password-for-timing")


def validate_password(password: str) -> None:
    if len(password) < MIN_PASSWORD_LENGTH:
        raise ValueError(f"Password must be at least {MIN_PASSWORD_LENGTH} characters")
    if not (re.search(r"[A-Za-z]", password) and re.search(r"\d", password)):
        raise ValueError("Password must contain both letters and digits")


def create_user(session: Session, username: str, password: str, role: str,
                actor: str = "system") -> User:
    username = username.strip().lower()
    if not USERNAME_RE.match(username):
        raise ValueError("Username must be 3-30 characters: letters, digits, '_' or '.'")
    if role not in ROLES:
        raise ValueError(f"Role must be one of {ROLES}")
    validate_password(password)
    if session.scalar(select(User).where(User.username == username)):
        raise ValueError("Username already exists")

    user = User(username=username, password_hash=hash_password(password), role=role)
    session.add(user)
    session.add(AuditLog(user=actor, action="create_user", table_name="users",
                         new_value=json.dumps({"username": username, "role": role})))
    session.commit()
    return user



def is_locked_out(session: Session, username: str) -> bool:
    """True if this username has too many recent failed logins."""
    name = (username or "").strip().lower()[:100] or "(blank)"
    since = datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(minutes=LOCKOUT_MINUTES)
    failures = session.scalar(
        select(func.count()).select_from(AuditLog).where(
            AuditLog.action == "login_failed", AuditLog.user == name,
            AuditLog.timestamp >= since))
    return failures >= MAX_FAILED_LOGINS


def authenticate(session: Session, username: str, password: str):
    """Return the User on success, otherwise None. Every attempt is audited."""
    username = (username or "").strip().lower()
    name = username[:100] or "(blank)"

    if is_locked_out(session, username):

        session.add(AuditLog(user=name, table_name="users", action="login_blocked"))
        session.commit()
        return None

    user = session.scalar(select(User).where(User.username == username))


    stored = user.password_hash if user else _DUMMY_HASH
    password_ok = verify_password(password or "", stored)

    success = bool(user and user.is_active and password_ok)
    session.add(AuditLog(user=name, table_name="users",
                         action="login_success" if success else "login_failed"))
    session.commit()
    return user if success else None


def log_logout(session: Session, username: str) -> None:
    session.add(AuditLog(user=(username or "")[:100], table_name="users", action="logout"))
    session.commit()


def can(role: str, action: str) -> bool:
    return action in PERMISSIONS.get(role, set())