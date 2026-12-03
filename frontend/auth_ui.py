import html

import streamlit as st

from frontend.theme import ICON_SVG
from pipeline.auth import authenticate, is_locked_out, log_logout
from pipeline.db import SessionLocal

LOGIN_CSS = """<style>
.stApp{background:#0f2747}
header[data-testid="stHeader"],[data-testid="stToolbar"],[data-testid="stSidebar"],
[data-testid="stSidebarCollapsedControl"]{display:none}
div.block-container,[data-testid="stMainBlockContainer"]{max-width:100% !important;padding:0 !important}
[data-testid="stMainBlockContainer"]>[data-testid="stVerticalBlock"]{gap:0 !important}
[data-testid="stMainBlockContainer"]>[data-testid="stVerticalBlock"]>[data-testid="stElementContainer"]:first-child,
[data-testid="stMainBlockContainer"]>[data-testid="stVerticalBlock"]>[data-testid="element-container"]:first-child{display:none}

.st-key-login_shell{min-height:100vh;min-height:100dvh}
.st-key-login_shell,.st-key-login_shell>[data-testid="stVerticalBlock"]{gap:0}
.st-key-login_shell [data-testid="stHorizontalBlock"]{gap:0 !important;min-height:100vh;min-height:100dvh;align-items:stretch}
.st-key-login_shell [data-testid="stColumn"],.st-key-login_shell [data-testid="column"]{min-height:100vh;min-height:100dvh}

.st-key-login_left{background:#0f2747;min-height:100vh;min-height:100dvh;
  padding:2rem clamp(1.5rem,6vw,5rem);justify-content:center}
.st-key-login_left>*{width:100%;max-width:480px;margin-left:auto;margin-right:auto}
.lb{display:flex;align-items:center;gap:14px;margin-bottom:2.8rem}
.lb svg{width:52px;height:52px}
.lb span{font-family:Georgia,'Times New Roman',serif;font-size:1.75rem;color:#ffffff}
.lh{font-family:Georgia,'Times New Roman',serif;font-size:3.4rem;color:#ffffff;line-height:1.1}
.ls{color:#9fb8e4;font-size:1.2rem;margin:8px 0 1.8rem}
.lf{margin-top:1.6rem;color:#7f93b3;font-size:.95rem;line-height:1.5}

.st-key-login_left [data-testid="stWidgetLabel"] p{color:#c9d8f2;font-weight:600;font-size:1.1rem}
.st-key-login_left [data-baseweb="input"],.st-key-login_left [data-baseweb="base-input"]{
  background:rgba(255,255,255,.07);border-radius:12px}
.st-key-login_left [data-baseweb="input"]{border:1px solid #2c4a78}
.st-key-login_left [data-baseweb="input"]:focus-within{border-color:#60a5fa;box-shadow:0 0 0 3px rgba(96,165,250,.25)}
.st-key-login_left input{background:transparent;color:#ffffff;caret-color:#ffffff;font-size:1.1rem;
  padding-top:1rem;padding-bottom:1rem}
.st-key-login_left input::placeholder{color:#7f93b3}
.st-key-login_left [data-baseweb="input"] svg{fill:#9fb8e4}
[data-testid="InputInstructions"]{display:none}
.st-key-login_left .stButton,.st-key-login_left [data-testid="stFormSubmitButton"],
.st-key-login_left [data-testid="stFormSubmitButton"]>div,.st-key-login_left button{width:100% !important}
.st-key-login_left [data-testid="stFormSubmitButton"] button{min-height:58px;border-radius:12px;
  font-weight:600;font-size:1.15rem;border:0;background:#2563eb;color:#ffffff;margin-top:.8rem}
.st-key-login_left [data-testid="stFormSubmitButton"] button:hover{background:#3b82f6}

.st-key-login_right{background:linear-gradient(145deg,#2563eb 0%,#4f46e5 100%);
  min-height:100vh;min-height:100dvh;padding:2rem;position:relative;overflow:hidden;
  justify-content:center;align-items:center}
.st-key-login_right::before{content:"";position:absolute;width:420px;height:420px;border-radius:50%;
  background:rgba(255,255,255,.10);top:-140px;right:-120px}
.st-key-login_right::after{content:"";position:absolute;width:320px;height:320px;border-radius:50%;
  background:rgba(255,255,255,.08);bottom:-110px;left:-90px}
.st-key-login_right>*{position:relative;z-index:1;width:100%}
.rt{text-align:center;color:#ffffff;width:100%}
.rt-hi{font-size:1.6rem;opacity:.9}
.rt-name{font-family:Georgia,'Times New Roman',serif;font-size:clamp(2.8rem,5vw,4.2rem);line-height:1.1}
.rt-tag{font-size:1.15rem;opacity:.85;margin:8px 0 1.8rem}
.rt svg{width:100%;max-width:min(560px,85%);height:auto}

@media (max-width:800px){.st-key-login_right{display:none}.st-key-login_left{padding:2rem 1.6rem}}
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

ILLUSTRATION = (
    '<svg viewBox="0 0 420 300" xmlns="http://www.w3.org/2000/svg">'
    '<ellipse cx="210" cy="284" rx="160" ry="8" fill="#0f2747" opacity=".25"/>'
    # floating stat card
    '<rect x="24" y="52" width="112" height="46" rx="10" fill="#ffffff"/>'
    '<text x="38" y="73" font-family="Georgia,serif" font-size="16" fill="#0f2747">17.1 LPA</text>'
    '<text x="38" y="90" font-family="sans-serif" font-size="10" fill="#64748b">Typical package</text>'
    # dashboard card
    '<rect x="120" y="112" width="190" height="168" rx="14" fill="#ffffff"/>'
    '<rect x="138" y="128" width="72" height="10" rx="5" fill="#2563eb"/>'
    '<rect x="138" y="148" width="130" height="6" rx="3" fill="#dbe4f5"/>'
    '<rect x="138" y="162" width="104" height="6" rx="3" fill="#dbe4f5"/>'
    '<rect x="142" y="226" width="22" height="32" rx="3" fill="#93b4f5"/>'
    '<rect x="172" y="206" width="22" height="52" rx="3" fill="#93b4f5"/>'
    '<rect x="202" y="216" width="22" height="42" rx="3" fill="#93b4f5"/>'
    '<rect x="232" y="190" width="22" height="68" rx="3" fill="#2563eb"/>'
    '<rect x="132" y="258" width="130" height="3" rx="1.5" fill="#cbd5e1"/>'
    # check badge
    '<circle cx="296" cy="126" r="20" fill="#0e7490"/>'
    '<path d="M287 126 l7 7 l13 -14" fill="none" stroke="#ffffff" stroke-width="4" '
    'stroke-linecap="round" stroke-linejoin="round"/>'
    # magnifier
    '<circle cx="282" cy="218" r="30" fill="#ffffff" fill-opacity=".35" stroke="#0f2747" stroke-width="8"/>'
    '<line x1="304" y1="240" x2="330" y2="266" stroke="#0f2747" stroke-width="10" stroke-linecap="round"/>'
    # standing person
    '<rect x="60" y="214" width="11" height="62" rx="4" fill="#0f2747"/>'
    '<rect x="77" y="214" width="11" height="62" rx="4" fill="#0f2747"/>'
    '<rect x="54" y="148" width="40" height="72" rx="13" fill="#ffffff"/>'
    '<line x1="90" y1="166" x2="110" y2="190" stroke="#ffffff" stroke-width="9" stroke-linecap="round"/>'
    '<rect x="106" y="184" width="9" height="15" rx="2" fill="#0f2747"/>'
    '<circle cx="74" cy="132" r="15" fill="#f2c4a0"/>'
    '<path d="M59 130 a15 15 0 0 1 30 0 a15 9 0 0 0 -30 0z" fill="#0f2747"/>'
    # seated person with laptop
    '<rect x="230" y="104" width="12" height="8" rx="3" fill="#0f2747"/>'
    '<rect x="206" y="100" width="38" height="12" rx="5" fill="#1e293b"/>'
    '<rect x="206" y="100" width="11" height="34" rx="5" fill="#1e293b"/>'
    '<rect x="236" y="56" width="36" height="52" rx="12" fill="#0f2747"/>'
    '<line x1="266" y1="76" x2="284" y2="92" stroke="#0f2747" stroke-width="9" stroke-linecap="round"/>'
    '<polygon points="270,102 275,80 308,80 308,102" fill="#e2e8f0"/>'
    '<rect x="266" y="102" width="46" height="6" rx="3" fill="#cbd5e1"/>'
    '<circle cx="254" cy="42" r="14" fill="#e8b48f"/>'
    '<path d="M240 40 a14 14 0 0 1 28 0 a14 8 0 0 0 -28 0z" fill="#1e293b"/>'
    # plant
    '<ellipse cx="350" cy="236" rx="9" ry="26" transform="rotate(-22 350 236)" fill="#93b4f5"/>'
    '<ellipse cx="368" cy="238" rx="9" ry="24" transform="rotate(20 368 238)" fill="#bfdbfe"/>'
    '<ellipse cx="359" cy="230" rx="8" ry="28" fill="#60a5fa"/>'
    '<rect x="344" y="256" width="30" height="26" rx="5" fill="#0f2747"/>'
    '</svg>'
)


def login_head_html() -> str:
    return (f'<div class="lb">{ICON_SVG}<span>CampusIntel</span></div>'
            '<div class="lh">Login</div><div class="ls">Enter your account details</div>')


def login_art_html() -> str:
    return ('<div class="rt"><div class="rt-hi">Welcome to</div>'
            '<div class="rt-name">CampusIntel</div>'
            '<div class="rt-tag">Placement data you can trust</div>'
            f'{ILLUSTRATION}</div>')


def user_card_html(username: str, role: str) -> str:
    initial = html.escape((username or "?")[:1].upper())
    return (f'<div class="ud-card"><div class="ud-av">{initial}</div><div>'
            f'<div class="ud-n">{html.escape(username)}</div>'
            f'<div class="ud-r">{html.escape(role)}</div></div></div>')


def _keyed(key: str):
    """A container with a CSS class we can style (needs a recent Streamlit)."""
    try:
        return st.container(key=key)
    except TypeError:
        return st.container()


def _submit(label: str):
    """Full-width submit button, on old and new Streamlit versions."""
    try:
        return st.form_submit_button(label, type="primary", width="stretch")
    except TypeError:
        return st.form_submit_button(label, type="primary", use_container_width=True)


def require_login() -> dict:
    """Show the full-screen login page and stop until someone is signed in."""
    user = st.session_state.get("user")
    if user:
        return user

    st.markdown(LOGIN_CSS, unsafe_allow_html=True)

    with _keyed("login_shell"):
        left, right = st.columns([1, 1.1], gap="small")

        with left:
            with _keyed("login_left"):
                st.markdown(login_head_html(), unsafe_allow_html=True)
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

                st.markdown('<div class="lf">No account? Ask an admin to create one. '
                            'Demo project with some synthetic data.</div>',
                            unsafe_allow_html=True)

        with right:
            with _keyed("login_right"):
                st.markdown(login_art_html(), unsafe_allow_html=True)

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