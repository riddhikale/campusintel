import hashlib
import hmac
import json
import os
import re

from sqlalchemy import select
from sqlalchemy.orm import Session

from pipeline.models import AuditLog, User

ROLES = ("viewer", "analyst", "admin")
PERMISSIONS = {
    "viewer": {"view"},
    "analyst": {"view", "upload"},
    "admin": {"view", "upload", "approve", "manage_users"},
}
MIN_PASSWORD_LENGTH = 10
USERNAME_RE = re.compile(r"^[a-z0-9_.]{3,30}$")

# scrypt cost settings: deliberately slow and memory-hungry, so guessing is expensive
_N, _R, _P = 2**14, 8, 1


def hash_password(password: str) -> str:
    """Salted scrypt hash, stored as 'scrypt$n$r$p$salt$hash'."""
    salt = os.urandom(16)                      # random per user, so equal passwords differ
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


