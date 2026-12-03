"""Small layout helpers for the decision workflow pages.

Presentation only: nothing here touches engineering, ML or data logic.
"""

from __future__ import annotations

from typing import Iterable

import streamlit as st

from ui.components import insight_cards


def how_it_works(items: Iterable[tuple[str, str, str]], title: str = "How this page works") -> None:
    """Show explanatory cards on demand instead of pushing content down the page."""
    with st.expander(f"ℹ️  {title}", expanded=False):
        insight_cards(list(items))


def scroll_to_top() -> None:
    """Bring a freshly produced result into view after a form submit.

    Best effort: failure to scroll must never break the page.
    """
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
