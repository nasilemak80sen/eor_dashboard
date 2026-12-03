"""Primary top navigation and secondary sidebar status for EOR Atlas.

Navigation is grouped by intent instead of one flat row of nine buttons:

* Work      - daily decision workflow (Overview, Candidates, Screening, Hybrid)
* Knowledge - reference material (Insights, Historical, Challenges, R&D)
* Admin     - platform governance (System)

The active page is stored in ``st.session_state["atlas_page"]`` (unchanged, so
existing hand-offs between pages keep working) and mirrored to the ``?page=``
query parameter so a page can be bookmarked, shared and survives a refresh.
"""

from __future__ import annotations

from dataclasses import dataclass

import streamlit as st

PAGE_STATE_KEY = "atlas_page"
LAST_IN_GROUP_KEY = "atlas_last_page_in_group"
SYSTEM_STATE_KEY = "atlas_system_state"
QUERY_PARAM = "page"
DEFAULT_PAGE = "overview"


@dataclass(frozen=True)
class NavItem:
    key: str
    label: str
    icon: str


@dataclass(frozen=True)
class NavGroup:
    key: str
    label: str
    icon: str
    hint: str
    items: tuple[NavItem, ...]


NAV_GROUPS: tuple[NavGroup, ...] = (
    NavGroup(
        "work",
        "Work",
        "🧭",
        "Discover candidates, screen reservoirs and make decisions",
        (
            NavItem("overview", "Overview", "🏠"),
            NavItem("candidates", "Candidates", "🎯"),
            NavItem("screening", "Screening", "🔍"),
            NavItem("intelligence", "Hybrid", "🧠"),
        ),
    ),
    NavGroup(
        "knowledge",
        "Knowledge",
        "📚",
        "Insights, historical studies, lessons and laboratory evidence",
        (
            NavItem("insights", "Insights", "📊"),
            NavItem("historical", "Historical", "📚"),
            NavItem("challenges", "Challenges", "⚠️"),
            NavItem("ceor", "R&D", "🧪"),
        ),
    ),
    NavGroup(
        "admin",
        "Admin",
        "⚙️",
        "Application health, workbook and model configuration",
        (NavItem("system", "System", "⚙"),),
    ),
)

# Flat tuple kept for backwards compatibility with earlier callers.
NAV_ITEMS: tuple[NavItem, ...] = tuple(item for group in NAV_GROUPS for item in group.items)
VALID_PAGES = frozenset(item.key for item in NAV_ITEMS)


def group_for(page: str) -> NavGroup:
    """Return the navigation group that owns ``page`` (defaults to Work)."""
    for group in NAV_GROUPS:
        if any(item.key == page for item in group.items):
            return group
    return NAV_GROUPS[0]


def resolve_current_page() -> str:
    """Resolve the active page from session state, then ``?page=``, then default.

    The query parameter is kept in sync so the URL always reflects the page.
    """
    current = st.session_state.get(PAGE_STATE_KEY)
    if current not in VALID_PAGES:
        requested = st.query_params.get(QUERY_PARAM)
        current = requested if requested in VALID_PAGES else DEFAULT_PAGE
    st.session_state[PAGE_STATE_KEY] = current
    if st.query_params.get(QUERY_PARAM) != current:
        st.query_params[QUERY_PARAM] = current
    return current


def _go(page: str) -> None:
    """Button callback: switch page and remember it for its group."""
    st.session_state[PAGE_STATE_KEY] = page
    remembered = dict(st.session_state.get(LAST_IN_GROUP_KEY) or {})
    remembered[group_for(page).key] = page
    st.session_state[LAST_IN_GROUP_KEY] = remembered
    st.query_params[QUERY_PARAM] = page


def _group_target(group: NavGroup) -> str:
    remembered = (st.session_state.get(LAST_IN_GROUP_KEY) or {}).get(group.key)
    if remembered and any(item.key == remembered for item in group.items):
        return remembered
    return group.items[0].key


