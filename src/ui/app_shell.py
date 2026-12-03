"""Application shell helpers for EOR Atlas."""

from __future__ import annotations

import streamlit as st

from ui.components import page_header
from ui.env_check import altair_environment_problem
from ui.navigation import SYSTEM_STATE_KEY, render_sidebar, render_top_nav
from ui.theme import inject_theme


_SHELL_CSS = """
<style>
/* ---- Page rhythm -------------------------------------------------------- */
.block-container { padding-top:3.2rem !important; }
.page-title { font-size:1.65rem !important; }
.page-subtitle { margin-bottom:.85rem !important; max-width:70rem; }
.status-strip > span:first-child { color:#344054 !important; }
.status-strip { background:#F6FBFA !important; }
.stTabs [role="tab"] { padding:.72rem 1rem; border-radius:10px 10px 0 0; }
.stTabs [role="tab"] p { font-weight:650; }
.stTabs [role="tab"][aria-selected="true"] { background:#EAF7F6; color:#0F4B4A; }
div[data-testid="stVerticalBlock"] > div:has(> div[data-testid="stHorizontalBlock"]) { min-width:0; }

/* ---- Grouped navigation card ------------------------------------------- */
.st-key-atlas_nav {
    background:#fff;
    border:1px solid #E4E7EC;
    border-radius:16px;
    padding:.7rem .9rem .75rem;
    margin:0 0 1.1rem;
    box-shadow:0 6px 18px rgba(16,24,40,.045);
    gap:.55rem;
}
.st-key-atlas_nav div[data-testid="stHorizontalBlock"] { align-items:center; gap:.55rem; }
.atlas-nav-brand { display:flex; align-items:center; gap:.7rem; }
.atlas-nav-mark {
    width:36px; height:36px; border-radius:10px; flex:none;
    background:linear-gradient(135deg,#00A19C,#BFD730);
    color:#fff; font-weight:700; font-size:.95rem;
    display:flex; align-items:center; justify-content:center;
}
.atlas-nav-title { font-size:.98rem; font-weight:700; letter-spacing:.03em; color:#12252D; line-height:1.1; }
.atlas-nav-sub { font-size:.68rem; color:#667085; margin-top:.15rem; }
.atlas-nav-status { display:flex; justify-content:flex-end; gap:.4rem; flex-wrap:wrap; }
.atlas-chip {
    display:inline-flex; align-items:center; gap:.35rem;
    padding:.25rem .6rem; border-radius:999px;
    border:1px solid #E4E7EC; background:#F9FAFB;
    font-size:.68rem; font-weight:650; color:#475467; white-space:nowrap;
}
.atlas-chip i { width:7px; height:7px; border-radius:50%; background:#98A2B3; display:inline-block; }
.atlas-chip.ok i { background:#12B76A; }
.atlas-chip.check i { background:#FDB924; }

/* Group row: segmented, bolder */
.st-key-atlas_nav_groups div[data-testid="stButton"] > button {
    min-height:2.35rem; border-radius:10px; font-size:.8rem; font-weight:700; white-space:nowrap;
}
.st-key-atlas_nav_groups div[data-testid="stButton"] > button[kind="secondary"] {
    background:#F9FAFB; color:#475467; border-color:#E4E7EC; box-shadow:none;
}
.st-key-atlas_nav_groups div[data-testid="stButton"] > button[kind="secondary"]:hover {
    background:#EEF2F4; color:#182230; border-color:#D0D5DD;
}

/* Page row: lighter underline-style tabs inside the active group */
.st-key-atlas_nav_pages { border-top:1px solid #EEF2F4; padding-top:.55rem; }
.st-key-atlas_nav_pages div[data-testid="stButton"] > button {
    min-height:2.3rem; border-radius:999px; font-size:.82rem; font-weight:650;
    white-space:nowrap; box-shadow:none;
}
.st-key-atlas_nav_pages div[data-testid="stButton"] > button[kind="secondary"] {
    background:#fff; color:#475467; border-color:#E4E7EC;
}
.st-key-atlas_nav_pages div[data-testid="stButton"] > button[kind="secondary"]:hover {
    background:#F9FAFB; color:#182230; border-color:#98A2B3;
}
.st-key-atlas_nav_pages div[data-testid="stButton"] > button[kind="primary"] {
    background:#EAF7F6; color:#0F4B4A; border-color:#8ED3CF; box-shadow:0 2px 6px rgba(0,161,156,.08);
}
.st-key-atlas_nav_pages div[data-testid="stButton"] > button[kind="primary"]:hover {
    background:#DFF4F2; color:#0F4B4A; border-color:#71C7C1;
}

/* ---- Workflow stepper (Screening / Hybrid) ----------------------------- */
.wf-stepper { display:flex; gap:.6rem; flex-wrap:wrap; margin:.1rem 0 1.1rem; }
.wf-step {
    flex:1 1 200px; display:flex; align-items:center; gap:.65rem;
    padding:.65rem .85rem; background:#fff; border:1px solid #E4E7EC; border-radius:14px; min-width:0;
}
.wf-dot {
    width:1.7rem; height:1.7rem; border-radius:50%; flex:none;
    display:inline-flex; align-items:center; justify-content:center;
    font-size:.78rem; font-weight:700; background:#EEF2F4; color:#667085;
}
.wf-text { display:flex; flex-direction:column; min-width:0; }
.wf-label { font-size:.84rem; font-weight:700; color:#162A32; }
.wf-caption { font-size:.72rem; color:#667085; overflow:hidden; text-overflow:ellipsis; white-space:nowrap; }
.wf-step.done .wf-dot { background:#00A19C; color:#fff; }
.wf-step.active { border-color:#8ED3CF; box-shadow:0 0 0 3px rgba(0,161,156,.10); }
.wf-step.active .wf-dot { background:#fff; color:#0F4B4A; border:2px solid #00A19C; }
.wf-step.todo .wf-label { color:#667085; }

@media(max-width:900px) {
    .page-title { font-size:1.4rem !important; }
    .page-subtitle { font-size:.86rem !important; }
    .block-container { padding-left:1rem !important; padding-right:1rem !important; }
    .atlas-nav-status { justify-content:flex-start; }
}
</style>
"""


def _render_environment_problem() -> None:
    """Explain a broken Python environment instead of cryptic chart errors."""
    problem = altair_environment_problem()
    if problem is None:
        return
    st.error(problem.summary, icon="⚠️")
    st.code(problem.command, language="bash")


def initialize_ui() -> None:
    """Apply the visual system before rendering page content."""
    inject_theme()
    st.markdown(_SHELL_CSS, unsafe_allow_html=True)
    _render_environment_problem()


def render_shell_header() -> None:
    """Brand and version now live inside the navigation card; nothing to render."""
    return None


def select_page(system_state: dict[str, bool]) -> str:
    """Render primary grouped navigation and keep sidebar secondary."""
    st.session_state[SYSTEM_STATE_KEY] = dict(system_state or {})
    render_sidebar(system_state=system_state)
    return render_top_nav()


def render_page_intro(kicker: str, title: str, subtitle: str) -> None:
    page_header(kicker, title, subtitle)
