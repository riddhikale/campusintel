import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))   # so "pipeline" can be imported

import pandas as pd
import plotly.express as px
import streamlit as st

from frontend.auth_ui import require_login, sidebar_user_box
from frontend.review_ui import render_review
from frontend.theme import (AMBER, BLUE, CYAN, INDIGO, LIGHT_BLUE, RED, SLATE, hero,
                            inject_css, kpi_row, set_brand, style_fig)
from frontend.upload_ui import render_upload
from pipeline.auth import can
from pipeline.db import engine
from pipeline.queries import (audit_table, dq_summary, fetch_audit, fetch_dq,
                              fetch_metrics, load_quality, to_wide, trusted_metrics)
from pipeline.reconcile import reconcile, summary

st.set_page_config(page_title="CampusIntel", page_icon=":material/insights:", layout="wide")
inject_css()

from pipeline.bootstrap import ensure_database
ensure_database()

@st.cache_resource
def _init_db() -> bool:
    ensure_database()
    return True


_init_db()

# ---------- login gate: nothing below runs until someone signs in ----------
user = require_login()
set_brand()


@st.cache_data(ttl=60)
def get_data():
    with engine.connect() as conn:
        return fetch_metrics(conn), fetch_dq(conn), fetch_audit(conn)


raw, dq, audit = get_data()
FILT: dict = {}                      # filled from the sidebar for the pages that use filters
FILTERED_PAGES = {"Reality Check", "Source conflicts"}
METRIC_CHOICES = {"All": None, "Average package": "avg_ctc_lpa",
                  "Highest package": "highest_ctc_lpa", "Students placed": "students_placed"}


def fmt(value, suffix: str = "", digits: int = 1) -> str:
    return "n/a" if value is None or pd.isna(value) else f"{value:,.{digits}f}{suffix}"


# ---------- pages ----------

def page_reality():
    college, view = FILT["college"], FILT["view"]
    n_src = view["source_id"].nunique()
    hero("Placement data you can trust", "Validated, normalized and reconciled across sources.",
         [college, f"{n_src} source{'s' if n_src != 1 else ''}"])
    if "synthetic" in college.lower():
        st.warning("Demo data: this college's numbers are made up for testing the pipeline.")
    if view.empty:
        st.info("No data for these filters.")
        return

    wide = to_wide(trusted_metrics(view))
    year = st.radio("Focus year", sorted(wide["academic_year"].unique(), reverse=True),
                    horizontal=True)
    cur = wide[wide["academic_year"] == year]

    placed = cur["students_placed"].sum()
    both = cur.dropna(subset=["students_placed", "avg_ctc_lpa"])
    weighted = ((both["avg_ctc_lpa"] * both["students_placed"]).sum() / both["students_placed"].sum()
                if both["students_placed"].sum() > 0 else None)
    best = cur["highest_ctc_lpa"].max()
    ratio = best / weighted if weighted and pd.notna(best) else None

    kpi_row([
        ("Students placed", fmt(placed, digits=0), f"across {len(cur)} branches", BLUE),
        ("Typical package", fmt(weighted, " LPA"), "average weighted by students placed", INDIGO),
        ("Highest package", fmt(best, " LPA", 0), "best single offer", CYAN),
        ("Highest vs typical", fmt(ratio, "x"), "how far the headline is from reality", SLATE),
    ])

    bars = cur.melt(id_vars="branch", value_vars=["avg_ctc_lpa", "highest_ctc_lpa"],
                    var_name="measure", value_name="LPA")
    bars["measure"] = bars["measure"].map({"avg_ctc_lpa": "Average", "highest_ctc_lpa": "Highest"})
    fig = px.bar(bars, x="branch", y="LPA", color="measure", barmode="group",
                 color_discrete_map={"Average": BLUE, "Highest": LIGHT_BLUE},
                 title=f"Average vs highest package, {year}")
    fig.update_traces(hovertemplate="<b>%{x}</b><br>%{y:.1f} LPA<extra>%{fullData.name}</extra>")

    with st.container(border=True):
        event = st.plotly_chart(style_fig(fig), key=f"bars_{college}_{year}",
                                on_select="rerun", selection_mode="points")
        st.caption("Click a bar to focus on that branch. Double-click the chart to clear.")

    try:
        picked = sorted({p["x"] for p in event["selection"]["points"]})
    except (KeyError, TypeError):
        picked = []

    shown = wide[wide["branch"].isin(picked)] if picked else wide
    if shown["academic_year"].nunique() > 1:
        title = "Average package over time" + (": " + ", ".join(picked) if picked else "")
        fig2 = px.line(shown, x="academic_year", y="avg_ctc_lpa", color="branch", markers=True,
                       title=title)
        fig2.update_layout(hovermode="x unified", yaxis_title="Average LPA", xaxis_title=None)
        with st.container(border=True):
            st.plotly_chart(style_fig(fig2))
    else:
        st.info("Only one year of data for this selection, so there is no trend to show yet.")

    with st.expander("Data table"):
        st.dataframe(wide.drop(columns="college"), hide_index=True)


