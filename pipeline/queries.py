import json

import pandas as pd
from sqlalchemy import text

from pipeline.reconcile import QUERY, TRUST

KEYS = ["college", "branch", "academic_year", "metric"]
MEASURES = ["students_placed", "avg_ctc_lpa", "highest_ctc_lpa"]