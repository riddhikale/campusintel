import pandas as pd
import pytest

from pipeline.normalize import (load_alias_map, normalize_branch, normalize_table,
                                normalize_year, to_lpa)


@pytest.mark.parametrize("raw, expected", [
    ("2024-25", "2024-25"),
    ("2024-2025", "2024-25"),
    ("2024/25", "2024-25"),
    ("AY 2025-26", "2025-26"),
    ("2025", "2024-25"),
    (2025, "2024-25"),
])

