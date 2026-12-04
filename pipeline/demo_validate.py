import pandas as pd

from pipeline.db import SessionLocal, engine
from pipeline.models import Base
from pipeline.normalize import ROOT, load_alias_map, normalize_table
from pipeline.validate import run_all, save_results, scorecard

Base.metadata.create_all(engine)      # make sure the tables exist
alias_map = load_alias_map()

for name in ["college_a", "college_b", "college_c_official_sample"]:
    raw = pd.read_csv(ROOT / "data" / "samples" / f"{name}.csv")
    long_df, issues = normalize_table(raw, alias_map)
    results = run_all(long_df)

    print(f"=== {name}")
    print(scorecard(results).to_string(index=False))
    for r in results:
        for row in r["details"]:
            print(f"  [{r['rule']}] {row}")

    with SessionLocal() as session:
        run_id = save_results(session, results)
    print(f"Saved as run {run_id}\n")