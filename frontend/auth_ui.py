import html

import streamlit as st

from frontend.theme import ICON_SVG
from pipeline.auth import authenticate, is_locked_out, log_logout
from pipeline.db import SessionLocal

LOGIN_CSS = """<style>
.stApp{background:linear-gradient(135deg,#0b1f3d 0%,#14407f 55%,#2563eb 100%)}
header[data-testid="stHeader"]{background:transparent}
[data-testid="stSidebar"],[data-testid="stSidebarCollapsedControl"]{display:none}
div.block-container{max-width:1100px;padding-top:8vh}
.lg-left{color:#ffffff;padding-right:12px;animation:lg-fade .6s ease}
.lg-left svg{width:56px;height:56px}
.lg-name{font-family:Georgia,'Times New Roman',serif;font-size:2.8rem;line-height:1.1;margin-top:14px}
.lg-tag{color:#c9d8f2;font-size:1.15rem;margin:6px 0 22px}
.lg-pts{list-style:none;margin:0 0 26px;padding:0}
.lg-pts li{display:flex;gap:10px;align-items:center;padding:6px 0;color:#e6edf8}
.lg-pts li span{flex:none;width:22px;height:22px;border-radius:50%;background:rgba(255,255,255,.16);display:flex;align-items:center;justify-content:center;font-size:.8rem}
.lg-lbl{font-size:.75rem;letter-spacing:.08em;color:#9fb8e4;margin-bottom:8px}
.lg-cards{display:flex;gap:10px;flex-wrap:wrap}
.lg-card{background:rgba(255,255,255,.12);border:1px solid rgba(255,255,255,.22);border-radius:14px;padding:10px 14px;min-width:120px;backdrop-filter:blur(6px);animation:lg-float 4s ease-in-out infinite}
.lg-card:nth-child(2){animation-delay:.6s}
.lg-card:nth-child(3){animation-delay:1.2s}
.lg-card b{display:block;font-family:Georgia,serif;font-size:1.4rem;font-weight:400}
.lg-card span{font-size:.78rem;color:#c9d8f2}
.st-key-login_card{box-shadow:0 24px 60px rgba(4,12,30,.45);padding:12px 16px 4px}
.lg-ft{font-family:Georgia,'Times New Roman',serif;font-size:1.8rem;color:#0f1b2d;line-height:1.2}
.lg-fs{color:#64748b;margin:2px 0 12px}
[data-testid="stFormSubmitButton"]{width:100%}
[data-testid="stFormSubmitButton"] button{width:100%;padding:.55rem 1rem}
@keyframes lg-fade{from{opacity:0;transform:translateY(8px)}to{opacity:1;transform:none}}
@keyframes lg-float{0%,100%{transform:translateY(0)}50%{transform:translateY(-5px)}}
@media (max-width:700px){.lg-cards,.lg-lbl{display:none}}
</style>"""

DOCK_CSS = """<style>
[data-testid="stSidebarContent"]{display:flex;flex-direction:column}
[data-testid="stSidebarUserContent"]{flex:1 1 auto;display:flex;flex-direction:column}
.st-key-user_dock{margin-top:auto;position:sticky;bottom:0;z-index:10;background:#0f2747;border-top:1px solid rgba(255,255,255,.14);padding:12px 4px 6px}
.st-key-user_dock [data-testid="stButton"],.st-key-user_dock button{width:100%}
.ud-card{display:flex;align-items:center;gap:10px;margin-bottom:10px}
.ud-av{flex:none;width:38px;height:38px;border-radius:50%;background:#2563eb;color:#ffffff;display:flex;align-items:center;justify-content:center;font-weight:600}
.ud-n{font-weight:600;color:#ffffff;line-height:1.2}
.ud-r{font-size:.78rem;color:#9fb8e4;text-transform:capitalize}
</style>"""


def login_left_html() -> str:
    points = ["Every report is checked before it goes live",
              "Conflicts between sources are flagged",
              "Every upload and approval is logged"]
    items = "".join(f"<li><span>&#10003;</span>{html.escape(p)}</li>" for p in points)
    return (f'<div class="lg-left">{ICON_SVG}<div class="lg-name">CampusIntel</div>'
            f'<div class="lg-tag">Placement data you can trust</div><ul class="lg-pts">{items}</ul>'
            '<div class="lg-lbl">SAMPLE PREVIEW</div><div class="lg-cards">'
            '<div class="lg-card"><b>154</b><span>Students placed</span></div>'
            '<div class="lg-card"><b>17.1 LPA</b><span>Typical package</span></div>'
            '<div class="lg-card"><b>3</b><span>Conflicts flagged</span></div></div></div>')


def user_card_html(username: str, role: str) -> str:
    initial = html.escape((username or "?")[:1].upper())
    return (f'<div class="ud-card"><div class="ud-av">{initial}</div><div>'
            f'<div class="ud-n">{html.escape(username)}</div>'
            f'<div class="ud-r">{html.escape(role)}</div></div></div>')


def require_login() -> dict:
    """Show the login page and stop until someone is signed in."""
    user = st.session_state.get("user")
    if user:
        return user

    st.markdown(LOGIN_CSS, unsafe_allow_html=True)
    try:
        left, right = st.columns([1.2, 1], gap="large", vertical_alignment="center")
    except TypeError:                        # older Streamlit
        left, right = st.columns([1.2, 1], gap="large")

    with left:
        st.markdown(login_left_html(), unsafe_allow_html=True)

    with right:
        try:
            card = st.container(border=True, key="login_card")
        except TypeError:
            card = st.container(border=True)
        with card:
            st.markdown('<div class="lg-ft">Welcome back</div>'
                        '<div class="lg-fs">Sign in to your CampusIntel account</div>',
                        unsafe_allow_html=True)
            try:
                form = st.form("login", border=False)
            except TypeError:
                form = st.form("login")
            with form:
                username = st.text_input("Username", placeholder="Enter your username")
                password = st.text_input("Password", type="password",
                                         placeholder="Enter your password")
                submitted = st.form_submit_button("Sign in", type="primary")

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

            st.caption("No account yet? Ask an admin to create one for you. "
                       "This is a demo project, and some of the data is synthetic.")

    st.stop()


def sidebar_user_box(user: dict) -> None:
    """User card and Log out button, pinned to the bottom of the sidebar."""
    st.sidebar.markdown(DOCK_CSS, unsafe_allow_html=True)
    try:
        dock = st.sidebar.container(key="user_dock")
    except TypeError:
        dock = st.sidebar.container()
    with dock:
        st.markdown(user_card_html(user["username"], user["role"]), unsafe_allow_html=True)
        if st.button("Log out", icon=":material/logout:", key="logout_btn"):
            with SessionLocal() as session:
                log_logout(session, user["username"])
            st.session_state.clear()
            st.rerun()