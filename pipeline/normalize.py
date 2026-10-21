import re
from pathlib import Path

import pandas as pd
import yaml

ROOT = Path(__file__).resolve().parent.parent
ALIAS_PATH = ROOT / "config" / "branch_aliases.yaml"

def clean_text(text) -> str:
    """Lowercase, trim, and collapse repeated spaces."""
    return re.sub(r"\s+", " ", str(text).strip().lower())

#YEARS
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


#BRANCHES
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