import html
from pathlib import Path

import streamlit as st

NAVY = "#0f2747"
BLUE = "#2563eb"
INDIGO = "#4f46e5"
CYAN = "#0e7490"
SLATE = "#334155"
RED = "#dc2626"
AMBER = "#f59e0b"
LIGHT_BLUE = "#93b4f5"
COLORWAY = [BLUE, INDIGO, CYAN, LIGHT_BLUE, "#94a3b8"]

# ---------- brand assets ----------
ICON_SVG = (
    '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 48 48" width="48" height="48">'
    '<rect width="48" height="48" rx="12" fill="#2563eb"/>'
    '<rect x="11" y="26" width="7" height="12" rx="2" fill="#ffffff"/>'
    '<rect x="21" y="18" width="7" height="20" rx="2" fill="#ffffff"/>'
    '<rect x="31" y="10" width="7" height="28" rx="2" fill="#93b4f5"/></svg>'
)
LOGO_SVG = (
    '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 230 48" width="230" height="48">'
    '<rect width="48" height="48" rx="12" fill="#2563eb"/>'
    '<rect x="11" y="26" width="7" height="12" rx="2" fill="#ffffff"/>'
    '<rect x="21" y="18" width="7" height="20" rx="2" fill="#ffffff"/>'
    '<rect x="31" y="10" width="7" height="28" rx="2" fill="#93b4f5"/>'
    '<text x="62" y="33" font-family="Georgia, Times New Roman, serif" font-size="26" '
    'fill="#ffffff">CampusIntel</text></svg>'
)
ASSETS = Path(__file__).resolve().parent / "assets"

CSS = """<style>
div.block-container{padding-top:2rem}
[data-testid="stVerticalBlockBorderWrapper"]{background:#ffffff;border-radius:16px}
.ci-hero{background:#0f2747;border-radius:16px;padding:20px 26px;display:flex;justify-content:space-between;align-items:center;gap:16px;flex-wrap:wrap;margin-bottom:18px;animation:ci-fade .5s ease}
.ci-brandrow{display:flex;align-items:center;gap:16px}
.ci-brandrow svg{flex:none;width:52px;height:52px}
.ci-eyebrow{font-size:.8rem;font-weight:600;letter-spacing:.06em;color:#7aa5ff}
.ci-title{font-family:Georgia,'Times New Roman',serif;font-size:1.9rem;line-height:1.2;color:#ffffff}
.ci-sub{color:#b6c4dd;margin-top:4px}
.ci-chips{display:flex;gap:8px;flex-wrap:wrap;justify-content:flex-end}
.ci-chip{background:#2563eb;color:#ffffff;padding:4px 12px;border-radius:999px;font-size:.85rem;white-space:nowrap}
.ci-chip.soft{background:rgba(255,255,255,.14)}
.ci-kpis{display:grid;grid-template-columns:repeat(auto-fit,minmax(190px,1fr));gap:14px;margin-bottom:18px}
.ci-kpi{border-radius:16px;padding:16px 18px;color:#ffffff;transition:transform .15s ease,box-shadow .15s ease;animation:ci-fade .5s ease}
.ci-kpi:hover{transform:translateY(-3px);box-shadow:0 8px 18px rgba(15,39,71,.18)}
.ci-kpi .l{font-size:.85rem;opacity:.9}
.ci-kpi .v{font-family:Georgia,'Times New Roman',serif;font-size:2rem;line-height:1.25}
.ci-kpi .s{font-size:.8rem;opacity:.85}
.ci-user{display:flex;align-items:center;gap:10px;padding:8px 2px}
.ci-av{width:36px;height:36px;border-radius:50%;background:#2563eb;color:#ffffff;display:flex;align-items:center;justify-content:center;font-weight:600}
.ci-un{font-weight:600;line-height:1.2}
.ci-ur{font-size:.8rem;opacity:.75}
.ci-login-panel{background:#0f2747;border-radius:20px;padding:34px 32px;min-height:440px;display:flex;flex-direction:column;justify-content:center;animation:ci-fade .5s ease}
.ci-login-panel svg{width:64px;height:64px}
.ci-login-name{font-family:Georgia,'Times New Roman',serif;font-size:2.6rem;line-height:1.15;color:#ffffff;margin-top:14px}
.ci-login-tag{color:#b6c4dd;font-size:1.1rem;margin:4px 0 22px}
.ci-login-panel ul{list-style:none;margin:0;padding:0}
.ci-login-panel li{color:#e6edf8;padding:7px 0 7px 26px;position:relative}
.ci-login-panel li::before{content:"";position:absolute;left:0;top:14px;width:10px;height:10px;border-radius:50%;background:#2563eb;box-shadow:0 0 0 4px rgba(37,99,235,.25)}
.ci-form-title{font-family:Georgia,'Times New Roman',serif;font-size:1.7rem;color:#0f1b2d;margin-bottom:2px}
.ci-form-sub{color:#64748b;margin-bottom:10px}
[data-testid="stFormSubmitButton"] button{width:100%}
@keyframes ci-fade{from{opacity:0;transform:translateY(6px)}to{opacity:1;transform:none}}
</style>"""

LOGIN_CSS = """<style>
[data-testid="stSidebar"],[data-testid="stSidebarCollapsedControl"]{display:none}
div.block-container{padding-top:8vh;max-width:1050px}
</style>"""


