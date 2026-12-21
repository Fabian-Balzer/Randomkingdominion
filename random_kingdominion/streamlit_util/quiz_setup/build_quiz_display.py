"""Puts the quiz page together from its parts."""

import streamlit as st

from ...kingdom import Kingdom
from ..common_widgets import st_build_kingdom_csv_display, st_display_kingdom_images
from .answering_view import (
    build_random_answers_button,
    build_submit_button,
    plot_qualities,
    st_build_buy_selection,
    st_build_qualities_selection,
)
from .persistence import QuizPersistenceError, restore_persisted_quiz_run
from .run_header import build_run_header
from .run_state import QUIZ_RUN_RECORD_KEY, QuizMode, QuizPhase, QuizRunState
from .run_summary import build_finished_summary
from .share_section import build_share_section
from .solution_view import (
    advance_or_restart,
    build_solution_breakdown,
    solution_section,
)
from .start_screen import build_mode_navigation
from .util import is_debug_mode


@st.fragment
def _fragmented_kingdom_display(
    k: Kingdom,
    exclude_qualities: bool,
    show_card_text: bool = True,
    show_kingdom_string: bool = True,
):
    st_display_kingdom_images(
        k,
        show_full_image=show_card_text,
        show_tooltips=True,
        exclude_tooltip_qualities=exclude_qualities,
        hide_landscape_text=not show_card_text,
    )
    if show_kingdom_string:
        st_build_kingdom_csv_display(k)


@st.fragment
def _build_side_column(run_state: QuizRunState) -> None:
    """The answers (or the score) with the submit (or next) button, and the plot.
    A fragment, so that answer clicks only rerun this column instead of the whole page
    with all its card images; submitting and advancing rerun the whole page."""
    solution_is_shown = run_state.phase is QuizPhase.SOLUTION
    # The button right below the inputs/score, so it stays above the fold
    with st.container(border=True):
        if solution_is_shown:
            solution_section(run_state)
            advance_or_restart(run_state)
        else:
            st.write("Adjust Qualities")
            st_build_buy_selection()
            st_build_qualities_selection()
            build_submit_button(run_state)
            if is_debug_mode():
                build_random_answers_button(run_state)
    # Runs are shared from their summary instead
    if solution_is_shown and run_state.mode is QuizMode.PRACTICE:
        build_share_section(run_state)
    with st.container(border=True):
        plot_qualities(run_state)


def st_build_full_quiz_display() -> None:
    try:
        run_state = restore_persisted_quiz_run(st.session_state)
    except QuizPersistenceError:
        st.session_state.pop(QUIZ_RUN_RECORD_KEY, None)
        st.warning("The saved quiz run could not be restored and was reset.")
        run_state = None

    if run_state is None:
        build_mode_navigation()
        return

    build_run_header(run_state)
    if run_state.phase is QuizPhase.FINISHED:
        build_finished_summary(run_state)
        return

    solution_is_shown = run_state.phase is QuizPhase.SOLUTION
    k = Kingdom.from_dombot_csv_string(run_state.current_kingdom)

    kingdom_col, side_col = st.container(border=True).columns([2, 1])
    with kingdom_col.container(border=True):
        st.write("The Kingdom")
        difficulty = run_state.difficulty
        _fragmented_kingdom_display(
            k,
            exclude_qualities=not solution_is_shown and not difficulty.shows_hints,
            # Once solved, reveal the card texts to make the solution easier to follow
            show_card_text=difficulty.shows_card_text or solution_is_shown,
            # Only a distraction while answering
            show_kingdom_string=solution_is_shown,
        )
        if solution_is_shown:
            st.info(
                "By hovering over the images, you can now see the individual qualities."
            )

    with side_col:
        _build_side_column(run_state)

    if solution_is_shown and run_state.submitted_answers is not None:
        with st.container(border=True):
            st.markdown("#### 🔎 How the values are calculated")
            build_solution_breakdown(
                run_state.submitted_answers, run_state.current_kingdom
            )
