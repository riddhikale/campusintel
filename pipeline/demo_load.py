import pandas as pd

from pipeline.db import SessionLocal, engine
from pipeline.load import load_report
from pipeline.models import Base
from pipeline.normalize import ROOT, load_alias_map, normalize_table
from pipeline.seed import seed_branches
from pipeline.validate import run_all, save_results

REPORTS = [
    ("college_a", "College A (synthetic)"),
    ("college_b", "College B (synthetic)"),
    ("vjti_official_sample", "VJTI"),
]

Base.metadata.create_all(engine)
alias_map = load_alias_map()

with SessionLocal() as session:
    seed_branches(session, ROOT / "config" / "branch_aliases.yaml")

    for file_stem, college in REPORTS:
        raw = pd.read_csv(ROOT / "data" / "samples" / f"{file_stem}.csv")
        long_df, issues = normalize_table(raw, alias_map)
        run_id = save_results(session, run_all(long_df))