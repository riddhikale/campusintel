import pandas as pd
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

from pipeline.models import Base, DQResult
from pipeline.validate import (check_avg_not_above_highest,
                               check_no_conflicting_duplicates,
                               check_no_exact_duplicates, check_non_negative,
                               check_required_values, run_all, save_results)


def make(rows):
    return pd.DataFrame(rows, columns=["branch", "academic_year", "metric",
                                       "value", "source_line"])


def test_missing_value_is_flagged():
    df = make([("IT", "2024-25", "avg_ctc_lpa", None, 2),
               ("IT", "2024-25", "highest_ctc_lpa", 20.0, 2)])
    r = check_required_values(df)
    assert r["checked"] == 2 and r["failed"] == 1


def test_negative_value_is_flagged():
    df = make([("IT", "2024-25", "students_placed", -5.0, 2)])
    assert check_non_negative(df)["failed"] == 1


def test_exact_duplicate_is_not_a_conflict():
    df = make([("IT", "2024-25", "avg_ctc_lpa", 8.0, 2),
               ("IT", "2024-25", "avg_ctc_lpa", 8.0, 3)])
    assert check_no_exact_duplicates(df)["failed"] == 1
    assert check_no_conflicting_duplicates(df)["failed"] == 0


def test_conflicting_duplicate_is_flagged():
    df = make([("IT", "2024-25", "students_placed", 140.0, 2),
               ("IT", "2024-25", "students_placed", 150.0, 7)])
    r = check_no_conflicting_duplicates(df)
    assert r["failed"] == 1
    assert r["details"][0]["values"] == [140.0, 150.0]


def test_average_above_highest_is_flagged():
    df = make([("Civil", "2024-25", "avg_ctc_lpa", 4.8, 2),
               ("Civil", "2024-25", "highest_ctc_lpa", 3.5, 2)])
    assert check_avg_not_above_highest(df)["failed"] == 1


def test_clean_data_passes_everything():
    df = make([("IT", "2024-25", "avg_ctc_lpa", 8.0, 2),
               ("IT", "2024-25", "highest_ctc_lpa", 20.0, 2)])
    assert all(r["failed"] == 0 for r in run_all(df))


def test_results_are_saved_with_one_run_id():
    df = make([("IT", "2024-25", "avg_ctc_lpa", 8.0, 2),
               ("IT", "2024-25", "highest_ctc_lpa", 20.0, 2)])
    results = run_all(df)

    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    with Session(engine) as s:
        run_id = save_results(s, results)
        rows = s.scalars(select(DQResult)).all()
        assert len(rows) == len(results)
        assert {r.run_id for r in rows} == {run_id}