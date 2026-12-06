# CampusIntel

![CI](https://github.com/riddhikale/campusintel/actions/workflows/ci.yml/badge.svg)

CampusIntel is a placement data intelligence platform. It extracts placement reports from any college (CSV, Excel, or text-based PDF), converts them into one standard schema, validates them with automated rules, and reconciles conflicts between sources.

It combines:

- a Python data pipeline (extract, normalize, validate, load, reconcile)
- a Streamlit dashboard with role-based login and a maker-checker approval workflow
- an LLM extractor (Google Gemini) with a rule-based fallback and a measured accuracy benchmark

Sample data in this repository is synthetic or anonymized. The tool does not depend on any one college.

## Table of Contents

1. Overview
2. Core Features
3. Architecture
4. Repository Structure
5. Tech Stack
6. Prerequisites
7. Local Development Setup
8. Runtime Configuration
9. Data Model
10. AI Extraction and Evaluation
11. Testing
12. Current Status

## Overview

Placement data is published inconsistently. Colleges release PDFs or one-off spreadsheets, and aggregator sites quote different figures for the same college. CampusIntel treats this as a data quality problem: every value is validated, every source is ranked by trust, and every upload and approval is logged.

Key runtime flow:

1. An analyst uploads a report (CSV/Excel) or a PDF/text report through the AI tab.
2. Rows are extracted and normalized into a long format (`branch, academic_year, metric, value, unit`).
3. Validation rules run. Rejected rows go to quarantine with a reason instead of being dropped.
4. Clean rows are saved with status `pending`. Nothing is visible on the dashboard yet.
5. A different admin approves or rejects the report (maker-checker).
6. Approved data appears on the dashboard, and conflicts between sources are flagged.

## Core Features

- Standard long-format schema: a new kind of number is a new metric name, not a new table
- Branch alias normalization from a config file
- Automated validation with a quarantine table and a data quality scorecard
- Source reconciliation: official sources outrank aggregators, with a suggested reason per conflict
- Reality Check view: median versus average and the spread of offers
- Role-based access (viewer, analyst, admin), password hashing, login lockout
- Maker-checker approval: the uploader cannot approve their own report
- Audit log of uploads, approvals and logins
- AI extraction from PDF or text reports with an editable evidence table
- Automatic fallback to the rule-based reader when the AI model is unavailable

## Architecture

```
Upload report
  -> Extract    (pandas | pdfplumber -> Gemini JSON | rule-based fallback)
  -> Normalize  (branch aliases, year format, units)
  -> Validate   (rules -> quarantine + scorecard)
  -> Load       (SQLite, status = pending, audit log)
  -> Review     (different admin approves or rejects)
  -> Reconcile  (compare sources by trust)
  -> Streamlit dashboard
```

### Pipeline (`pipeline/`)

- `normalize.py`: wide table to long format, branch, year and unit cleanup
- `validate.py`, `load.py`: validation rules, quarantine split, database writes
- `reconcile.py`: source comparison and trust ranking
- `workflow.py`: submit, approve and reject with the maker-checker rule
- `extract_llm.py`, `extract_rules.py`, `report_to_long.py`, `pdf_text.py`: AI and rule-based extraction
- `auth.py`: users, roles, password hashing, lockout

### Frontend (`frontend/`)

- `app.py`: entry point and pages
- `auth_ui.py`: full-screen login
- `upload_ui.py`: CSV/Excel upload and the AI tab
- `extract_ui.py`: AI extraction with editable evidence table
- `review_ui.py`: approval queue

## Repository Structure

```
campusintel/
  pipeline/
    models.py            # SQLAlchemy tables
    db.py                # engine and session
    normalize.py         # wide -> long, aliases, units
    validate.py          # validation rules and scorecard
    load.py              # quarantine split and database writes
    reconcile.py         # source conflicts
    workflow.py          # submit / approve / reject
    auth.py              # users and roles
    pdf_text.py          # pdfplumber text extraction
    extract_llm.py       # Gemini extractor with retry
    extract_rules.py     # rule-based baseline and fallback
    report_to_long.py    # extracted rows -> long format
    setup_db.py          # one-command database setup
    create_user.py       # create a user from the terminal
  frontend/
    app.py
    auth_ui.py
    upload_ui.py
    extract_ui.py
    review_ui.py
    theme.py
  config/
    branch_aliases.yaml
  data/
    samples/             # synthetic and anonymized sample files
    raw/                 # local only, git-ignored
  eval/
    run_eval.py
    gold_synthetic.csv
  tests/
  notebooks/
  .env.example
  requirements.txt
  README.md
```

## Tech Stack

| Layer      | Tool                                          |
| ---------- | --------------------------------------------- |
| Language   | Python                                        |
| Extraction | pandas, pdfplumber                            |
| GenAI      | Google Gemini via the `openai` client library |
| Validation | custom rules                                  |
| Database   | SQLite via SQLAlchemy                         |
| Frontend   | Streamlit, Plotly                             |
| Testing    | Pytest                                        |

The `openai` package is used only as a connector, since Gemini's API accepts the same message format. Switching provider means changing three values in `.env`.

## Prerequisites

- Python 3.10 or newer
- Git
- A free Google AI Studio API key (only needed for the AI extraction tab)

```powershell
python --version
git --version
```

## Local Development Setup

### 1) Clone

```powershell
git clone https://github.com/riddhikale/campusintel.git
cd campusintel
```

### 2) Virtual environment and packages

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

### 3) Environment file

```powershell
Copy-Item .env.example .env
```

Add your key to `LLM_API_KEY` in `.env`. Never commit `.env`.

### 4) Build the database

```powershell
python -m pipeline.setup_db
```

This creates the tables, seeds branches, loads the sample colleges and creates the first admin. Add more users with:

```powershell
python -m pipeline.create_user
```

Create at least one analyst and one admin, because the person who uploads cannot approve.

### 5) Run the app

```powershell
streamlit run frontend\app.py
```

Run it from the project root.

## Runtime Configuration

Set in `.env` (template in `.env.example`):

| Variable       | Purpose                                                    |
| -------------- | ---------------------------------------------------------- |
| `LLM_API_KEY`  | Google AI Studio key                                       |
| `LLM_BASE_URL` | `https://generativelanguage.googleapis.com/v1beta/openai/` |
| `LLM_MODEL`    | A Gemini Flash model name from AI Studio                   |

The free Gemini tier has a small daily request limit. When it is reached, or the model is unavailable, the app falls back to the rule-based reader and says so on screen.

## Data Model

| Table               | Key columns                                                                                                                   |
| ------------------- | ----------------------------------------------------------------------------------------------------------------------------- |
| `colleges`          | id, name                                                                                                                      |
| `sources`           | college, name, source_type (official / aggregator / survey), status (pending / approved / rejected), uploaded_by, reviewed_by |
| `branches`          | standard_name, alias                                                                                                          |
| `placement_metrics` | source, college, branch, academic_year, metric, value, unit                                                                   |
| `quarantined_rows`  | source, source_line, reason                                                                                                   |
| `dq_results`        | run_id, rule_name, passed, failed                                                                                             |
| `audit_log`         | user, action, table_name, old_value, new_value, timestamp                                                                     |

Supported metrics: `students_placed`, `avg_ctc_lpa`, `median_ctc_lpa`, `highest_ctc_lpa`, `placement_rate_pct`, `companies_visited`.

## AI Extraction and Evaluation

The AI tab on the Upload page reads a text-based PDF or pasted text and returns structured rows with the evidence snippet for each value. The model output is never trusted:

- The reply must be valid JSON with an allowed metric, a numeric value and a `YYYY-YY` year, or the row is rejected.
- The prompt forbids guessing and institute-wide figures.
- Emails and phone numbers are removed before text is sent to the model.
- The uploader reviews and edits an evidence table before submitting.
- Rows then pass through the same validation, quarantine and maker-checker approval as any other upload.
- Requests use a timeout and retry on 429 and 5xx errors, then fall back to the rule-based reader.

### Benchmark

A synthetic report with mixed layouts (compact lines, prose, a table) scored against a hand-written answer key of 22 values.

| Method              | Correct | Wrong | Missing | Accuracy |
| ------------------- | ------- | ----- | ------- | -------- |
| Rule-based baseline | 13 / 22 | 0     | 9       | 59.1%    |
| Gemini extractor    | 20 / 22 | 0     | 2       | 90.9%    |

The benchmark is small and the report was written by the project author, so it demonstrates the method rather than a general accuracy figure. To reproduce it (about 1 API request):

```powershell
python -m eval.run_eval data\samples\synthetic_report.txt eval\gold_synthetic.csv
```

## Testing

```powershell
python -m pytest -q
```

The suite covers normalization, validation, loading, reconciliation, authentication, the approval workflow and both extractors. LLM tests use a fake model, so they need no API key and use no quota.

## Current Status

- Data core: schema, normalization, validation, quarantine, reconciliation
- App layer: login, roles, upload, maker-checker approval, audit log
- AI extraction with a measured benchmark and a rule-based fallback

---

## Contributors

[![riddhikale](https://github.com/riddhikale.png?size=80)](https://github.com/riddhikale)
