import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))   # so "pipeline" can be imported

import plotly.express as px
import streamlit as st

from pipeline.db import engine
from pipeline.queries import (audit_table, dq_summary, fetch_audit, fetch_dq,
                              fetch_metrics, to_wide, trusted_metrics)
from pipeline.reconcile import reconcile, summary

st.set_page_config(page_title="CampusIntel", layout="wide")

@st.cache_data(ttl=60)
def get_data():
    with engine.connect() as conn:
        return fetch_metrics(conn), fetch_dq(conn), fetch_audit(conn)


raw, dq, audit = get_data()

st.title("CampusIntel")
st.caption("Placement data you can trust: validated, normalized and reconciled across sources.")

if raw.empty:
    st.warning("The database has no placement data yet. Run: python -m pipeline.demo_load")
    st.stop()


st.sidebar.header("Filters")
if st.sidebar.button("Refresh data"):
    st.cache_data.clear()
    st.rerun()

college = st.sidebar.selectbox("College", sorted(raw["college"].unique()))
college_raw = raw[raw["college"] == college]
years = st.sidebar.multiselect("Academic years", sorted(college_raw["academic_year"].unique()),
                               default=sorted(college_raw["academic_year"].unique()))
branches = st.sidebar.multiselect("Branches", sorted(college_raw["branch"].unique()),
                                  default=sorted(college_raw["branch"].unique()))

view = college_raw[college_raw["academic_year"].isin(years) & college_raw["branch"].isin(branches)]
if view.empty:
    st.info("No data for these filters.")
    st.stop()

tab_reality, tab_conflicts, tab_quality, tab_audit = st.tabs(
    ["Reality Check", "Source conflicts", "Data quality", "Audit log"])