"""Build a ready-to-use database from scratch: tables, branches, sample data, first admin.

Run:  python -m pipeline.setup_db
Optional env vars for a non-interactive admin: SETUP_ADMIN_USER, SETUP_ADMIN_PASSWORD
"""
import getpass
import os

import pandas as pd

from pipeline.auth import create_user
from pipeline.db import SessionLocal, engine
from pipeline.load import load_report
from pipeline.models import Base
from pipeline.normalize import ROOT, load_alias_map, normalize_table
from pipeline.seed import seed_branches
from pipeline.validate import run_all, save_results

REPORTS = [  # (file stem, college name, source type)
    ("college_a", "College A (synthetic)", "official"),
    ("college_b", "College B (synthetic)", "official"),
    ("college_c_official_sample", "College C", "official"),
    ("college_c_aggregator_sample", "College C", "aggregator"),
]


def load_samples(session, alias_map):
    for stem, college, source_type in REPORTS:
        raw = pd.read_csv(ROOT / "data" / "samples" / f"{stem}.csv")
        long_df, _issues = normalize_table(raw, alias_map)
        run_id = save_results(session, run_all(long_df))
        try:
            s = load_report(session, long_df, college_name=college,
                            source_name=f"{stem}.csv", source_type=source_type,
                            user="setup", dq_run_id=run_id)
            print(f"{college} [{source_type}]: {s['loaded']} loaded, "
                  f"{sum(s['rejected'].values())} rejected")
        except ValueError as err:
            print(f"{college} [{source_type}]: skipped ({err})")


def make_admin(session):
    username = os.environ.get("SETUP_ADMIN_USER") or input("Admin username: ").strip()
    password = os.environ.get("SETUP_ADMIN_PASSWORD")
    if not password:
        password = getpass.getpass("Admin password (min 10 chars, letters and digits): ")
        if password != getpass.getpass("Repeat password: "):
            print("Passwords do not match, admin not created.")
            return
    try:
        user = create_user(session, username, password, "admin", actor="setup")
        print(f"Created admin '{user.username}'")
    except ValueError as err:
        print(f"Admin not created: {err}")


def main():
    Base.metadata.create_all(engine)
    alias_map = load_alias_map()
    with SessionLocal() as session:
        seed_branches(session, ROOT / "config" / "branch_aliases.yaml")
        load_samples(session, alias_map)
        make_admin(session)
    print("Database ready.")


if __name__ == "__main__":
    main()