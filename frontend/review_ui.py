import streamlit as st

from pipeline.auth import can
from pipeline.db import SessionLocal
from pipeline.workflow import (approve_report, pending_overview, reject_report,
                               report_details, review_conflicts)


def render_review(user: dict) -> None:
    st.subheader("Review pending reports")
    if not can(user["role"], "approve"):
        st.info("Only admins can review reports.")
        return

    flash = st.session_state.pop("flash", None)
    if flash:
        st.success(flash)

    with SessionLocal() as session:
        pending = pending_overview(session)
        if pending.empty:
            st.info("No reports are waiting for review.")
            return

        options = {f"#{r.source_id}  {r.college} / {r.source}  (uploaded by {r.uploaded_by})":
                   int(r.source_id) for r in pending.itertuples()}
        label = st.selectbox("Pending report", list(options))
        sid = options[label]
        row = pending[pending["source_id"] == sid].iloc[0]

        c1, c2, c3 = st.columns(3)
        c1.metric("Values loaded", int(row["rows_loaded"]))
        c2.metric("Values quarantined", int(row["rows_quarantined"]))
        c3.metric("Claimed source type", row["source_type"])
        st.caption("Check that the source type matches where the file really came from. "
                   "'Official' reports outrank every other source.")

        metrics, quarantine = report_details(session, sid)
        conflicts = review_conflicts(session, sid)

    st.markdown("**What would be added**")
    st.dataframe(metrics, hide_index=True)

    if not quarantine.empty:
        with st.expander(f"Quarantined values ({len(quarantine)})"):
            st.dataframe(quarantine, hide_index=True)

    st.markdown("**Comparison with data that is already approved**")
    if conflicts.empty:
        st.info("This report overlaps nothing that is already approved, so there is nothing to compare.")
    else:
        bad = conflicts[conflicts["status"] == "conflict"]
        st.write(f"{len(conflicts)} comparisons, {len(bad)} conflicts.")
        st.dataframe(bad.drop(columns=["college", "status"]) if not bad.empty else conflicts,
                     hide_index=True)

    own = row["uploaded_by"] == user["username"]
    if own:
        st.warning("You uploaded this report, so a different admin must review it (maker-checker rule).")

    note = st.text_area("Review note (required to reject)")
    b1, b2, _ = st.columns([1, 1, 4])
    approve = b1.button("Approve", type="primary", disabled=own)
    reject = b2.button("Reject", disabled=own)

    if approve or reject:
        with SessionLocal() as session:
            try:
                if approve:
                    approve_report(session, sid, reviewer=user["username"], role=user["role"], note=note)
                    msg = "Report approved and now visible on the dashboard."
                else:
                    reject_report(session, sid, reviewer=user["username"], role=user["role"], note=note)
                    msg = "Report rejected."
            except (ValueError, PermissionError) as err:
                st.error(str(err))
                return
        st.cache_data.clear()
        st.session_state["flash"] = msg
        st.rerun()