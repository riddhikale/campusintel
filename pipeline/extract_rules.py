import re

BRANCH_ALIASES = {
    "IT": "Information Technology",
    "Information Technology": "Information Technology",
    "CSE": "Computer Engineering",
    "Comp Engg": "Computer Engineering",
    "Computer Engineering": "Computer Engineering",
    "EXTC": "Electronics and Telecommunication Engineering",
    "Electronics and Telecommunication": "Electronics and Telecommunication Engineering",
    "Mechanical": "Mechanical Engineering",
    "Civil": "Civil Engineering",
    "Electrical": "Electrical Engineering",
}
_LOWER = {k.lower(): v for k, v in BRANCH_ALIASES.items()}
_BRANCH_PATTERNS = [
    (re.compile(rf"\b{re.escape(a)}\b", 0 if a.isupper() else re.I), v)
    for a, v in sorted(BRANCH_ALIASES.items(), key=lambda kv: -len(kv[0]))
]

YEAR_RE = re.compile(r"\b(20\d{2})\s*[-–/]\s*(\d{2}|\d{4})\b")
NUM = r"(\d+(?:\.\d+)?)"
PATTERNS = [
    ("students_placed", re.compile(r"(\d+)\s*(?:students\s*)?placed", re.I)),
    ("avg_ctc_lpa", re.compile(rf"\bav(?:g|erage)(?:\s*(?:ctc|package))?\s*[:=]?\s*{NUM}", re.I)),
    ("median_ctc_lpa", re.compile(rf"\bmedian(?:\s*(?:ctc|package))?\s*[:=]?\s*{NUM}", re.I)),
    ("highest_ctc_lpa", re.compile(rf"\b(?:highest|max(?:imum)?)(?:\s*(?:ctc|package))?\s*[:=]?\s*{NUM}", re.I)),
    ("companies_visited", re.compile(r"(\d+)\s*companies", re.I)),
    ("placement_rate_pct", re.compile(rf"{NUM}\s*%")),
]


def canon_branch(name: str) -> str:
    return _LOWER.get(str(name).strip().lower(), str(name).strip())


def extract_rows_rules(text: str) -> list[dict]:
    rows, current_year = [], None
    for line in text.splitlines():
        ym = YEAR_RE.search(line)
        if ym:
            current_year = f"{ym.group(1)}-{ym.group(2)[-2:]}"
        branch = next((v for p, v in _BRANCH_PATTERNS if p.search(line)), None)
        if not branch or not current_year:
            continue
        for metric, pat in PATTERNS:
            m = pat.search(line)
            if m:
                rows.append({"branch": branch, "academic_year": current_year,
                             "metric": metric, "value": float(m.group(1)),
                             "evidence": line.strip()})
    return rows