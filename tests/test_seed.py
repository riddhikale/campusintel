from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

from pipeline.models import Base, BranchAlias
from pipeline.normalize import ROOT
from pipeline.seed import seed_branches

CONFIG = ROOT / "config" / "branch_aliases.yaml"
