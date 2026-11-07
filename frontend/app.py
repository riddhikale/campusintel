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


with tab_conflicts:
    result = reconcile(view)
    if result.empty:
        st.info("Only one source covers this selection, so there is nothing to compare yet. "
                "Load a second source for this college.")
    else:
        s = summary(result)
        c1, c2, c3 = st.columns(3)
        c1.metric("Comparisons", s["comparisons"])
        c2.metric("Agree", s["agree"])
        c3.metric("Conflicts", s["conflict"])

        conflicts = result[result["status"] == "conflict"]
        if conflicts.empty:
            st.success("All sources agree within tolerance.")
        else:
            st.dataframe(conflicts.drop(columns=["college", "status"]))
            st.caption("The 'hint' column lists possible reasons, not confirmed causes.")
        with st.expander("Show agreeing comparisons"):
            st.dataframe(result[result["status"] == "agree"])

with tab_conflicts:
    result = reconcile(view)
    if result.empty:
        st.info("Only one source covers this selection, so there is nothing to compare yet. "
                "Load a second source for this college.")
    else:
        s = summary(result)
        c1, c2, c3 = st.columns(3)
        c1.metric("Comparisons", s["comparisons"])
        c2.metric("Agree", s["agree"])
        c3.metric("Conflicts", s["conflict"])

        conflicts = result[result["status"] == "conflict"]
        if conflicts.empty:
            st.success("All sources agree within tolerance.")
        else:
            st.dataframe(conflicts.drop(columns=["college", "status"]))
            st.caption("The 'hint' column lists possible reasons, not confirmed causes.")
        with st.expander("Show agreeing comparisons"):
            st.dataframe(result[result["status"] == "agree"])
