import io

import pandas as pd
import streamlit as st

from pipeline.auth import can
from pipeline.db import SessionLocal
from pipeline.extract_llm import ALLOWED_METRICS, LLMUnavailable, extract_rows
from pipeline.extract_rules import extract_rows_rules
from pipeline.normalize import load_alias_map
from pipeline.pdf_text import pdf_pages
from pipeline.report_to_long import rows_to_long
from pipeline.workflow import SOURCE_TYPES, preview_long, submit_long_report

MAX_BYTES = 2 * 1024 * 1024
MAX_PAGES = 15
CHUNK_CHARS = 12000
COLS = ["branch", "academic_year", "metric", "value", "evidence"]


def _chunks(pages):
    buf = ""
    for p in pages:
        if buf and len(buf) + len(p) > CHUNK_CHARS:
            yield buf
            buf = ""
        buf += p + "\n\n"
    if buf.strip():
        yield buf


def _read_text(file, pasted):
    if file is not None:
        data = file.getvalue()
        if len(data) > MAX_BYTES:
            raise ValueError("File is larger than 2 MB")
        if file.name.lower().endswith(".pdf"):
            pages = pdf_pages(io.BytesIO(data))[:MAX_PAGES]
        else:
            pages = [data.decode("utf-8", errors="replace")]
    else:
        pages = [pasted]
    if not "".join(pages).strip():
        raise ValueError("No text found. Scanned-image PDFs are not supported (no OCR).")
    return pages


def render_text_upload(user: dict) -> None:
    st.subheader("Extract from a PDF or text report")
    if not can(user["role"], "upload"):
        st.info("Your role cannot upload reports.")
        return
    st.caption("Values are read by an AI model from the report text, so they can be wrong. "
               "Check each row against its evidence, fix or delete rows, then submit. "
               "A different admin must still approve it.")

    file = st.file_uploader("PDF or .txt report (max 2 MB, text-based PDFs only)",
                            type=["pdf", "txt"], key="extract_file")
    pasted = st.text_area("...or paste the report text", height=120, key="extract_paste")
    c1, c2 = st.columns(2)
    college = c1.text_input("College name", key="extract_college")
    source_name = c2.text_input("Report name", key="extract_name",
                                placeholder="e.g. placement_report_2025_26.pdf")
    c3, c4 = st.columns(2)
    source_type = c3.selectbox("Source type", SOURCE_TYPES, index=1, key="extract_type")
    url = c4.text_input("Source link (optional)", key="extract_url")

    if st.button("Extract values", key="extract_go"):
        try:
            pages = _read_text(file, pasted)
            rows, method = [], "gemini"
            with st.spinner("Reading the report..."):
                try:
                    for chunk in _chunks(pages):
                        good, _rejected = extract_rows(chunk)
                        rows += good
                except LLMUnavailable as err:
                    st.warning(f"The AI model is unavailable ({err}). "
                               "Using the simpler rule-based reader instead, which finds fewer values.")
                    rows, method = extract_rows_rules("\n".join(pages)), "rules"
        except ValueError as err:
            st.error(str(err))
            return
        if not rows:
            st.error("No values could be extracted from this report.")
            return
        st.session_state["extracted"] = {"df": pd.DataFrame(rows).reindex(columns=COLS),
                                         "method": method}

    state = st.session_state.get("extracted")
    if not state:
        return

    st.markdown(f"**Extracted values** (method: `{state['method']}`). Edit or delete rows as needed.")
    edited = st.data_editor(
        state["df"], num_rows="dynamic", hide_index=True, key="extract_editor",
        column_config={"metric": st.column_config.SelectboxColumn(options=sorted(ALLOWED_METRICS)),
                       "value": st.column_config.NumberColumn(format="%.2f")})
    rows = edited.dropna(how="all").to_dict("records")
    long_df, issues = rows_to_long(rows, load_alias_map())

    try:
        preview = preview_long(long_df)
    except ValueError as err:
        st.error(str(err))
        return
    m1, m2, m3 = st.columns(3)
    m1.metric("Values that will be loaded", len(preview["clean"]))
    m2.metric("Values quarantined", len(preview["rejected"]))
    m3.metric("Rows we could not read", len(issues))
    if len(preview["rejected"]):
        with st.expander("Why values were quarantined"):
            st.dataframe(preview["rejected"][["source_line", "branch", "academic_year", "metric",
                                              "value", "reject_reason"]], hide_index=True)
    if issues:
        with st.expander("Rows we could not read"):
            st.dataframe(pd.DataFrame(issues), hide_index=True)
    with st.expander("Data quality checks"):
        st.dataframe(preview["scorecard"], hide_index=True)

    if st.button("Submit for approval", type="primary", key="extract_submit"):
        name = source_name.strip() or (file.name if file else "pasted_report")
        with SessionLocal() as session:
            try:
                s = submit_long_report(session, long_df, issues, username=user["username"],
                                       role=user["role"], college_name=college, source_name=name,
                                       source_type=source_type, url=url.strip() or None,
                                       method=state["method"])
            except (ValueError, PermissionError) as err:
                st.error(str(err))
                return
        st.cache_data.clear()
        st.session_state.pop("extracted", None)
        st.success(f"Submitted '{name}': {s['loaded']} values loaded as pending, "
                   f"{sum(s['rejected'].values()) + s['unreadable_rows']} quarantined. "
                   "A different admin must approve it before it goes live.")