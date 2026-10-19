from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from pipeline.models import Base, College, Source, PlacementMetric


def test_can_store_and_read_a_metric():
    engine = create_engine("sqlite:///:memory:")   # temporary DB, vanishes after the test
    Base.metadata.create_all(engine)

    with Session(engine) as s:
        college = College(name="Test College")
        s.add(college)
        s.flush()                                   # assigns college.id

        src = Source(college_id=college.id, name="Official report", source_type="official")
        s.add(src)
        s.flush()

        s.add(PlacementMetric(source_id=src.id, college_id=college.id,
                              academic_year="2025-26", metric="avg_ctc_lpa",
                              value=10.5, unit="LPA"))
        s.commit()

        row = s.query(PlacementMetric).one()
        assert row.value == 10.5
        assert row.source.source_type == "official"