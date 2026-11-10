import re
from pathlib import Path

import pandas as pd
import yaml

ROOT = Path(__file__).resolve().parent.parent
ALIAS_PATH = ROOT / "config" / "branch_aliases.yaml"


def clean_text(text) -> str:
    """Lowercase, trim, and collapse repeated spaces."""
    return re.sub(r"\s+", " ", str(text).strip().lower())


def normalize_year(raw) -> str:
    """'2024-2025', '2024-25', '2024/25', 'AY 2024-25' -> '2024-25'.
    A single year like '2025' is read as the batch graduating in 2025 -> '2024-25'.
    """
    groups = re.findall(r"\d+", str(raw))

    if len(groups) == 1 and len(groups[0]) == 4:
        start = int(groups[0]) - 1
    elif len(groups) == 2 and len(groups[0]) == 4 and len(groups[1]) in (2, 4):
        start = int(groups[0])
        if int(groups[1]) % 100 != (start + 1) % 100:
            raise ValueError(f"Years are not consecutive: {raw!r}")
    else:
        raise ValueError(f"Cannot read year: {raw!r}")

    if not 2000 <= start <= 2100:
        raise ValueError(f"Year out of range: {raw!r}")
    return f"{start}-{(start + 1) % 100:02d}"



def load_alias_map(path: Path = ALIAS_PATH) -> dict:
    """Build {alias: standard_name} from the YAML config."""
    mapping = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    alias_map = {}
    for standard, aliases in mapping.items():
        for alias in [standard, *aliases]:
            key = clean_text(alias)
            if alias_map.get(key, standard) != standard:
                raise ValueError(f"Alias {key!r} maps to two branches")
            alias_map[key] = standard
    return alias_map


def normalize_branch(raw, alias_map: dict):
    """Return the standard branch name, or None if the alias is unknown."""
    return alias_map.get(clean_text(raw))



TO_LPA = {"lpa": 1.0, "lakh": 1.0, "inr": 1 / 100_000}

def to_lpa(value, unit: str):
    """Convert a package to lakhs per annum. Missing values stay missing."""
    if pd.isna(value):
        return None
    return round(float(value) * TO_LPA[clean_text(unit)], 2)



BRANCH_COLS = {"branch", "department", "dept"}
YEAR_COLS = {"year", "academic year", "ay"}
METRIC_COLS = {   
    "students placed": ("students_placed", "count"),
    "placed": ("students_placed", "count"),
    "avg ctc (lpa)": ("avg_ctc_lpa", "lpa"),
    "average package (inr)": ("avg_ctc_lpa", "inr"),
    "highest ctc (lpa)": ("highest_ctc_lpa", "lpa"),
    "max package (inr)": ("highest_ctc_lpa", "inr"),
}


def _find_column(cols: dict, names: set):
    for name in names:
        if name in cols:
            return cols[name]
    raise ValueError(f"None of these columns found: {sorted(names)}")


def normalize_table(df: pd.DataFrame, alias_map: dict):
    """Turn a raw report into long format.
    Returns (long_df, issues). Rows we cannot understand go to issues, not silently lost.
    """
    cols = {clean_text(c): c for c in df.columns}
    branch_col = _find_column(cols, BRANCH_COLS)
    year_col = _find_column(cols, YEAR_COLS)

    records, issues = [], []
    for idx, row in df.iterrows():
        line = idx + 2 

        try:
            year = normalize_year(row[year_col])
        except ValueError as err:
            issues.append({"line": line, "problem": str(err)})
            continue

        branch = normalize_branch(row[branch_col], alias_map)
        if branch is None:
            issues.append({"line": line, "problem": f"Unknown branch: {row[branch_col]!r}"})
            continue

        for header, (metric, unit) in METRIC_COLS.items():
            if header not in cols:
                continue
            raw = row[cols[header]]
            try:
                if unit == "count":
                    value, out_unit = (None if pd.isna(raw) else float(raw)), "count"
                else:
                    value, out_unit = to_lpa(raw, unit), "LPA"
            except (TypeError, ValueError):
                issues.append({"line": line, "problem": f"Not a number in {header!r}: {raw!r}"})
                continue
            records.append({"branch": branch, "academic_year": year, "metric": metric,
                            "value": value, "unit": out_unit, "source_line": line})

    return pd.DataFrame(records), issues