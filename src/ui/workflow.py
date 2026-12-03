"""Layout helpers for workflow pages (Screening, Hybrid Intelligence, Candidates).

Presentation only: these helpers never touch engineering, ML or data logic.
"""

from __future__ import annotations

from html import escape
from typing import Iterable

import streamlit as st

from ui.components import insight_cards


def how_it_works(items: Iterable[tuple[str, str, str]], title: str = "How this page works") -> None:
    """Show explanatory cards on demand instead of pushing content down the page."""
    with st.expander(f"ℹ️  {title}", expanded=False):
        insight_cards(list(items))


def workflow_stepper(steps: Iterable[tuple[str, str]], active: int) -> None:
    """Render a compact progress indicator.

    ``steps`` is a sequence of ``(label, caption)``. Steps before ``active`` are
    shown as done, the step at ``active`` as current, later steps as pending.
    """
    parts: list[str] = []
    for index, (label, caption) in enumerate(steps):
        state = "done" if index < active else "active" if index == active else "todo"
        mark = "✓" if state == "done" else str(index + 1)
        parts.append(
            f'<div class="wf-step {state}"><span class="wf-dot">{mark}</span>'
            f'<span class="wf-text"><span class="wf-label">{escape(label)}</span>'
            f'<span class="wf-caption">{escape(caption)}</span></span></div>'
        )
    st.markdown(f'<div class="wf-stepper">{"".join(parts)}</div>', unsafe_allow_html=True)


def scroll_to_top() -> None:
    """Bring the freshly produced result into view after a submit-driven rerun."""
    try:
        import streamlit.components.v1 as components

        components.html(
            """
            <script>
            try {
              const doc = window.parent.document;
              const main = doc.querySelector('[data-testid="stMain"]')
                || doc.querySelector('section.main')
                || doc.documentElement;
              main.scrollTo({ top: 0, behavior: 'smooth' });
            } catch (e) {}
            </script>
            """,
            height=0,
        )
    except Exception:
        pass
