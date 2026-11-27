import html

import streamlit as st

from frontend.theme import ICON_SVG
from pipeline.auth import MAX_FAILED_LOGINS, authenticate, is_locked_out, log_logout
from pipeline.db import SessionLocal

LOGIN_CSS = """<style>
.stApp{background:
  radial-gradient(circle at 12% 18%,rgba(96,165,250,.38),transparent 38%),
  radial-gradient(circle at 88% 82%,rgba(99,102,241,.40),transparent 42%),
  linear-gradient(135deg,#0b1f3d 0%,#123a78 55%,#1d4ed8 100%)}
header[data-testid="stHeader"]{background:transparent}
[data-testid="stSidebar"],[data-testid="stSidebarCollapsedControl"]{display:none}
div.block-container{max-width:1100px;padding-top:9vh}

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

/* the sign-in card: a plain keyed container that we style ourselves */
.st-key-login_card{background:#ffffff;border-radius:22px;padding:2.4rem 2.2rem 1.7rem;
  box-shadow:0 30px 70px rgba(3,10,28,.5);position:relative;overflow:hidden;animation:lg-fade .6s ease}
.st-key-login_card::before{content:"";position:absolute;left:0;right:0;top:0;height:5px;
  background:linear-gradient(90deg,#2563eb,#6366f1)}
.lg-ico{width:48px;height:48px;border-radius:14px;background:#e8efff;color:#2563eb;
  display:flex;align-items:center;justify-content:center;margin-bottom:12px}
.lg-ico svg{width:24px;height:24px}
.lg-ft{font-family:Georgia,'Times New Roman',serif;font-size:1.9rem;color:#0f1b2d;line-height:1.2}
.lg-fs{color:#64748b;margin:4px 0 6px}
.st-key-login_card [data-testid="stWidgetLabel"] p{color:#334155;font-weight:600;font-size:.9rem}
.st-key-login_card [data-baseweb="input"]{background:#f1f5f9;border:1px solid #d5deee;border-radius:10px}
.st-key-login_card [data-baseweb="input"]:focus-within{border-color:#2563eb;box-shadow:0 0 0 3px rgba(37,99,235,.18)}
.st-key-login_card input{background:transparent;color:#0f1b2d;padding-top:.7rem;padding-bottom:.7rem}
.st-key-login_card .stButton,.st-key-login_card [data-testid="stFormSubmitButton"],
.st-key-login_card [data-testid="stFormSubmitButton"]>div,.st-key-login_card button{width:100% !important}
.st-key-login_card [data-testid="stFormSubmitButton"] button{min-height:48px;border-radius:10px;
  font-weight:600;font-size:1rem;border:0;background:linear-gradient(90deg,#2563eb,#4f46e5);color:#ffffff}
.st-key-login_card [data-testid="stFormSubmitButton"] button:hover{filter:brightness(1.08)}
.lg-note{display:flex;gap:8px;align-items:flex-start;margin-top:6px;padding-top:12px;
  border-top:1px solid #e5eaf3;color:#64748b;font-size:.82rem;line-height:1.4}
.lg-note b{color:#334155}

@keyframes lg-fade{from{opacity:0;transform:translateY(8px)}to{opacity:1;transform:none}}
@keyframes lg-float{0%,100%{transform:translateY(0)}50%{transform:translateY(-5px)}}
@media (max-width:700px){.lg-cards,.lg-lbl{display:none}.st-key-login_card{padding:1.8rem 1.4rem 1.3rem}}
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

LOCK_SVG = ('<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" '
            'stroke-linecap="round" stroke-linejoin="round"><rect x="4" y="11" width="16" '
            'height="10" rx="2"/><path d="M8 11V7a4 4 0 0 1 8 0v4"/></svg>')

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


def login_card_head_html() -> str:
    return (f'<div class="lg-ico">{LOCK_SVG}</div><div class="lg-ft">Welcome back</div>'
            '<div class="lg-fs">Sign in to your CampusIntel account</div>')


def login_note_html() -> str:
    return ('<div class="lg-note"><div><b>Secure sign-in.</b> Accounts lock for a few minutes '
            f'after {MAX_FAILED_LOGINS} failed attempts. No account yet? Ask an admin to create '
            'one. This is a demo project, and some of the data is synthetic.</div></div>')


def user_card_html(username: str, role: str) -> str:
    initial = html.escape((username or "?")[:1].upper())
    return (f'<div class="ud-card"><div class="ud-av">{initial}</div><div>'
            f'<div class="ud-n">{html.escape(username)}</div>'
            f'<div class="ud-r">{html.escape(role)}</div></div></div>')


def _submit(label: str):
    """Full-width submit button, on old and new Streamlit versions."""
    try:
        return st.form_submit_button(label, type="primary", width="stretch")
    except TypeError:
        return st.form_submit_button(label, type="primary", use_container_width=True)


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
            card = st.container(key="login_card")
        except TypeError:
            card = st.container(border=True)
        with card:
            st.markdown(login_card_head_html(), unsafe_allow_html=True)
            try:
                form = st.form("login", border=False)
            except TypeError:
                form = st.form("login")
            with form:
                username = st.text_input("Username", placeholder="Enter your username")
                password = st.text_input("Password", type="password",
                                         placeholder="Enter your password")
                submitted = _submit("Sign in")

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

            st.markdown(login_note_html(), unsafe_allow_html=True)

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