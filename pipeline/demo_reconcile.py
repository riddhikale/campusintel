import pandas as pd

from pipeline.db import SessionLocal, engine
from pipeline.load import load_report
from pipeline.models import Base
from pipeline.normalize import ROOT, load_alias_map, normalize_table
from pipeline.reconcile import load_metrics, reconcile, summary
from pipeline.seed import seed_branches
from pipeline.validate import run_all, save_results

Base.metadata.create_all(engine)
alias_map = load_alias_map()

with SessionLocal() as session:
    seed_branches(session, ROOT / "config" / "branch_aliases.yaml")

    raw = pd.read_csv(ROOT / "data" / "samples" / "college_c_aggregator_sample.csv")
    long_df, issues = normalize_table(raw, alias_map)
    run_id = save_results(session, run_all(long_df))
    try:
        load_report(session, long_df, college_name="College C",
                    source_name="college_c_aggregator_sample.csv", source_type="aggregator",
                    user="demo", dq_run_id=run_id)
    except ValueError as err:
        print(f"Load skipped: {err}")

    result = reconcile(load_metrics(session))
    print(summary(result), "\n")
    print(result[result["status"] == "conflict"].to_string(index=False))