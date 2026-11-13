import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))   # so "pipeline" can be imported

import pandas as pd
import plotly.express as px
import streamlit as st

from frontend.auth_ui import require_login, sidebar_user_box
from frontend.review_ui import render_review
from frontend.upload_ui import render_upload
from pipeline.auth import can
from pipeline.db import engine
from pipeline.queries import (audit_table, dq_summary, fetch_audit, fetch_dq,
                              fetch_metrics, load_quality, to_wide, trusted_metrics)
from pipeline.reconcile import reconcile, summary

st.set_page_config(page_title="CampusIntel", layout="wide")

# login: nothing below runs until someone signs in
user = require_login()


@st.cache_data(ttl=60)
def get_data():
    with engine.connect() as conn:
        return fetch_metrics(conn), fetch_dq(conn), fetch_audit(conn)


raw, dq, audit = get_data()

st.title("CampusIntel")
st.caption("Placement data you can trust: validated, normalized and reconciled across sources.")
sidebar_user_box(user)

# ---------- tabs depend on the role ----------
tab_names = ["Reality Check", "Source conflicts", "Data quality"]
if can(user["role"], "view_audit"):
    tab_names.append("Audit log")
if can(user["role"], "upload"):
    tab_names.append("Upload")
if can(user["role"], "approve"):
    tab_names.append("Review")
tabs = dict(zip(tab_names, st.tabs(tab_names)))

