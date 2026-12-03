"""Hybrid Intelligence page.

Layout: progress -> latest decision (when present) -> reservoir inputs.
The result area is created above the form but filled after the form has been
processed, so a fresh submit is shown at the top in the same run.
"""

from __future__ import annotations

import streamlit as st

from data.screening_history import persist_hybrid_run
from ui.components import reset_button, section_title, workflow_steps, render_decision_summary
from ui.workflow import how_it_works, scroll_to_top


def _hybrid_summary(result: dict | None) -> tuple[str, str, list[tuple[str, object]]]:
    if not result:
        return "Awaiting run", "Complete the form to generate an engineering-plus-ML recommendation.", [("Current status", "No result yet")]

    hybrid = (result or {}).get("hybrid", {}) or {}
    recommendation = hybrid.get("recommendation") or {}
    ranking = hybrid.get("ranking", []) or []
    top_name = recommendation.get("EOR Technique", "N/A")
    top_score = recommendation.get("Hybrid Score", 0.0)
    status = "Ready" if top_name != "N/A" else "Warning"
    return (
        "Decision ready",
        f"Recommended technique: {top_name} with a hybrid score of {float(top_score):.1%}.",
        [("Top candidate", top_name), ("Hybrid score", f"{float(top_score):.1%}"), ("Leads", len(ranking)), ("Model", "Active" if result.get("ml_available") else "Review required")],
    )


def _stage(result: dict | None, last_run: dict | None) -> int:
    """Progress position: 0 = enter inputs, 2 = decision ready, 3 = report card saved."""
    if not result:
        return 0
    return 3 if last_run else 2


def render(services: dict) -> None:
    import hybrid_app as _hybrid

    how_it_works(
        [
            ("01 · GATE", "Engineering anchor", "Hard engineering failures remain excluded before ML contributes to the recommendation."),
            ("02 · MODEL", "CatBoost signal", "The active model contributes a data-driven technique probability after the form is submitted."),
            ("03 · RECORD", "Decision history", "Engineering, CatBoost and Hybrid recommendations are stored together as an auditable report card."),
        ],
        title="How hybrid intelligence works",
    )

    # Created first so they sit above the form, filled after the form is processed.
    progress_slot = st.container()
    result_slot = st.container()

    st.markdown("<div class='atlas-divider'></div>", unsafe_allow_html=True)
    section_title(
        "Reservoir Context",
        "Complete the same v3 schema used by Engineering Screening. No Excel Gate, CatBoost, or Decision Fusion calculation runs while fields are edited.",
    )
    action_col, _ = st.columns([1, 4])
    with action_col:
        reset_button(
            "↺ Reset inputs",
            prefixes="intel_",
            result_keys=("eor_intelligence_result", "intelligence_last_run"),
            key="intelligence_reset_inputs",
        )

    saved = False
    with st.form("hybrid_reservoir_form", clear_on_submit=False):
        inputs, formation = _hybrid.render_eor_input_form("intel")
        st.caption("Complete the reservoir context, then submit once to run and save Excel Gate → CatBoost → Decision Fusion.")
        submitted = st.form_submit_button(
            "🧠 Run Hybrid Intelligence",
            type="primary",
            use_container_width=True,
        )
    if submitted:
        try:
            _hybrid._run_intelligence_from_current_inputs(services, inputs, formation)
            outcome = st.session_state.get("eor_intelligence_result")
            if outcome:
                st.session_state["intelligence_last_run"] = persist_hybrid_run(outcome)
                saved = True
        except Exception as exc:
            st.error(f"Hybrid intelligence could not be completed or saved: {exc}")

    result = st.session_state.get("eor_intelligence_result")
    last_run = st.session_state.get("intelligence_last_run")

    with progress_slot:
        workflow_steps(["Reservoir inputs", "Gate → CatBoost → Fusion", "Report card"], current_step=_stage(result, last_run))

    with result_slot:
        if saved:
            scroll_to_top()
            if last_run:
                st.success(f"Hybrid screening saved as report card {last_run['reference']}.", icon="🧠")
        if not result:
            st.info("No hybrid result yet. Complete the reservoir inputs below and run Hybrid Intelligence.")
        else:
            summary_title, summary_body, summary_rows = _hybrid_summary(result)
            render_decision_summary(
                summary_title,
                summary_body,
                "Ready" if summary_rows else "Warning",
                summary_rows,
            )
            section_title(
                "Decision Result",
                "Read the recommendation together with the gate status and model context — not as a standalone ML prediction.",
            )
            if last_run:
                st.caption(f"Saved report card: **{last_run['reference']}**")
            st.caption("To re-run, change the reservoir context below and submit again. A new report card will be created.")
            try:
                _hybrid.render_eor_intelligence_result(result)
            except Exception as exc:
                st.error(f"Hybrid intelligence result could not be displayed: {exc}")
