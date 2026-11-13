import pandas as pd
import streamlit as st

from pipeline.auth import can
from pipeline.db import SessionLocal
from pipeline.workflow import SOURCE_TYPES, preview_upload, read_upload, submit_report


def render_upload(user: dict) -> None:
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

    