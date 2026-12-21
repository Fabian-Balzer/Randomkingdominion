"""The header shown during a run: the settings, progress and timer, and the dialogs to
stop or reroll."""

import streamlit as st

from .display_util import build_settings_badges, format_duration
from .explanations import st_build_explanation_selector
from .run_actions import reroll_practice_kingdom
from .run_state import QuizDifficulty, QuizMode, QuizPhase, QuizRunState
from .scoring import QUIZ_QUALITY_NAMES
from .util import QUIZ_HIDE_TIMER_KEY, reset_quiz_workflow


def _get_timer_label(run_state: QuizRunState) -> str:
    round_time = format_duration(run_state.get_elapsed_time_of_current_round())
    if run_state.mode is QuizMode.PRACTICE:
        return f"⏱ {round_time}"
    total_time = format_duration(run_state.get_total_elapsed_time_so_far())
    return f"⏱ {round_time} / {total_time}"


def _build_timer_button(run_state: QuizRunState) -> None:
    """A single button that shows the time (or offers to show it) and toggles it."""
    hidden = st.session_state[QUIZ_HIDE_TIMER_KEY]
    clicked = st.button(
        "⏱ Show time" if hidden else _get_timer_label(run_state),
        # A fixed key, as the label changes every second
        key="quiz_timer_button",
        width="stretch",
        help=(
            "Show the elapsed time."
            if hidden
            else "Elapsed time of this round (and of the whole run). Click to hide."
        ),
    )
    if clicked:
        st.session_state[QUIZ_HIDE_TIMER_KEY] = not hidden
        # Whether the timer refreshes every second is decided in the full run
        st.rerun(scope="app")


def _build_timer(run_state: QuizRunState) -> None:
    st.session_state.setdefault(QUIZ_HIDE_TIMER_KEY, True)
    # Only keep refreshing while the clock is actually running and visible
    is_ticking = (
        not st.session_state[QUIZ_HIDE_TIMER_KEY]
        and run_state.phase is QuizPhase.ANSWERING
    )
    st.fragment(_build_timer_button, run_every=1.0 if is_ticking else None)(run_state)


def build_run_header(run_state: QuizRunState) -> None:
    # Fixed slots, so that nothing moves when e.g. the timer is shown or hidden
    settings_col, progress_col, timer_col, actions_col = st.columns(
        [3, 2, 2, 3], vertical_alignment="center"
    )
    with settings_col:
        build_settings_badges(run_state)
    if run_state.mode is QuizMode.RUN:
        progress_col.markdown(
            f"**Round {run_state.current_round_index + 1} of {run_state.round_count}** · Score {run_state.cumulative_score:g}/{run_state.maximum_score}"
        )
    if run_state.phase is not QuizPhase.FINISHED:
        with timer_col:
            _build_timer(run_state)

    actions = actions_col.container(horizontal=True, horizontal_alignment="right")
    with actions.popover("❓ Rules & Tips"):
        st_build_explanation_selector()
    if _can_reroll(run_state) and actions.button("🎲 Reroll kingdom"):
        _confirm_reroll_dialog()
    if run_state.phase is QuizPhase.FINISHED:
        # Nothing to lose anymore, so no confirmation needed
        actions.button("Back to Start", on_click=_reset_quiz)
    elif actions.button("Stop / Reset", type="secondary"):
        _confirm_reset_dialog(run_state)

    if run_state.mode is QuizMode.RUN:
        st.progress(len(run_state.completed_rounds) / run_state.round_count)


def _reset_quiz() -> None:
    reset_quiz_workflow(st.session_state, QUIZ_QUALITY_NAMES)


@st.dialog("Stop this quiz?")
def _confirm_reset_dialog(run_state: QuizRunState) -> None:
    if run_state.mode is QuizMode.RUN:
        st.write(
            f"You are in round {run_state.current_round_index + 1} of {run_state.round_count} with {run_state.cumulative_score:g} points so far. This progress will be lost."
        )
    else:
        st.write("The current kingdom will be discarded.")
    buttons = st.container(horizontal=True, horizontal_alignment="right")
    if buttons.button("Cancel"):
        st.rerun()
    # Resetting in a callback, as the dialog's own rerun only reruns the dialog
    if buttons.button("Stop quiz", type="primary", on_click=_reset_quiz):
        st.rerun()


def _can_reroll(run_state: QuizRunState) -> bool:
    """Practice kingdoms can be swapped while answering, except in Hard."""
    return (
        run_state.mode is QuizMode.PRACTICE
        and run_state.phase is QuizPhase.ANSWERING
        and run_state.difficulty is not QuizDifficulty.HARD
    )


@st.dialog("Reroll this kingdom?")
def _confirm_reroll_dialog() -> None:
    st.write("You get a new kingdom; your answers for this one are discarded.")
    buttons = st.container(horizontal=True, horizontal_alignment="right")
    if buttons.button("Cancel"):
        st.rerun()
    # In a callback, as the dialog's own rerun only reruns the dialog
    if buttons.button("Reroll", type="primary", on_click=reroll_practice_kingdom):
        st.rerun()