def page_conflicts():
    college, view = FILT["college"], FILT["view"]
    hero("Source conflicts", "Where independent sources disagree about the same number.", [college])
    result = reconcile(view)
    if result.empty:
        multi = raw.groupby("college")["source_id"].nunique()
        ready = ", ".join(multi[multi > 1].index) or "none yet"
        st.info("Only one source covers this selection, so there is nothing to compare yet. "
                f"Colleges with two or more sources: {ready}.")
        return

    s = summary(result)
    kpi_row([("Comparisons", str(s["comparisons"]), "same fact, two sources", SLATE),
             ("Agree", str(s["agree"]), "within tolerance", CYAN),
             ("Conflicts", str(s["conflict"]), "worth a closer look", RED)])

    choice = st.radio("Metric", list(METRIC_CHOICES), horizontal=True)
    metric = METRIC_CHOICES[choice]
    shown = result if metric is None else result[result["metric"] == metric]
    if shown.empty:
        st.info("No comparisons for this metric.")
        return

    shown = shown.assign(item=shown["branch"] + ", " + shown["academic_year"] + ", "
                         + shown["metric"].str.replace("_", " "))
    fig = px.bar(shown, x="diff_pct", y="item", orientation="h", color="status",
                 color_discrete_map={"agree": CYAN, "conflict": RED},
                 title="Difference from the most trusted source (%)",
                 hover_data={"trusted_value": True, "other_value": True,
                             "status": False, "item": False})
    fig.update_layout(yaxis_title=None, xaxis_title="Difference (%)")
    with st.container(border=True):
        st.plotly_chart(style_fig(fig, height=max(260, 34 * len(shown) + 120)))

    conflicts = shown[shown["status"] == "conflict"]
    if conflicts.empty:
        st.success("All sources agree within tolerance.")
    else:
        st.dataframe(conflicts.drop(columns=["college", "status", "item"]), hide_index=True,
                     column_config={"diff_pct": st.column_config.NumberColumn("diff %", format="%.1f")})
        st.caption("The 'hint' column lists possible reasons, not confirmed causes.")
    with st.expander("Agreeing comparisons"):
        st.dataframe(shown[shown["status"] == "agree"].drop(columns=["item"]), hide_index=True)


