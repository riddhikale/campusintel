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

# tabs depend on the role
tab_names = ["Reality Check", "Source conflicts", "Data quality"]
if can(user["role"], "view_audit"):
    tab_names.append("Audit log")
if can(user["role"], "upload"):
    tab_names.append("Upload")
if can(user["role"], "approve"):
    tab_names.append("Review")
tabs = dict(zip(tab_names, st.tabs(tab_names)))

# Upload and Review do not depend on dashboard data, so they render first
if "Upload" in tabs:
    with tabs["Upload"]:
        render_upload(user)
if "Review" in tabs:
    with tabs["Review"]:
        render_review(user)

if raw.empty:
    with tabs["Reality Check"]:
        st.warning("There is no approved placement data yet. "
                   "Run: python -m pipeline.demo_load, or upload a report and have it approved.")
    st.stop()

# sidebar filters 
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
    with tabs["Reality Check"]:
        st.info("No data for these filters.")
    st.stop()

# reality check
with tabs["Reality Check"]:
    if "synthetic" in college.lower():
        st.warning("Demo data: this college's numbers are made up for testing the pipeline.")

    wide = to_wide(trusted_metrics(view))
    st.caption("Each number comes from the most trusted source available for that fact.")

    year = st.selectbox("Year", sorted(wide["academic_year"].unique(), reverse=True))
    cur = wide[wide["academic_year"] == year]

    placed = cur["students_placed"].sum()
    both = cur.dropna(subset=["students_placed", "avg_ctc_lpa"])
    weighted = ((both["avg_ctc_lpa"] * both["students_placed"]).sum() / both["students_placed"].sum()
                if both["students_placed"].sum() > 0 else None)
    best = cur["highest_ctc_lpa"].max()

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Students placed", f"{placed:,.0f}")
    c2.metric("Typical package (placed-weighted avg)",
              f"{weighted:.1f} LPA" if weighted else "n/a")
    c3.metric("Highest package", f"{best:.0f} LPA" if best == best else "n/a")
    c4.metric("Highest / typical",
              f"{best / weighted:.1f}x" if weighted and best == best else "n/a")
    st.caption("The headline 'highest package' is usually a few times the typical outcome. "
               "Our data has averages but no medians, so 'typical' is the average weighted by "
               "students placed.")

    bars = cur.melt(id_vars="branch", value_vars=["avg_ctc_lpa", "highest_ctc_lpa"],
                    var_name="measure", value_name="LPA")
    bars["measure"] = bars["measure"].map({"avg_ctc_lpa": "Average", "highest_ctc_lpa": "Highest"})
    st.plotly_chart(px.bar(bars, x="branch", y="LPA", color="measure", barmode="group",
                           title=f"Average vs highest package, {year}"))

    if wide["academic_year"].nunique() > 1:
        st.plotly_chart(px.line(wide, x="academic_year", y="avg_ctc_lpa", color="branch",
                                markers=True, title="Average package over time"))

    st.dataframe(wide.drop(columns="college"))


# Source conflicts 
with tabs["Source conflicts"]:
    result = reconcile(view)
    if result.empty:
        multi = raw.groupby("college")["source_id"].nunique()
        ready = ", ".join(multi[multi > 1].index) or "none yet"
        st.info("Only one source covers this selection, so there is nothing to compare yet. "
                f"Colleges with two or more sources: {ready}.")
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

# Data quality 
with tabs["Data quality"]:
    audit_tbl = audit_table(audit)
    lq = load_quality(audit_tbl)
    if lq.empty:
        st.info("No loaded reports yet.")
    else:
        lq["status"] = pd.cut(lq["accepted_pct"], bins=[-1, 70, 95, 101],
                              labels=["Poor", "Fair", "Good"]).astype(str)
        fig = px.bar(lq, x="accepted_pct", y="source", orientation="h", color="status",
                     color_discrete_map={"Poor": "#e45756", "Fair": "#f2b134", "Good": "#54a24b"},
                     text="accepted_pct", range_x=[0, 100],
                     title="Share of each report's rows accepted into the database (%)")
        fig.update_layout(yaxis_title=None, xaxis_title="Rows accepted (%)", legend_title=None)
        st.plotly_chart(fig)
        st.dataframe(lq.drop(columns="status"), hide_index=True)
        st.caption("Rejected rows are quarantined with a reason, never silently dropped.")

        summ = dq_summary(dq, audit_tbl)
        summ = summ[~summ["source"].str.startswith("(validation only")]
        with st.expander("Rule-level pass rates per run"):
            st.dataframe(summ, hide_index=True)
            st.caption("This counts rule checks, not rows, so it can look high even when "
                       "many rows were rejected.")

# Audit log (analysts and admins only)
if "Audit log" in tabs:
    with tabs["Audit log"]:
        audit_tbl = audit_table(audit)
        events = audit_tbl[audit_tbl["action"].isin(["upload", "submit", "approve", "reject"])]
        if events.empty:
            st.info("No audit entries yet.")
        else:
            st.dataframe(events, hide_index=True)
            st.caption("Uploads, approvals and rejections are shown here. Login events are kept "
                       "in the audit_log table.")