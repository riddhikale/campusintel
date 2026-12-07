import os

from sqlalchemy import func, select

from pipeline.auth import create_user
from pipeline.db import SessionLocal, engine
from pipeline.models import Base, College
from pipeline.normalize import ROOT, load_alias_map
from pipeline.seed import seed_branches
from pipeline.setup_db import load_samples

DEMO_USERS = [  # (username, role, secret name holding the password)
    ("demo_admin", "admin", "DEMO_ADMIN_PASSWORD"),
    ("demo_analyst", "analyst", "DEMO_ANALYST_PASSWORD"),
    ("demo_viewer", "viewer", "DEMO_VIEWER_PASSWORD"),
]


def _secret(name: str):
    """Read from environment variables first, then from Streamlit secrets."""
    value = os.environ.get(name)
    if value:
        return value
    try:
        import streamlit as st
        return st.secrets.get(name)
    except Exception:
        return None


def ensure_database() -> None:
    Base.metadata.create_all(engine)
    with SessionLocal() as session:
        if not session.scalar(select(func.count()).select_from(College)):
            seed_branches(session, ROOT / "config" / "branch_aliases.yaml")
            load_samples(session, load_alias_map())

        for username, role, secret_name in DEMO_USERS:
            password = _secret(secret_name)
            if not password:
                print(f"{username}: secret {secret_name} not found, user not created")
                continue
            try:
                create_user(session, username, password, role, actor="bootstrap")
                print(f"{username}: created")
            except ValueError as err:
                print(f"{username}: {err}")  # usually 'already exists'