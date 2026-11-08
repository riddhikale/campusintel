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
if "synthetic" in college.lower():
    st.warning("Demo data: this college's numbers are made up for testing the pipeline.")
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


with tab_reality:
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


with tab_quality:
    audit_tbl = audit_table(audit)
    summ = dq_summary(dq, audit_tbl)
    if summ.empty:
        st.info("No validation runs recorded yet.")
    else:
        summ["label"] = summ["source"] + " (" + summ["run"] + ")"
        st.plotly_chart(px.bar(summ, x="label", y="pass_rate_pct", range_y=[0, 100],
                               title="Validation pass rate per run (%)"))
        st.dataframe(summ.drop(columns="label"))
        st.caption("Pass rate = share of rule checks that passed. Rejected rows were "
                   "quarantined, never silently dropped.")


with tab_audit:
    audit_tbl = audit_table(audit)
    if audit_tbl.empty:
        st.info("No audit entries yet.")
    else:
        st.dataframe(audit_tbl)
        st.caption("Every upload records who loaded what, when, and how many rows were "
                   "loaded versus rejected.")