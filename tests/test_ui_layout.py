"""Layout regression tests: grouped navigation and result-first decision pages.

Presentation only. The engineering gate, CatBoost and persistence are replaced by
fakes, so these tests exercise how the pages are laid out and how state flows
between the form, the progress bar and the result - not the science.
"""

from __future__ import annotations

import logging
import sys
import types
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest
from streamlit.testing.v1.element_tree import Block

ROOT = Path(__file__).resolve().parents[1]
TIMEOUT = 60


def _source(*parts: str) -> str:
    return (ROOT.joinpath(*parts)).read_text(encoding="utf-8")


# --------------------------------------------------------------------------- #
# Navigation
# --------------------------------------------------------------------------- #

def test_navigation_groups_cover_every_page_exactly_once():
    from ui.navigation import NAV_GROUPS, NAV_ITEMS

    keys = [item.key for item in NAV_ITEMS]
    assert len(keys) == len(set(keys)) == 9
    assert {group.key for group in NAV_GROUPS} == {"work", "knowledge", "admin"}
    assert set(keys) == {
        "overview", "candidates", "screening", "intelligence",
        "insights", "historical", "challenges", "ceor", "system",
    }


def test_navigation_keeps_existing_labels():
    from ui.navigation import NAV_ITEMS

    labels = {item.key: item.label for item in NAV_ITEMS}
    assert labels["ceor"] == "R&D"
    assert labels["intelligence"] == "Hybrid"
    assert labels["historical"] == "Historical"


def test_navigation_wrapper_uses_keyed_containers_not_unclosed_html_divs():
    navigation = _source("src", "ui", "navigation.py")
    assert 'st.container(key="atlas_nav")' in navigation
    assert "atlas-top-nav-shell" not in navigation


def _query_param(at, key):
    """AppTest returns a str in newer Streamlit and a one-item list in older
    releases (e.g. 1.52), so normalise before comparing."""
    value = at.query_params[key]
    if isinstance(value, (list, tuple)):
        return value[0] if value else None
    return value


def _nav_app():
    import streamlit as st

    from ui.navigation import render_top_nav

    page = render_top_nav()
    st.write(f"PAGE:{page}")


def test_navigation_deep_link_invalid_page_and_group_switch():
    deep = AppTest.from_function(_nav_app, default_timeout=TIMEOUT)
    deep.query_params["page"] = "screening"
    deep.run()
    assert not deep.exception
    assert deep.session_state["atlas_page"] == "screening"

    invalid = AppTest.from_function(_nav_app, default_timeout=TIMEOUT)
    invalid.query_params["page"] = "does-not-exist"
    invalid.run()
    assert not invalid.exception
    assert invalid.session_state["atlas_page"] == "overview"

    # The URL always mirrors the page, so it can be bookmarked and shared.
    assert _query_param(invalid, "page") == "overview"

    knowledge = next(b for b in invalid.button if "Knowledge" in b.label)
    knowledge.click().run()
    assert not invalid.exception
    assert invalid.session_state["atlas_page"] == "insights"
    assert _query_param(invalid, "page") == "insights"

    rnd = next(b for b in invalid.button if "R&D" in b.label)
    rnd.click().run()
    assert invalid.session_state["atlas_page"] == "ceor"
    assert _query_param(invalid, "page") == "ceor"

    work = next(b for b in invalid.button if "Work" in b.label)
    work.click().run()
    assert invalid.session_state["atlas_page"] == "overview"


def test_page_buttons_in_the_active_group_only():
    at = AppTest.from_function(_nav_app, default_timeout=TIMEOUT)
    at.session_state["atlas_page"] = "intelligence"
    at.run()
    labels = [b.label for b in at.button]
    assert any("Screening" in label for label in labels)
    assert any("Hybrid" in label for label in labels)
    assert not any("R&D" in label for label in labels)


def test_pages_can_still_hand_off_by_setting_session_state():
    """Other pages navigate by writing st.session_state['atlas_page']."""
    at = AppTest.from_function(_nav_app, default_timeout=TIMEOUT)
    at.run()
    at.session_state["atlas_page"] = "candidates"
    at.run()
    assert at.session_state["atlas_page"] == "candidates"
    assert any("Candidates" in b.label for b in at.button)


# --------------------------------------------------------------------------- #
# Result-first decision pages
# --------------------------------------------------------------------------- #

@pytest.mark.parametrize("name", ["screening.py", "intelligence.py"])
def test_workflow_pages_show_results_without_hidden_tabs(name):
    source = _source("src", "pages_ui", name)
    assert "st.tabs(" not in source
    assert "st.rerun()" not in source
    assert "workflow_steps(" in source
    assert "progress_slot = st.container()" in source
    assert "result_slot = st.container()" in source
    # The result is rendered after the form has been processed.
    assert source.index("with result_slot:") > source.index("st.form_submit_button(")


def _screening_app():
    import streamlit as st

    from pages_ui import screening

    screening.render()


def _intelligence_app():
    import streamlit as st

    from pages_ui import intelligence

    intelligence.render({})


def _flatten(block):
    for child in block.children.values():
        if isinstance(child, Block):
            yield from _flatten(child)
        else:
            yield child


