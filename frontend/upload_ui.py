import pandas as pd
import streamlit as st

from pipeline.auth import can
from pipeline.db import SessionLocal
from pipeline.workflow import SOURCE_TYPES, preview_upload, read_upload, submit_report
from frontend.extract_ui import render_text_upload


def _render_file_upload(user: dict) -> None:
    st.subheader("Upload a placement report")
    if not can(user["role"], "upload"):
        st.info("Your role cannot upload reports.")
        return

    st.caption("Uploads are checked, then wait for a different admin to approve them. "
               "Nothing appears on the dashboard until then.")

    file = st.file_uploader("CSV or Excel file (max 2 MB)", type=["csv", "xlsx"])
    c1, c2 = st.columns(2)
    college = c1.text_input("College name")
    source_name = c2.text_input("Report name", placeholder="e.g. placement_report_2025_26.csv")
    c3, c4 = st.columns(2)
    source_type = c3.selectbox("Source type", SOURCE_TYPES, index=1,
                               help="Use 'official' only for reports published by the college itself. "
                                    "Official sources outrank all others when numbers disagree.")
    url = c4.text_input("Source link (optional)")

    if file is None:
        return

    try:
        df_raw = read_upload(file.name, file.getvalue())
        preview = preview_upload(df_raw)
    except ValueError as err:
        st.error(str(err))
        return

    st.markdown("**Preview of your file**")
    st.dataframe(df_raw.head(10), hide_index=True)

    n_clean, n_bad, n_unread = len(preview["clean"]), len(preview["rejected"]), len(preview["issues"])
    m1, m2, m3 = st.columns(3)
    m1.metric("Values that will be loaded", n_clean)
    m2.metric("Values quarantined", n_bad)
    m3.metric("Rows we could not read", n_unread)

    if n_bad:
        with st.expander("Why values were quarantined"):
            st.dataframe(preview["rejected"][["source_line", "branch", "academic_year", "metric",
                                              "value", "reject_reason"]], hide_index=True)
    if n_unread:
        with st.expander("Rows we could not read"):
            st.dataframe(pd.DataFrame(preview["issues"]), hide_index=True)
    with st.expander("Data quality checks"):
        st.dataframe(preview["scorecard"], hide_index=True)

    if st.button("Submit for approval", type="primary"):
        name = source_name.strip() or file.name
        with SessionLocal() as session:
            try:
                s = submit_report(session, df_raw, username=user["username"], role=user["role"],
                                  college_name=college, source_name=name,
                                  source_type=source_type, url=url.strip() or None)
            except (ValueError, PermissionError) as err:
                st.error(str(err))
                return
        st.cache_data.clear()
        st.success(f"Submitted '{name}': {s['loaded']} values loaded as pending, "
                   f"{sum(s['rejected'].values()) + s['unreadable_rows']} quarantined. "
                   "A different admin must approve it before it goes live.")

def render_upload(user: dict) -> None:
    tab_file, tab_text = st.tabs(["CSV / Excel", "PDF or text report (AI)"])
    with tab_file:
        _render_file_upload(user)
    with tab_text:
        render_text_upload(user)