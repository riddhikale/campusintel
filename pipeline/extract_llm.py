import json
import os
import re
import time

from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()

RETRY_CODES = {429, 500, 502, 503, 504}
WAITS = [2, 5, 10, 20]
ALLOWED_METRICS = {
    "students_placed", "avg_ctc_lpa", "median_ctc_lpa",
    "highest_ctc_lpa", "placement_rate_pct", "companies_visited",
}
YEAR_RE = re.compile(r"^\d{4}-\d{2}$")

PROMPT = """You extract placement statistics from report text.
Return ONLY a JSON object: {"rows": [{"branch": str, "academic_year": "YYYY-YY",
"metric": one of %s, "value": number, "evidence": the exact text snippet}]}.
Use only what is in the text. If a value is not stated, leave it out. Never guess.
Package values are in LPA.""" % sorted(ALLOWED_METRICS)


