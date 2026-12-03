from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def test_hybrid_app_direct_entrypoint_delegates_to_eor_atlas():
    source = (ROOT / "src" / "hybrid_app.py").read_text(encoding="utf-8")
    assert "from eor_atlas import main as atlas_main" in source
    assert "_app.render_executive_overview_section()" not in source
    assert "tabs = st.tabs(" not in source


def test_new_ui_entrypoint_exists():
    assert (ROOT / "src" / "eor_atlas.py").exists()


def test_theme_has_high_contrast_controls_and_metric_tiles():
    source = (ROOT / "src" / "ui" / "theme.py").read_text(encoding="utf-8")
    assert "background:#fff;color:#182230" in source
    assert '[data-testid="stMetric"]' in source
    assert "--atlas-text:#111827" in source
    assert ".exec-kpi-card" in source


def test_decision_pages_use_submit_driven_forms():
    screening = (ROOT / "src" / "pages_ui" / "screening.py").read_text(encoding="utf-8")
    intelligence = (ROOT / "src" / "pages_ui" / "intelligence.py").read_text(encoding="utf-8")
    assert 'st.form("screening_reservoir_form"' in screening
    assert "st.form_submit_button(" in screening
    assert 'st.form("hybrid_reservoir_form"' in intelligence
    assert "st.form_submit_button(" in intelligence


def test_application_services_are_cached_across_reruns():
    source = (ROOT / "src" / "eor_atlas.py").read_text(encoding="utf-8")
    assert "@st.cache_resource(show_spinner=False)" in source
    assert "def _safe_services()" in source


def test_top_navigation_uses_buttons_not_radio():
    navigation = (ROOT / "src" / "ui" / "navigation.py").read_text(encoding="utf-8")
    shell = (ROOT / "src" / "ui" / "app_shell.py").read_text(encoding="utf-8")
    assert "st.button(" in navigation
    assert "st.radio(" not in navigation
    assert "render_top_nav()" in shell


def test_sidebar_starts_collapsed():
    settings = (ROOT / "src" / "config" / "settings.py").read_text(encoding="utf-8")
    assert '"initial_sidebar_state": "collapsed"' in settings


# --- Layout regression tests (grouped navigation + result-first workflow pages) ---


def test_navigation_groups_cover_every_page_exactly_once():
    from ui.navigation import NAV_GROUPS, NAV_ITEMS

    keys = [item.key for item in NAV_ITEMS]
    assert len(keys) == len(set(keys)) == 9
    assert {group.key for group in NAV_GROUPS} == {"work", "knowledge", "admin"}
    assert set(keys) == {
        "overview", "candidates", "screening", "intelligence",
        "insights", "historical", "challenges", "ceor", "system",
    }


def test_navigation_wrapper_uses_keyed_containers_not_unclosed_html_divs():
    navigation = (ROOT / "src" / "ui" / "navigation.py").read_text(encoding="utf-8")
    assert 'st.container(key="atlas_nav")' in navigation
    assert "atlas-top-nav-shell" not in navigation


def test_workflow_pages_show_results_without_hidden_tabs():
    for name in ("screening.py", "intelligence.py"):
        source = (ROOT / "src" / "pages_ui" / name).read_text(encoding="utf-8")
        assert "st.tabs(" not in source
        assert "st.rerun()" in source
        assert "workflow_stepper(" in source


def test_navigation_deep_link_group_switch_and_invalid_page_fallback():
    from streamlit.testing.v1 import AppTest

    def app():
        from ui.navigation import render_top_nav

        page = render_top_nav()
        import streamlit as st

        st.write(f"PAGE:{page}")

    deep = AppTest.from_function(app)
    deep.query_params["page"] = "screening"
    deep.run()
    assert not deep.exception
    assert deep.session_state["atlas_page"] == "screening"

    invalid = AppTest.from_function(app)
    invalid.query_params["page"] = "does-not-exist"
    invalid.run()
    assert invalid.session_state["atlas_page"] == "overview"

    knowledge = next(b for b in invalid.button if "Knowledge" in b.label)
    knowledge.click().run()
    assert not invalid.exception
    assert invalid.session_state["atlas_page"] == "insights"