def _position(at, predicate):
    for index, element in enumerate(_flatten(at.main)):
        if predicate(element):
            return index
    return None


def _install_fake_backend(monkeypatch, *, fail: bool = False):
    """Fake engineering/ML backend so only the page layout is under test."""
    import streamlit as st

    from pages_ui import intelligence, screening

    app = types.ModuleType("app_2")
    app.logger = logging.getLogger("layout-test")

    class ExcelScreeningService:
        def screen(self, inputs, formation):
            if fail:
                raise RuntimeError("gate failed")
            return {"results": [{"EOR Technique": "WAG", "Score (%)": 80.0, "Status": "PASS"}]}

    app.ExcelScreeningService = ExcelScreeningService
    app.render_excel_screening_result = lambda result: st.markdown("SCREENING-RESULT-VIEW")

    hybrid = types.ModuleType("hybrid_app")

    def render_eor_input_form(prefix):
        value = st.number_input("Current So", value=0.5, key=f"{prefix}_so")
        return ({"so": value}, "Sandstone")

    def run_intelligence(services, inputs, formation):
        st.session_state["eor_intelligence_result"] = {
            "hybrid": {"recommendation": {"EOR Technique": "CO2", "Hybrid Score": 0.71}, "ranking": [1, 2]},
            "ml_available": True,
        }

    hybrid.render_eor_input_form = render_eor_input_form
    hybrid._run_intelligence_from_current_inputs = run_intelligence
    hybrid.render_eor_intelligence_result = lambda result: st.markdown("HYBRID-RESULT-VIEW")

    monkeypatch.setitem(sys.modules, "app_2", app)
    monkeypatch.setitem(sys.modules, "hybrid_app", hybrid)

    counter = {"n": 0}

    def fake_persist(*args, **kwargs):
        counter["n"] += 1
        return {"reference": f"RC-{counter['n']:03d}"}

    monkeypatch.setattr(screening, "persist_engineering_run", fake_persist)
    monkeypatch.setattr(intelligence, "persist_hybrid_run", fake_persist)
    return counter


def _submit(at, label_part):
    button = next(b for b in at.button if label_part in b.label)
    button.click().run()


def _markdown_contains(at, text):
    return any(text in str(m.value) for m in at.markdown)


@pytest.mark.parametrize(
    "app, run_label, result_marker, state_key, ref_key",
    [
        (_screening_app, "Run EOR Screening", "SCREENING-RESULT-VIEW", "excel_screening_result", "screening_last_run"),
        (_intelligence_app, "Run Hybrid Intelligence", "HYBRID-RESULT-VIEW", "eor_intelligence_result", "intelligence_last_run"),
    ],
)
def test_decision_page_flow_is_result_first(monkeypatch, app, run_label, result_marker, state_key, ref_key):
    counter = _install_fake_backend(monkeypatch)
    at = AppTest.from_function(app, default_timeout=TIMEOUT)

    # 1. Empty state: no tabs, a clear prompt, first step active, intro collapsed.
    at.run()
    assert not at.exception
    assert len(at.tabs) == 0
    assert any("No " in str(info.value) and "result yet" in str(info.value) for info in at.info)
    assert _markdown_contains(at, "atlas-workflow-step active")
    assert len(at.expander) == 1
    assert not _markdown_contains(at, result_marker)

    # 2. Submit once: the result appears ABOVE the form in the same run.
    _submit(at, run_label)
    assert not at.exception
    assert counter["n"] == 1
    assert at.session_state[state_key]
    assert at.session_state[ref_key]["reference"] == "RC-001"
    assert any("RC-001" in str(s.value) for s in at.success)
    result_at = _position(at, lambda e: result_marker in str(getattr(e, "value", "")))
    form_at = _position(at, lambda e: getattr(e, "label", "") and run_label in e.label)
    assert result_at is not None and form_at is not None
    assert result_at < form_at, "the result must sit above the reservoir form"
    assert _markdown_contains(at, "decision-summary-card")
    assert not any("result yet" in str(info.value) for info in at.info)

    # 3. A later rerun keeps the result and shows the saved report card.
    at.run()
    assert _markdown_contains(at, result_marker)
    assert not at.success  # the one-time banner is not repeated
    assert any("RC-001" in str(c.value) for c in at.caption)

    # 4. Submitting again creates a new report card.
    _submit(at, run_label)
    assert at.session_state[ref_key]["reference"] == "RC-002"

    # 5. Reset clears the result and returns to the empty state.
    reset = next(b for b in at.button if "Reset inputs" in b.label)
    reset.click().run()
    assert not at.exception
    assert state_key not in at.session_state
    assert any("result yet" in str(info.value) for info in at.info)
    assert not _markdown_contains(at, result_marker)


def test_screening_failure_shows_an_error_and_no_result(monkeypatch):
    _install_fake_backend(monkeypatch, fail=True)
    at = AppTest.from_function(_screening_app, default_timeout=TIMEOUT)
    at.run()
    _submit(at, "Run EOR Screening")
    assert not at.exception
    assert any("could not be completed" in str(e.value) for e in at.error)
    assert "excel_screening_result" not in at.session_state
    assert not _markdown_contains(at, "SCREENING-RESULT-VIEW")