def _brand_html() -> str:
    return (
        '<div class="atlas-nav-brand">'
        '<div class="atlas-nav-mark">EA</div>'
        '<div><div class="atlas-nav-title">EOR ATLAS</div>'
        '<div class="atlas-nav-sub">PETRONAS Reservoir Engineering · ScreenTool v3</div></div>'
        "</div>"
    )


def _status_chips_html(state: dict[str, bool]) -> str:
    chips = []
    for label, ready in (("Excel Gate", bool(state.get("workbook"))), ("CatBoost", bool(state.get("model")))):
        css = "ok" if ready else "check"
        chips.append(f'<span class="atlas-chip {css}"><i></i>{label}</span>')
    return f'<div class="atlas-nav-status">{"".join(chips)}</div>'


def render_top_nav() -> str:
    """Render grouped primary navigation and return the active page key."""
    current = resolve_current_page()
    active_group = group_for(current)
    state = st.session_state.get(SYSTEM_STATE_KEY) or {}

    with st.container(key="atlas_nav"):
        with st.container(key="atlas_nav_groups"):
            cols = st.columns([2.8, 1.05, 1.05, 1.05, 2.2])
            with cols[0]:
                st.markdown(_brand_html(), unsafe_allow_html=True)
            for col, group in zip(cols[1:4], NAV_GROUPS):
                with col:
                    st.button(
                        f"{group.icon}  {group.label}",
                        key=f"nav_group_{group.key}",
                        use_container_width=True,
                        type="primary" if group.key == active_group.key else "secondary",
                        help=group.hint,
                        on_click=_go,
                        args=(_group_target(group),),
                    )
            with cols[4]:
                st.markdown(_status_chips_html(state), unsafe_allow_html=True)

        with st.container(key="atlas_nav_pages"):
            items = active_group.items
            widths = [1.0] * len(items) + [max(5.0 - len(items), 1.0)]
            page_cols = st.columns(widths)
            for col, item in zip(page_cols, items):
                with col:
                    st.button(
                        f"{item.icon}  {item.label}",
                        key=f"nav_page_{item.key}",
                        use_container_width=True,
                        type="primary" if item.key == current else "secondary",
                        on_click=_go,
                        args=(item.key,),
                    )
    return current


def _status_state(*, workbook: bool, model: bool) -> list[tuple[str, str, str]]:
    if workbook and model:
        return [("Excel Gate", "READY", "status-ok"), ("CatBoost", "READY", "status-ok"), ("Decision Fusion", "READY", "status-ok")]
    if workbook or model:
        return [("Excel Gate", "READY" if workbook else "CHECK", "status-ok" if workbook else "status-check"), ("CatBoost", "READY" if model else "CHECK", "status-ok" if model else "status-check"), ("Decision Fusion", "CHECK", "status-check")]
    return [("Excel Gate", "CHECK", "status-check"), ("CatBoost", "CHECK", "status-check"), ("Decision Fusion", "MISSING", "status-warning")]


def render_sidebar(*, system_state: dict[str, bool] | None = None) -> None:
    """Keep the sidebar as a secondary system/status panel only."""
    state = system_state or {}
    status_rows = _status_state(workbook=bool(state.get("workbook")), model=bool(state.get("model")))

    st.sidebar.markdown(
        """
        <div class="atlas-brand">
            <div class="atlas-brand-mark">EA</div>
            <div>
                <div class="atlas-brand-title">EOR ATLAS</div>
                <div class="atlas-brand-subtitle">Reservoir Engineering Decision Support</div>
            </div>
        </div>
        <div class="nav-section-label">SYSTEM STATUS</div>
        """,
        unsafe_allow_html=True,
    )

    for label, status_text, status_class in status_rows:
        st.sidebar.markdown(
            f'<div class="sidebar-status-row"><span>{label}</span><span class="{status_class}">{status_text}</span></div>',
            unsafe_allow_html=True,
        )

    st.sidebar.caption("Secondary panel • system status and diagnostics")


def render_sidebar_status(*, system_state: dict[str, bool] | None = None) -> None:
    """Compatibility alias for legacy callers."""
    render_sidebar(system_state=system_state)
