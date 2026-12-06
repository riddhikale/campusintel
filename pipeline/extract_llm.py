import json
import os
import re
import time

from dotenv import load_dotenv
from openai import APIConnectionError, OpenAI

load_dotenv()

RETRY_CODES = {429, 500, 502, 503, 504}
WAITS = [5, 15, 30, 60]
ALLOWED_METRICS = {
    "students_placed", "avg_ctc_lpa", "median_ctc_lpa",
    "highest_ctc_lpa", "placement_rate_pct", "companies_visited",
}
YEAR_RE = re.compile(r"^\d{4}-\d{2}$")

PROMPT = """You extract placement statistics from report text.
Return ONLY a JSON object: {"rows": [{"branch": str, "academic_year": "YYYY-YY",
"metric": one of %s, "value": number, "evidence": the exact text snippet}]}.
Only include rows for a specific branch or department, never institute-wide figures.
Use only what is in the text. If a value is not stated, leave it out. Never guess.
Package values are in LPA.""" % sorted(ALLOWED_METRICS)


class LLMUnavailable(Exception):
    pass


def scrub(text: str) -> str:
    """Remove emails and phone numbers before sending text out."""
    text = re.sub(r"[\w.+-]+@[\w-]+\.[\w.]+", "[email]", text)
    return re.sub(r"\+?\d[\d\s-]{8,}\d", "[phone]", text)


def validate_rows(raw_rows):
    good, rejected = [], []
    for r in raw_rows:
        try:
            ok = bool(
                r["metric"] in ALLOWED_METRICS
                and YEAR_RE.match(str(r["academic_year"]))
                and isinstance(r["value"], (int, float))
                and not isinstance(r["value"], bool)
                and str(r["branch"]).strip()
            )
        except (KeyError, TypeError):
            ok = False
        (good if ok else rejected).append(r)
    return good, rejected


def extract_rows(text: str):
    """Returns (good_rows, rejected_rows). Raises LLMUnavailable if the model stays down."""
    client = OpenAI(
        api_key=os.environ["LLM_API_KEY"],
        base_url=os.environ["LLM_BASE_URL"],
        timeout=60,
        max_retries=0,
    )
    for attempt in range(len(WAITS) + 1):
        try:
            resp = client.chat.completions.create(
                model=os.environ["LLM_MODEL"],
                messages=[
                    {"role": "system", "content": PROMPT},
                    {"role": "user", "content": scrub(text)},
                ],
                temperature=0,
                reasoning_effort="low",
            )
            content = resp.choices[0].message.content.strip()
            content = re.sub(r"^```(?:json)?|```$", "", content, flags=re.M).strip()
            return validate_rows(json.loads(content).get("rows", []))
        except json.JSONDecodeError:
            return [], [{"error": "model did not return valid JSON"}]
        except Exception as err:
            code = getattr(err, "status_code", None)
            if "per day" in str(err).lower() or "perday" in str(err).lower():
                raise LLMUnavailable("Daily free quota used up. Try later or switch model.") from err
            retryable = code in RETRY_CODES or isinstance(err, APIConnectionError)
            if not retryable or attempt == len(WAITS):
                raise LLMUnavailable(f"{code}: {str(err)[:200]}") from err
            time.sleep(WAITS[attempt])