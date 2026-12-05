# CampusIntel

**Placement numbers you can trust.** CampusIntel takes placement reports from any college, converts them into one standard format, checks them with automated rules, compares them against other sources, and shows what the typical student outcome really looks like.

![Reality Check](docs/screenshots/reality_check.png)

> All sample data in this repository is synthetic or anonymized. The tool does not depend on any one college.

## Why this exists

Placement data is published inconsistently and sources disagree. Colleges release PDFs or one-off spreadsheets, aggregator sites quote different figures for the same college, and a single headline average hides what most students actually get. In the research behind this project, one branch's placement rate appeared as anywhere from 55% to 100% depending on the site.

CampusIntel treats that as a **data quality problem**, not a charting problem:

- every number has a source, and sources are ranked by trust
- every value passes validation rules, and failures are quarantined with a reason instead of silently dropped
- nothing reaches the dashboard until a second person approves it
- every upload, approval and login is recorded

## What it catches

Using the bundled synthetic sample (College C), the Source conflicts page flags this:

| Branch                 | Year    | Metric                | Official | Aggregator | Difference |
| ---------------------- | ------- | --------------------- | -------- | ---------- | ---------- |
| Information Technology | 2024-25 | Average package (LPA) | 9.8      | 9.2        | -6.1%      |

The official source is treated as the reference, the gap is flagged because it exceeds the tolerance, and a likely reason is suggested (for example, a different population such as zero-package students, or a different year label).

Validation also quarantines rows such as a negative value, an average above the highest package, or two conflicting values for the same branch, year and metric.

![Source conflicts](docs/screenshots/source_conflicts.png)

## Features

**For students**

- Reality Check: median versus average, and the spread of offers
- Filters by college and academic year
- Source comparison for the same figure

**For analysts and admins**

- Upload CSV or Excel reports, or a text-based PDF through the AI tab
- Preview before submitting: what will load, what is quarantined, and why
- Data quality scorecard for each upload
- Maker-checker approval: the person who uploads cannot approve their own report
- Audit log viewer

**Under the hood**

- One long-format schema, so a new kind of number is a new metric name and not a new table
- Branch alias normalization from a config file
- Roles (viewer, analyst, admin), password hashing and login lockout

![Upload preview with quarantine](docs/screenshots/upload_quarantine.png)

## How a report moves through the system

```
Upload (CSV / Excel / PDF / text)
   |
   v
Extract ---- tabular files: pandas
   |         PDFs and text: Gemini (JSON) -> rule-based reader if unavailable
   v
Normalize -- branch aliases, year format (2025-26), units to LPA
   |
   v
Validate --- rules run; bad rows go to quarantine with a reason
   |
   v
Load ------- saved as PENDING, audit entry written
   |
   v
Review ----- a DIFFERENT admin approves or rejects (reason required to reject)
   |
   v
Reconcile -- approved sources compared, official outranks aggregator
   |
   v
Dashboard
```

## AI extraction, with controls

Real reports are often PDFs or prose, not clean tables. The AI tab on the Upload page reads a text-based PDF or pasted text and returns rows together with the exact snippet each value came from.

The model's output is never trusted:

- It must be valid JSON, with an allowed metric, a numeric value and a `YYYY-YY` year, or the row is rejected.
- The prompt forbids guessing and institute-wide figures.
- Emails and phone numbers are stripped before any text leaves the machine.
- The uploader reviews an editable table showing the evidence for each row.
- The rows then go through the same validation, quarantine and second-person approval as any other upload.
- If the model is unavailable or over quota, the app falls back to the rule-based reader and tells the user.

![AI extraction](docs/screenshots/ai_extraction.png)

### Measured accuracy

Benchmark: a synthetic report mixing compact lines, prose and a table, scored against a hand-written answer key of 22 values.

| Method              | Correct | Wrong | Missing | Accuracy |
| ------------------- | ------- | ----- | ------- | -------- |
| Rule-based baseline | 13 / 22 | 0     | 9       | 59.1%    |
| Gemini extractor    | 20 / 22 | 0     | 2       | 90.9%    |

Neither method returned a wrong value or an invented row. The two values Gemini missed were ones the rule-based reader finds, so the methods fail in different places.

This is a small benchmark on a report written by the project author. It shows the method works and how it is measured, not a general accuracy figure. Reproduce it with:

```powershell
python -m eval.run_eval data\samples\synthetic_report.txt eval\gold_synthetic.csv
```

