import re
from pathlib import Path

import pandas as pd
import yaml

ROOT = Path(__file__).resolve().parent.parent
ALIAS_PATH = ROOT / "config" / "branch_aliases.yaml"

def clean_text(text) -> str:
    """Lowercase, trim, and collapse repeated spaces."""
    return re.sub(r"\s+", " ", str(text).strip().lower())