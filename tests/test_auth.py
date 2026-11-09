import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

from pipeline.auth import (authenticate, can, create_user, hash_password,
                           validate_password, verify_password)
from pipeline.models import AuditLog, Base, User

GOOD = "correct-horse-battery9"


