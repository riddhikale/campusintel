import os

from sqlalchemy import func, select

from pipeline.auth import create_user
from pipeline.db import SessionLocal, engine
from pipeline.models import Base, College
from pipeline.normalize import ROOT, load_alias_map
from pipeline.seed import seed_branches
from pipeline.setup_db import load_samples

DEMO_USERS = [  # (username, role, env var holding the password)
    ("demo_admin", "admin", "DEMO_ADMIN_PASSWORD"),
    ("demo_analyst", "analyst", "DEMO_ANALYST_PASSWORD"),
    ("demo_viewer", "viewer", "DEMO_VIEWER_PASSWORD"),
]


def ensure_database() -> None:
    Base.metadata.create_all(engine)
    with SessionLocal() as session:
        if session.scalar(select(func.count()).select_from(College)):
            return  # already built
        seed_branches(session, ROOT / "config" / "branch_aliases.yaml")
        load_samples(session, load_alias_map())
        for username, role, env in DEMO_USERS:
            password = os.environ.get(env)
            if not password:
                continue
            try:
                create_user(session, username, password, role, actor="bootstrap")
            except ValueError as err:
                print(f"{username} not created: {err}")