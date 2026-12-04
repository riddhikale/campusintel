import pandas as pd

from pipeline.normalize import ROOT, load_alias_map, normalize_table

alias_map = load_alias_map()

for name in ["college_a", "college_b", "college_c_official_sample"]:
    raw = pd.read_csv(ROOT / "data" / "samples" / f"{name}.csv")
    long_df, issues = normalize_table(raw, alias_map)
    print(f"=== {name}: {len(long_df)} rows, {len(issues)} issues")
    print(long_df.head(8).to_string(index=False))
    print("Issues:", issues, "\n")