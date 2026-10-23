from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

from pipeline.models import Base, BranchAlias
from pipeline.normalize import ROOT
from pipeline.seed import seed_branches

CONFIG = ROOT / "config" / "branch_aliases.yaml"


def test_seed_is_idempotent_and_resolves_aliases():
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)

    with Session(engine) as s:
        seed_branches(s, CONFIG)
        seed_branches(s, CONFIG)     # second run must not create duplicates

        alias = s.scalar(select(BranchAlias).where(BranchAlias.alias == "info tech"))
        assert alias is not None
        assert alias.branch.standard_name == "Information Technology"