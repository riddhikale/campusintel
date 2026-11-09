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