def page_quality():
    hero("Data quality", "Every report is checked before it reaches the dashboard.",
         ["Validation and quarantine"])
    audit_tbl = audit_table(audit)
    lq = load_quality(audit_tbl)
    if lq.empty:
        st.info("No loaded reports yet.")
        return

    kpi_row([("Reports loaded", str(len(lq)), "approved or pending", BLUE),
             ("Average rows accepted", f"{lq['accepted_pct'].mean():.1f}%", "across all reports", INDIGO),
             ("Rows quarantined", f"{int(lq['rejected'].sum())}", "kept with a reason", CYAN)])

    lq["status"] = pd.cut(lq["accepted_pct"], bins=[-1, 70, 95, 101],
                          labels=["Poor", "Fair", "Good"]).astype(str)
    fig = px.bar(lq, x="accepted_pct", y="source", orientation="h", color="status",
                 color_discrete_map={"Poor": RED, "Fair": AMBER, "Good": CYAN},
                 text="accepted_pct", range_x=[0, 100],
                 title="Share of each report's rows accepted into the database (%)",
                 hover_data={"loaded": True, "rejected": True, "status": False})
    fig.update_layout(yaxis_title=None, xaxis_title="Rows accepted (%)")
    with st.container(border=True):
        st.plotly_chart(style_fig(fig, height=max(260, 70 * len(lq) + 120)))

    st.dataframe(lq.drop(columns="status"), hide_index=True)
    st.caption("Rejected rows are quarantined with a reason, never silently dropped.")

    summ = dq_summary(dq, audit_tbl)
    summ = summ[~summ["source"].str.startswith("(validation only")]
    with st.expander("Rule-level pass rates per run"):
        st.dataframe(summ, hide_index=True)
        st.caption("This counts rule checks, not rows, so it can look high even when "
                   "many rows were rejected.")


def page_audit():
    hero("Audit log", "Who uploaded, approved or rejected what, and when.", ["Analysts and admins"])
    audit_tbl = audit_table(audit)
    kinds = ["upload", "submit", "approve", "reject"]
    events = audit_tbl[audit_tbl["action"].isin(kinds)]
    if events.empty:
        st.info("No audit entries yet.")
        return
    picked = st.multiselect("Show", kinds, default=kinds)
    events = events[events["action"].isin(picked)]
    st.dataframe(events, hide_index=True)
    st.download_button("Download as CSV", events.to_csv(index=False).encode("utf-8"),
                       file_name="campusintel_audit.csv", mime="text/csv")
    st.caption("Login events are kept in the audit_log table.")


def page_upload():
    hero("Upload", "Add a placement report. A different admin approves it before it goes live.",
         ["Maker"])
    render_upload(user)


def page_review():
    hero("Review", "Check pending reports and approve or reject them.", ["Checker"])
    render_review(user)


# ---------- navigation (which pages exist depends on the role) ----------
pages = [
    st.Page(page_reality, title="Reality Check", icon=":material/insights:", default=True),
    st.Page(page_conflicts, title="Source conflicts", icon=":material/compare_arrows:"),
    st.Page(page_quality, title="Data quality", icon=":material/verified:"),
]
if can(user["role"], "view_audit"):
    pages.append(st.Page(page_audit, title="Audit log", icon=":material/history:"))
if can(user["role"], "upload"):
    pages.append(st.Page(page_upload, title="Upload", icon=":material/upload:"))
if can(user["role"], "approve"):
    pages.append(st.Page(page_review, title="Review", icon=":material/fact_check:"))

pg = st.navigation(pages)

# ---------- sidebar filters, only on the pages that use them ----------
if pg.title in FILTERED_PAGES:
    if raw.empty:
        st.warning("There is no approved placement data yet. "
                   "Run: python -m pipeline.demo_load, or upload a report and have it approved.")
        sidebar_user_box(user)
        st.stop()

    st.sidebar.subheader("Filters")
    if st.sidebar.button("Refresh data"):
        st.cache_data.clear()
        st.rerun()

    college = st.sidebar.selectbox("College", sorted(raw["college"].unique()))
    college_raw = raw[raw["college"] == college]
    years = st.sidebar.multiselect("Academic years", sorted(college_raw["academic_year"].unique()),
                                   default=sorted(college_raw["academic_year"].unique()))
    branches = st.sidebar.multiselect("Branches", sorted(college_raw["branch"].unique()),
                                      default=sorted(college_raw["branch"].unique()))
    FILT.update(college=college, view=college_raw[college_raw["academic_year"].isin(years)
                                                  & college_raw["branch"].isin(branches)])

# Drawn last, so the user box sits below the filters at the bottom of the sidebar.
sidebar_user_box(user)
pg.run()