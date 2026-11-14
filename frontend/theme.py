import html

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

CSS = """<style>
div.block-container{padding-top:2rem}
[data-testid="stVerticalBlockBorderWrapper"]{background:#ffffff;border-radius:16px}
.ci-hero{background:#0f2747;border-radius:16px;padding:22px 26px;display:flex;justify-content:space-between;align-items:center;gap:16px;margin-bottom:18px;animation:ci-fade .5s ease}
.ci-title{font-family:Georgia,'Times New Roman',serif;font-size:2rem;line-height:1.2;color:#ffffff}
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
@keyframes ci-fade{from{opacity:0;transform:translateY(6px)}to{opacity:1;transform:none}}
</style>"""


