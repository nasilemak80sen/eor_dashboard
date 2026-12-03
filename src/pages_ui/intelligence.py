"""Hybrid Intelligence page.

Layout: progress stepper -> latest decision (when present) -> reservoir inputs.
After a successful submit the page reruns so the new decision is shown at the
top instead of in a separate tab.
"""

from __future__ import annotations

import streamlit as st

from data.screening_history import persist_hybrid_run
from ui.components import reset_button, section_title
from ui.workflow import how_it_works, scroll_to_top, workflow_stepper


def _stage(result, last_run) -> int:
    if not result:
        return 0
    return 3 if last_run else 2


def render(services: dict) -> None:
    import hybrid_app as _hybrid

    result = st.session_state.get("eor_intelligence_result")
    last_run = st.session_state.get("intelligence_last_run")

    if st.session_state.pop("intel_just_saved", False):
        scroll_to_top()
        if last_run:
            st.success(f"Hybrid screening saved as report card {last_run['reference']}.", icon="🧠")

    how_it_works(
        [
            ("01 · GATE", "Engineering anchor", "Hard engineering failures remain excluded before ML contributes to the recommendation."),
            ("02 · MODEL", "CatBoost signal", "The active model contributes a data-driven technique probability after the form is submitted."),
            ("03 · RECORD", "Decision history", "Engineering, CatBoost and Hybrid recommendations are stored together as an auditable report card."),
        ],
        title="How hybrid intelligence works",
    )

    workflow_stepper(
        [
            ("Reservoir inputs", "Same v3 schema as Screening"),
            ("Gate → CatBoost → Fusion", "Decision available below" if result else "Run to produce a recommendation"),
            ("Report card", last_run.get("reference", "Saved") if last_run else "Saved automatically on run"),
        ],
        active=_stage(result, last_run),
    )

    if result:
        section_title(
            "Decision Result",
            "Read the recommendation together with the gate status and model context — not as a standalone ML prediction.",
        )
        if last_run:
            st.caption(f"Saved report card: **{last_run['reference']}**")
        st.caption("To re-run, change the reservoir context below and submit again — a new report card is created.")
        try:
            _hybrid.render_eor_intelligence_result(result)
        except Exception as exc:
            st.error(f"Hybrid intelligence result could not be displayed: {exc}")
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

    fresh = False
    with st.form("hybrid_reservoir_form", clear_on_submit=False):
        inputs, formation = _hybrid.render_eor_input_form("intel")
        st.caption("Complete the reservoir context, then submit once to run and save Excel Gate → CatBoost → Decision Fusion.")
        submitted = st.form_submit_button(
            "🧠 Run Hybrid Intelligence",
            type="primary",
            use_container_width=True,
        )
    if submitted:
        previous = st.session_state.get("eor_intelligence_result")
        try:
            _hybrid._run_intelligence_from_current_inputs(services, inputs, formation)
            outcome = st.session_state.get("eor_intelligence_result")
            if outcome:
                st.session_state["intelligence_last_run"] = persist_hybrid_run(outcome)
                if outcome is not previous:
                    st.session_state["intel_just_saved"] = True
                    fresh = True
                else:
                    st.toast(
                        f"Hybrid screening saved as {st.session_state['intelligence_last_run']['reference']}",
                        icon="🧠",
                    )
        except Exception as exc:
            st.error(f"Hybrid intelligence could not be completed or saved: {exc}")
    if fresh:
        st.rerun()
