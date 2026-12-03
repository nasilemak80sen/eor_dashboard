"""Engineering Screening page.

Layout: progress stepper -> latest result (when present) -> reservoir inputs.
After a successful submit the page reruns so the new result is shown at the
top instead of in a separate tab.
"""

from __future__ import annotations

import streamlit as st

from data.screening_history import persist_engineering_run
from ui.components import reset_button, section_title
from ui.workflow import how_it_works, scroll_to_top, workflow_stepper


def _stage(result, last_run) -> int:
    if not result:
        return 0
    return 3 if last_run else 2


def render() -> None:
    import app_2 as _app
    import hybrid_app as _hybrid

    result = st.session_state.get("excel_screening_result")
    last_run = st.session_state.get("screening_last_run")

    if st.session_state.pop("screening_just_saved", False):
        scroll_to_top()
        if last_run:
            st.success(f"Screening saved as report card {last_run['reference']}.", icon="✅")

    how_it_works(
        [
            ("01 · INPUT", "Define the reservoir", "Enter the complete ScreenTool v3 reservoir and operating context."),
            ("02 · GATE", "Test feasibility", "Submit the completed form once; the deterministic gate evaluates every EOR technique."),
            ("03 · RECORD", "Create a report card", "Every submitted screening is saved with its exact inputs and engineering decision trace."),
        ],
        title="How screening works",
    )

    workflow_stepper(
        [
            ("Reservoir inputs", "Complete the ScreenTool v3 form"),
            ("Engineering gate", "Result available below" if result else "Run to evaluate every technique"),
            ("Report card", last_run.get("reference", "Saved") if last_run else "Saved automatically on run"),
        ],
        active=_stage(result, last_run),
    )

    if result:
        section_title(
            "Engineering Gate Result",
            "This deterministic result is the engineering anchor for the downstream hybrid decision path and is persisted for audit/history.",
        )
        if last_run:
            st.caption(f"Saved report card: **{last_run['reference']}**")
        st.caption("To re-run, change the reservoir inputs below and submit again — a new report card is created.")
        try:
            _app.render_excel_screening_result(result)
        except Exception as exc:
            st.error(f"Screening result could not be displayed: {exc}")
        st.markdown("<div class='atlas-divider'></div>", unsafe_allow_html=True)

    section_title(
        "Reservoir Inputs",
        "Complete the reservoir context first. No engineering gate is executed while individual fields are edited.",
    )
    action_col, _ = st.columns([1, 4])
    with action_col:
        reset_button(
            "↺ Reset inputs",
            prefixes="screening_",
            result_keys=("excel_screening_result", "screening_last_run"),
            key="screening_reset_inputs",
        )

    saved = False
    with st.form("screening_reservoir_form", clear_on_submit=False):
        inputs, formation = _hybrid.render_eor_input_form("screening")
        st.caption("Complete the form, then submit once to run and save the Engineering Gate.")
        submitted = st.form_submit_button(
            "🚀 Run EOR Screening",
            type="primary",
            use_container_width=True,
        )
    if submitted:
        try:
            outcome = _app.ExcelScreeningService().screen(inputs, formation)
            st.session_state["excel_screening_result"] = outcome
            st.session_state["screening_last_run"] = persist_engineering_run(inputs, formation, outcome)
            st.session_state["screening_just_saved"] = True
            saved = True
        except Exception:
            _app.logger.exception("EOR Screening failed.")
            st.error("The engineering screening could not be completed or saved. Check the entered values.")
    if saved:
        st.rerun()
