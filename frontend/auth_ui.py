import streamlit as st

from pipeline.auth import authenticate, is_locked_out, log_logout
from pipeline.db import SessionLocal


def require_login() -> dict:
    """Show the login form and stop the page until someone is signed in."""
    user = st.session_state.get("user")
    if user:
        return user

    st.title("CampusIntel")
    st.caption("Sign in to continue.")

    with st.form("login"):
        username = st.text_input("Username")
        password = st.text_input("Password", type="password")
        submitted = st.form_submit_button("Sign in")

    if submitted:
        info = None
        with SessionLocal() as session:
            found = authenticate(session, username, password)
            if found:
                # Copy plain values while the session is still open.
                info = {"username": found.username, "role": found.role}
            locked = (info is None) and is_locked_out(session, username)

        if info:
            st.session_state["user"] = info
            st.rerun()
        elif locked:
            st.error("Too many failed attempts. Please wait a few minutes and try again.")
        else:
            st.error("Invalid username or password.")   # same message for every failure

    st.stop()


def sidebar_user_box(user: dict) -> None:
    st.sidebar.markdown(f"Signed in as **{user['username']}** ({user['role']})")
    if st.sidebar.button("Log out"):
        with SessionLocal() as session:
            log_logout(session, user["username"])
        st.session_state.clear()
        st.rerun()
    st.sidebar.divider()