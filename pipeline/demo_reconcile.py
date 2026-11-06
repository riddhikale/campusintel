import pandas as pd

from pipeline.db import SessionLocal, engine
from pipeline.load import load_report
from pipeline.models import Base
from pipeline.normalize import ROOT, load_alias_map, normalize_table
from pipeline.reconcile import load_metrics, reconcile, summary
from pipeline.seed import seed_branches
from pipeline.validate import run_all, save_results

Base.metadata.create_all(engine)
alias_map = load_alias_map()