import json
from types import SimpleNamespace

import pytest

from pipeline import extract_llm
from pipeline.extract_rules import extract_rows_rules


def fake_openai(content=None, error=None):
    def factory(**kwargs):
        def create(**kw):
            if error:
                raise error
            msg = SimpleNamespace(content=content)
            return SimpleNamespace(choices=[SimpleNamespace(message=msg)])
        return SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create)))
    return factory


def set_env(monkeypatch):
    monkeypatch.setenv("LLM_API_KEY", "x")
    monkeypatch.setenv("LLM_BASE_URL", "http://x")
    monkeypatch.setenv("LLM_MODEL", "m")
    monkeypatch.setattr(extract_llm.time, "sleep", lambda s: None)


def test_scrub_removes_email_and_phone():
    out = extract_llm.scrub("mail a.b@college.edu or call +91 98765 43210")
    assert "@" not in out and "98765" not in out


def test_validate_rows_rejects_bad_rows():
    rows = [
        {"branch": "IT", "academic_year": "2025-26", "metric": "avg_ctc_lpa", "value": 10.4},
        {"branch": "IT", "academic_year": "2025", "metric": "avg_ctc_lpa", "value": 10.4},
        {"branch": "IT", "academic_year": "2025-26", "metric": "salary", "value": 1},
        {"branch": "IT", "academic_year": "2025-26", "metric": "avg_ctc_lpa", "value": "10"},
        {"metric": "avg_ctc_lpa"},
    ]
    good, rejected = extract_llm.validate_rows(rows)
    assert len(good) == 1 and len(rejected) == 4


def test_extract_rows_parses_fenced_json(monkeypatch):
    set_env(monkeypatch)
    payload = {"rows": [{"branch": "IT", "academic_year": "2025-26",
                         "metric": "students_placed", "value": 64, "evidence": "64 placed"}]}
    reply = "```json\n" + json.dumps(payload) + "\n```"
    monkeypatch.setattr(extract_llm, "OpenAI", fake_openai(content=reply))
    good, rejected = extract_llm.extract_rows("IT 64 placed")
    assert len(good) == 1 and rejected == []


def test_extract_rows_handles_invalid_json(monkeypatch):
    set_env(monkeypatch)
    monkeypatch.setattr(extract_llm, "OpenAI", fake_openai(content="not json"))
    good, rejected = extract_llm.extract_rows("anything")
    assert good == [] and rejected


def test_extract_rows_raises_when_model_stays_down(monkeypatch):
    set_env(monkeypatch)

    class Err(Exception):
        status_code = 503

    monkeypatch.setattr(extract_llm, "OpenAI", fake_openai(error=Err("busy")))
    with pytest.raises(extract_llm.LLMUnavailable):
        extract_llm.extract_rows("anything")


def test_rule_baseline_basic_line():
    rows = extract_rows_rules("IT   2025-26   64 placed   avg 10.4   highest 45")
    got = {r["metric"]: r["value"] for r in rows}
    assert got == {"students_placed": 64.0, "avg_ctc_lpa": 10.4, "highest_ctc_lpa": 45.0}
    assert all(r["branch"] == "Information Technology" for r in rows)


def test_rule_baseline_misses_prose_lines():
    rows = extract_rows_rules("2024-25\nIn IT, 61 students got placed with an average of 9.8 LPA.")
    assert rows == []