## Design decisions

**Why a long schema?** Every number becomes one row: college, branch, year, metric, value, unit, source. Reports with different columns map into the same table, and a new metric needs no schema change.

**Why validate and quarantine?** An extraction or typing error should not reach a chart. Rejected rows are kept with a reason so they can be inspected and fixed.

**Why rank sources?** When two sources disagree, someone has to be treated as the reference. Official disclosures outrank aggregators, and the disagreement is shown, not hidden.

**Why maker-checker?** The person who loads data should not be the only person who vouches for it. This mirrors controls used in banking and finance.

**Why log everything?** An audit trail answers who changed what and when, which matters more the more people use the data.

**Why compare the LLM against a hand-checked sample?** An LLM can be fluently wrong. Measuring it against known answers, and against a simple baseline, shows whether it actually helps and where it fails.

**Why the `openai` package for Gemini?** Google's Gemini API accepts the same message format, so the package works as a connector. Switching provider means changing three lines in `.env`.

## Project layout

```
campusintel/
  pipeline/                  # the data pipeline, in processing order
    pdf_text.py              #   PDF -> text (pdfplumber)
    extract_llm.py           #   Gemini extractor: retry, scrub, validate
    extract_rules.py         #   rule-based reader (baseline and fallback)
    report_to_long.py        #   extracted rows -> standard long format
    normalize.py             #   aliases, years, units
    validate.py              #   data quality rules and scorecard
    load.py                  #   quarantine split and database writes
    workflow.py              #   submit, approve, reject (maker-checker)
    reconcile.py             #   source comparison and trust ranking
    auth.py                  #   users, roles, lockout
    models.py, db.py         #   SQLAlchemy tables and engine
    setup_db.py              #   one-command database build
    create_user.py           #   add users from the terminal
  frontend/                  # Streamlit app
    app.py                   #   pages and navigation
    auth_ui.py               #   login screen
    upload_ui.py             #   CSV / Excel upload
    extract_ui.py            #   AI extraction tab
    review_ui.py             #   approval queue
  config/branch_aliases.yaml # branch name mapping
  data/samples/              # synthetic and anonymized sample reports
  eval/                      # accuracy benchmark and answer key
  tests/                     # pytest suite
  docs/screenshots/
  .env.example
```

## Quick start

Requires Python 3.10+ and Git. A free Google AI Studio key is only needed for the AI tab.

```powershell
git clone https://github.com/YOUR_USERNAME/campusintel.git
cd campusintel
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env        # then add your key to LLM_API_KEY
python -m pipeline.setup_db        # tables, sample colleges, first admin
python -m pipeline.create_user     # create an analyst (uploader) too
streamlit run frontend\app.py
```

Create at least one analyst and one admin, because the person who uploads cannot approve.

`.env` settings:

| Variable       | Purpose                                                    |
| -------------- | ---------------------------------------------------------- |
| `LLM_API_KEY`  | Google AI Studio key                                       |
| `LLM_BASE_URL` | `https://generativelanguage.googleapis.com/v1beta/openai/` |
| `LLM_MODEL`    | A Gemini Flash model name from AI Studio                   |

The free Gemini tier has a small daily request limit. The app falls back to the rule-based reader when it is reached.

## Tests

```powershell
python -m pytest -q
```

The suite covers normalization, validation, loading, reconciliation, authentication, the approval workflow and both extractors. LLM tests use a fake model, so they need no API key and use no quota.

## Limitations

- Scanned-image PDFs (OCR), web scraping, student-level data and real-time updates are out of scope.
- Public data is aggregate (college and branch level), so there is no student-level prediction.
- Aggregator figures can themselves be wrong, which is why sources are ranked rather than averaged.
- AI extraction can miss or misread values, which is why a person reviews every row and a second person approves it.
- Accuracy was measured on a small synthetic benchmark, not on many real reports.
- Sample colleges are synthetic or anonymized.

## Roadmap

- [x] Schema, normalization, validation, quarantine
- [x] Source reconciliation and data quality scorecard
- [x] Login, roles, maker-checker approval, audit log
- [x] AI extraction with a measured benchmark and fallback
- [ ] Hybrid extraction (merge AI and rule-based rows)
- [ ] CI with GitHub Actions
- [ ] Hosted demo
- [ ] Benchmark on additional real reports

---

Built by **YOUR NAME**
